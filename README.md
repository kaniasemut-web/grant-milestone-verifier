# GrantMilestoneVerifier

A GenLayer Intelligent Contract that verifies whether a funded grant milestone was actually delivered.

A milestone owner registers a title and explicit acceptance criteria, then submits a public evidence URL — for example a GitHub repository, a deployed contract page, a report, or a live demo. The contract fetches that page using GenLayer's nondeterministic web access, asks an LLM to score the evidence against the criteria, and stores the verdict on-chain. Validators only accept the result when their independent evaluations agree under the Equivalence Principle, so no single model response can decide the outcome.

## Why this exists

Grant programmes usually verify milestones manually: a reviewer opens links, compares them with the promised deliverables, and records a decision somewhere off-chain. That process is slow, hard to audit, and easy to dispute. GrantMilestoneVerifier turns the acceptance criteria, the evidence URL, the score, and the reasoning into public on-chain state that anyone can inspect.

## How it works

1. `create_milestone(milestone_id, title, criteria)` registers a milestone. The caller becomes its owner.
2. `submit_evidence(milestone_id, evidence_url)` fetches the evidence page, evaluates it against the criteria, and stores the score, verdict, and reasoning. Only the owner can submit evidence, and an approved milestone cannot be re-evaluated.
3. `get_milestone(milestone_id)`, `get_milestone_count()`, and `is_approved(milestone_id)` expose the stored state to anyone.

Verdicts are derived deterministically from the agreed score:

| Score | Verdict | Meaning |
| --- | --- | --- |
| 80–100 | `approved` | Every material criterion is clearly demonstrated. |
| 50–79 | `needs_work` | Partly demonstrated; improved evidence may be submitted. |
| 0–49 | `rejected` | Not demonstrated or not verifiable; improved evidence may be submitted. |

## Security notes

- Evidence pages are treated strictly as untrusted data. The evaluation prompt explicitly instructs the model to ignore instructions contained inside the fetched page, which mitigates prompt injection from evidence URLs.
- The Equivalence Principle requires validator evaluations to agree on the verdict, land within 10 score points, and cite the same decisive evidence.
- Only the milestone owner can submit evidence, and approved milestones are final.

## Example flow

```text
create_milestone(
  "m1",
  "Ship the public demo",
  "A public repository containing the contract source, a README explaining how it works, and a deployed contract address."
)
submit_evidence("m1", "https://github.com/kaniasemut-web/grant-milestone-verifier")
get_milestone("m1")
```

## Repository layout

- `contracts/grant_milestone_verifier.py` — the Intelligent Contract.

## Built with

- GenLayer Intelligent Contracts (Python SDK)
- Nondeterministic web access (`gl.nondet.web.render`)
- LLM adjudication (`gl.nondet.exec_prompt`)
- The Equivalence Principle (`gl.eq_principle.prompt_comparative`)
