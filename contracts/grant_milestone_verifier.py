# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

"""
GrantMilestoneVerifier
======================
An Intelligent Contract for grant programmes that need a transparent,
reproducible check of whether a funded milestone was actually delivered.
A milestone owner registers a title and explicit acceptance criteria, then
submits a public evidence URL (for example a GitHub repository, a deployed
contract page, a report, or a demo). The contract fetches that page with
GenLayer's nondeterministic web access, asks an LLM to score the evidence
against the criteria, and stores the verdict on-chain. Validators only
accept the result when their independent evaluations agree under the
Equivalence Principle, so a single model response cannot decide the outcome.

The model returns only a score and reasoning -- never a verdict label.
Every evaluation (leader and each validator) is normalized and
canonicalized deterministically BEFORE comparison: the score is clamped to
0-100 and the verdict is derived from that normalized score:

* 80-100 -> approved
* 50-79  -> needs_work (the owner may submit improved evidence)
* 0-49   -> rejected   (the owner may submit improved evidence)

Comparison therefore requires the SAME derived verdict. In particular a
leader score of 79 (needs_work) and a validator score of 80 (approved) are
NOT equivalent, even if both models emitted the same label (for example
both said "needs_work") and the scores differ by only 1 point. Any verdict
label a model emits is ignored; the verdict persisted on-chain is the
compared, derived verdict.
"""

from dataclasses import dataclass
from genlayer import *
import json


def _normalized_score(value) -> int:
    """Clamp a model score to an integer in [0, 100]."""
    if isinstance(value, bool):
        raise ValueError("score must be a number, not a boolean")
    score = int(round(float(value)))
    if score < 0:
        return 0
    if score > 100:
        return 100
    return score


def _verdict_for_score(score: int) -> str:
    """Derive the milestone verdict from a normalized score. Single source of truth."""
    normalized = _normalized_score(score)
    if normalized >= 80:
        return "approved"
    if normalized >= 50:
        return "needs_work"
    return "rejected"


def _canonical_evaluation(raw) -> str:
    """
    Parse one model evaluation and return canonical JSON.

    Any verdict/status label the model may emit is ignored -- for example
    {"score": 80, "verdict": "needs_work"} canonicalizes to verdict
    "approved", and {"score": 79, "verdict": "approved"} canonicalizes
    to "needs_work". The leader and validators are therefore compared on
    the derived verdict, not on a model label. Boundary: 79 -> needs_work,
    80 -> approved.
    """
    text = str(raw).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("model did not return a JSON object")
    data = json.loads(text[start:end + 1])
    score = _normalized_score(data.get("score"))
    return json.dumps(
        {
            "verdict": _verdict_for_score(score),
            "score": score,
            "reasoning": str(data.get("reasoning", "")).strip(),
        },
        sort_keys=True,
    )


@allow_storage
@dataclass
class Milestone:
    owner: str
    title: str
    criteria: str
    evidence_url: str
    status: str
    score: u256
    reasoning: str
    attempts: u256


class GrantMilestoneVerifier(gl.Contract):
    owner: Address
    milestones: TreeMap[str, Milestone]
    next_id: u256

    def __init__(self):
        self.owner = gl.message.sender_address
        self.next_id = u256(1)

    @gl.public.view
    def get_milestone_count(self) -> int:
        return int(self.next_id) - 1

    @gl.public.view
    def get_milestone(self, milestone_id: str) -> dict:
        milestone = self.milestones.get(milestone_id)
        if milestone is None:
            raise gl.vm.UserError(f"Milestone {milestone_id} not found")
        return {
            "owner": milestone.owner,
            "title": milestone.title,
            "criteria": milestone.criteria,
            "evidence_url": milestone.evidence_url,
            "status": milestone.status,
            "score": int(milestone.score),
            "reasoning": milestone.reasoning,
            "attempts": int(milestone.attempts),
        }

    @gl.public.write
    def create_milestone(self, title: str, criteria: str) -> str:
        if not title.strip():
            raise gl.vm.UserError("Title must not be empty")
        if not criteria.strip():
            raise gl.vm.UserError("Criteria must not be empty")
        milestone_id = str(int(self.next_id))
        self.next_id = u256(int(self.next_id) + 1)
        self.milestones[milestone_id] = Milestone(
            owner=str(gl.message.sender_address),
            title=title,
            criteria=criteria,
            evidence_url="",
            status="pending",
            score=u256(0),
            reasoning="",
            attempts=u256(0),
        )
        return milestone_id

    @gl.public.write
    def submit_evidence(self, milestone_id: str, evidence_url: str) -> str:
        milestone = self.milestones.get(milestone_id)
        if milestone is None:
            raise gl.vm.UserError(f"Milestone {milestone_id} not found")
        if str(gl.message.sender_address) != milestone.owner:
            raise gl.vm.UserError("Only the milestone owner can submit evidence")
        if milestone.status == "approved":
            raise gl.vm.UserError("Milestone is already approved")
        if not evidence_url.startswith("https://"):
            raise gl.vm.UserError("Evidence URL must start with https://")

        title = milestone.title
        criteria = milestone.criteria

        def evaluate() -> str:
            page = gl.nondet.web.render(evidence_url, mode="text")
            prompt = f"""You are an independent grant-milestone verifier.
Score how completely the evidence proves that the milestone was delivered
against its acceptance criteria. Be strict: marketing claims, plans, and
partial work do not count as delivered. Score only what the evidence shows.

MILESTONE TITLE:
{title}

ACCEPTANCE CRITERIA:
{criteria}

EVIDENCE PAGE ({evidence_url}):
{page[:12000]}

Respond with ONLY a JSON object, no markdown fences, exactly:
{{"score": <integer 0-100>, "reasoning": "<2-4 sentences naming the criteria that are met and those that are missing>"}}
Do NOT include a verdict or status label; the contract derives the verdict
deterministically from your score."""
            raw = gl.nondet.exec_prompt(prompt)
            return _canonical_evaluation(raw)

        principle = (
            "Both evaluations are canonical JSON objects with keys "
            "'verdict', 'score' and 'reasoning'. The verdict in each "
            "object was already derived deterministically from its "
            "normalized score (80-100 = approved, 50-79 = needs_work, "
            "0-49 = rejected); it is not a free-form model label, and any "
            "label a model emitted was discarded before comparison. "
            "The two evaluations are equivalent ONLY if ALL of these hold: "
            "(1) their derived 'verdict' values are IDENTICAL -- for "
            "example score 79 (needs_work) versus 80 (approved) is NOT "
            "equivalent, and neither is 49 (rejected) versus 50 "
            "(needs_work), even if the scores are within tolerance, the "
            "reasoning agrees, or both models originally emitted the same "
            "label such as 'needs_work'; "
            "(2) their scores differ by at most 10 points; and "
            "(3) their reasoning agrees on which acceptance criteria are "
            "met and which are missing. "
            "If the derived verdicts differ, the evaluations are NOT "
            "equivalent regardless of score closeness or reasoning."
        )

        result = gl.eq_principle.prompt_comparative(evaluate, principle)

        data = json.loads(_canonical_evaluation(result))
        score = _normalized_score(data["score"])
        compared_verdict = _verdict_for_score(score)
        if data["verdict"] != compared_verdict:
            raise gl.vm.UserError("Compared verdict does not match derived verdict")

        milestone.evidence_url = evidence_url
        milestone.status = compared_verdict
        milestone.score = u256(score)
        milestone.reasoning = str(data.get("reasoning", ""))
        milestone.attempts = u256(int(milestone.attempts) + 1)
        self.milestones[milestone_id] = milestone
        return compared_verdict
