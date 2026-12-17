# GrantMilestoneVerifier

A GenLayer Intelligent Contract that verifies whether a funded grant milestone was actually delivered.

A milestone owner registers a title and explicit acceptance criteria, then submits a public evidence URL — for example a GitHub repository, a deployed contract page, a report, or a live demo. The contract fetches that page using GenLayer's nondeterministic web access, asks an LLM to score the evidence against the criteria, and stores the verdict on-chain. Validators only accept the result when their independent evaluations agree under the Equivalence Principle, so no single model response can decide the outcome.

- Demo: https://kaniasemut-web.github.io/grant-milestone-verifier/
- Contract (Studio): `0x999320F577D83E14Be9Ede3F8CF643A98d7E9277`
- Explorer: https://explorer-studio.genlayer.com/address/0x999320F577D83E14Be9Ede3F8CF643A98d7E9277
- Verified live milestone #1: `approved`, score 100/100, evidence = this repository.

## How it works

1. `create_milestone(title, criteria)` registers a milestone and returns its ID. The caller becomes its owner.
2. `submit_evidence(milestone_id, evidence_url)` fetches the evidence page, evaluates it against the criteria, and stores the verdict. Only the milestone owner may submit, and improved evidence may be resubmitted until approval.
3. `get_milestone(milestone_id)` and `get_milestone_count()` expose the stored state.

## Verdicts

The model returns only a score and reasoning — never a verdict label. Every evaluation (leader and each validator) is normalized (clamped to 0–100) and canonicalized deterministically **before** comparison, and the verdict is derived from that normalized score:

| Score | Verdict | Meaning |
| --- | --- | --- |
| 80–100 | `approved` | Every material criterion is clearly demonstrated. |
| 50–79 | `needs_work` | Partly demonstrated; improved evidence may be submitted. |
| 0–49 | `rejected` | Not demonstrated or not verifiable; improved evidence may be submitted. |

Comparison requires the **same derived verdict**: 79 (`needs_work`) vs 80 (`approved`) is not equivalent, even if both models label it `needs_work` and the scores differ by 1 point. Any verdict label a model emits is ignored, and the compared, derived verdict is what is persisted on-chain.

Boundary tests (79/80 and 49/50, including the both-labelled-`needs_work` case):

```bash
python -m unittest discover -s tests -v
```

## Security notes

- Evidence pages are treated strictly as untrusted data; the evaluation prompt instructs the model to score only what the evidence shows against the criteria.
- The Equivalence Principle requires identical derived verdict, scores within 10 points, and agreement on which criteria are met or missing.
- Only the milestone owner can submit evidence, and approved milestones are final.
