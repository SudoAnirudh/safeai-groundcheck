# Product Requirements Document (PRD): `safeai-groundcheck`

## 1. Problem Statement
Customer-support AI assistants answer user questions from internal policy documents. Even when an answer sounds confident and fluent, it frequently mixes grounded policy statements with hallucinated perks, altered numbers (e.g., `14 days` instead of `30 days`), inverted exclusions (`refundable` vs `non-refundable`), or omitted mandatory conditions (`original receipt required`).

SafeAI's "Grounded or not" take-home requires a focused, single-command tool that takes a **reference policy document** and an **AI-generated answer**, and outputs a **per-claim grounding verdict** showing which parts of the answer are supported by the document and which are not.

## 2. Goals & Non-Goals

### Goals (Core Requirements)
1. **Per-Claim Grounding CLI & Library:** Expose both a Python function (`check_grounding(policy_text, answer_text)`) and a CLI (`python -m groundcheck`) that split an answer into atomic claims and return a structured verdict for each claim.
2. **Zero Paid APIs:** Run 100% deterministically using Python 3.11+ standard library (plus `pytest` for tests) in `< 50 ms` per answer, with zero network calls or API keys.
3. **Self-Written Test Fixtures:** Ship at least 3 core self-written test cases (`SUPPORTED`, `UNSUPPORTED`, `PARTIAL / IN BETWEEN`) plus 2 stretch cases (`CONTRADICTS`, `OFF_TOPIC`) against a realistic support policy document.
4. **One-Command Execution:** A reviewer must be able to clone the repository and run all tests and a sample CLI invocation in a single command.

### Stretch Goals (Included in Scope)
1. **Omitted Required Facts Detection:** Identify mandatory conditions in the policy (clauses containing `must`, `required`, `only if`, `provided that`) that are relevant to the answer's topic but missing from the answer.
2. **Contradiction & Off-Topic Classification:** Explicitly distinguish `CONTRADICTS` (number or negation mismatch) and `OFF_TOPIC` / `UNSUPPORTED` from `PARTIAL`.
3. **Documented Failure Modes:** Provide a clear engineering note explaining where deterministic lexical + rule-based checks break and how to evolve them.

### Non-Goals
- Full semantic paraphrase resolution via external LLM-as-a-judge APIs or heavy GPU transformer dependencies.
- Multi-document RAG retrieval or PDF/HTML ingestion (plain text / UTF-8 `.txt` and string inputs only).
- Web UI or hosted SaaS backend (CLI + JSON output only, unless a lightweight static demo is added later).

## 3. Target Users & Review Criteria
- **Primary Reviewer:** SafeAI Engineering Team reviewing the public repository within a ~60-minute build budget.
- **Evaluation Signals:**
  1. Does it run cleanly with one command?
  2. Are the code and logic easy to follow?
  3. Did the author test their own work and write realistic edge cases?
  4. Does the author clearly articulate where the solution breaks and what they would change next?

## 4. Functional Requirements

| ID | Requirement | Priority | Acceptance Criteria |
| :--- | :--- | :--- | :--- |
| **FR-1** | **Policy Indexing** | Must | Splits reference policy into normalized sentences, extracts numbers/currencies/durations, negation markers, and tags mandatory condition sentences. |
| **FR-2** | **Atomic Claim Splitting** | Must | Splits AI answer on sentence boundaries (`.`, `!`, `?`, `;`) and coordinating conjunctions (`and`, `but`, `however`) when each side contains a predicate/verb, preserving original claim text. |
| **FR-3** | **Per-Claim Verdict** | Must | Assigns each claim one of `SUPPORTED`, `PARTIAL`, `UNSUPPORTED`, or `CONTRADICTS`, alongside `score` (`0.0–1.0`), `best_evidence` (matched policy sentence), and `reason`. |
| **FR-4** | **Numeric & Polarity Gates** | Must | Overrides high lexical overlap when a claim alters a policy number/duration/currency or flips negation polarity (`non-refundable` vs `refundable`), returning `CONTRADICTS`. |
| **FR-5** | **Omission Detection** | Should | Flags mandatory policy sentences sharing topic tokens with the answer whose required condition tokens are absent from the answer. |
| **FR-6** | **CLI & JSON Output** | Must | `python -m groundcheck --policy <path> --answer <text> [--json]` prints a readable terminal report or valid JSON and exits `0` on success (`1` on invalid args/missing files). |

## 5. Non-Functional Requirements
- **Dependencies:** Python `>= 3.11` standard library only for runtime (`re`, `json`, `argparse`, `dataclasses`, `pathlib`, `unicodedata`). `pytest >= 8.0` as the sole dev/test dependency.
- **Determinism:** Identical inputs must always produce identical outputs and scores.
- **Latency:** `< 50 ms` for a 500-word policy and 150-word answer.
- **Code Hygiene:** Type-annotated dataclasses, docstrings on public functions, zero hardcoded secrets, zero employer code.
