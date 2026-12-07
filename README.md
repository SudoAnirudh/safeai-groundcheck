# safeai-groundcheck

Deterministic claim-level grounding checker for AI customer-support answers. Built as a zero-API Python 3.11+ CLI that splits an AI answer into atomic claims, verifies each claim against a reference policy document using numeric, negation-polarity, and lexical-coverage gates, and flags omitted mandatory policy conditions.

## Documentation (`docs/`)

- [`docs/01_PRD.md`](docs/01_PRD.md) — Product Requirements Document, core and stretch scope, and acceptance criteria.
- [`docs/02_ARCHITECTURE.md`](docs/02_ARCHITECTURE.md) — System architecture, 4-stage pipeline, data schemas, and scoring equations.
- [`docs/03_AGENTIC_WORKFLOW.md`](docs/03_AGENTIC_WORKFLOW.md) — Step-by-step coding-agent execution plan, prompts, guardrails, and verification gates.
- [`docs/04_TEST_FIXTURES_AND_EVAL.md`](docs/04_TEST_FIXTURES_AND_EVAL.md) — Shared support policy fixture and 5 self-written test cases (3 core + 2 stretch) with expected outputs.
- [`docs/05_FAILURE_MODES_AND_SUBMISSION.md`](docs/05_FAILURE_MODES_AND_SUBMISSION.md) — Known failure modes, NLI upgrade path, and SafeAI submission checklist.

## Target One-Command Run

```bash
pytest -v && python -m groundcheck --policy fixtures/policy.txt --answer "Returns are accepted within 30 days with an original receipt."
```
