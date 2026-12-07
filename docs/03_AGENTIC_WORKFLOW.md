# Agentic Workflow & Coding-Agent Execution Playbook

This document defines the exact multi-step workflow for building `safeai-groundcheck` with an AI coding agent (Antigravity / Codex) while maintaining strict human review, zero scope creep, and verifiable test coverage.

---

## 1. Agent Guardrails (Hard Constraints)
Before issuing any prompt to the coding agent, enforce these rules:
1. **No External LLM or Heavy NLP Packages:** Reject any proposal to install `openai`, `anthropic`, `spacy`, `nltk`, `transformers`, or `torch`. Runtime must use Python 3.11+ standard library only.
2. **No Test-Faking or Hardcoded Fixture Strings:** The scorer must never branch on exact fixture sentences or test-case IDs. All logic must generalize across unseen policy documents.
3. **One-Command Reproducibility:** Every change must keep `pytest -v` passing and `python -m groundcheck --policy fixtures/policy.txt --answer "..."` runnable without manual `PYTHONPATH` hacks (configure `pyproject.toml` properly).
4. **Human Diff Review:** Inspect every regex in `splitter.py` and every antonym/negation list in `scorer.py` before accepting.

---

## 2. Four-Phase Build Loop (Target: 60 Minutes)

### Phase 1: Scaffold & Fixtures (Minutes 00–10)
- **Agent Prompt:**
  > Read `docs/01_PRD.md`, `docs/02_ARCHITECTURE.md`, and `docs/04_TEST_FIXTURES_AND_EVAL.md`. Create `pyproject.toml`, the `groundcheck/` package skeleton (`models.py`, `splitter.py`, `scorer.py`, `cli.py`, `__main__.py`), and populate `fixtures/policy.txt` and `fixtures/cases.json` verbatim from `docs/04_TEST_FIXTURES_AND_EVAL.md`. Do not implement `scorer.py` yet.
- **Verification Gate 1:**
  - Confirm `pip install -e .` (or `python -m groundcheck --help`) resolves cleanly.
  - Confirm `fixtures/cases.json` parses as valid JSON with all 5 cases.

### Phase 2: Splitter & Gated Scorer (Minutes 10–30)
- **Agent Prompt:**
  > Implement `groundcheck/splitter.py` and `groundcheck/scorer.py` strictly following the Stage 1–3 contracts in `docs/02_ARCHITECTURE.md`. Use explicit dataclasses from `models.py`. Ensure numeric mismatches and negation polarity reversals override lexical coverage to return `CONTRADICTS`.
- **Verification Gate 2 (Manual Inspection):**
  - Check `split_claims()` on `"You can return items within 30 days with an original receipt and unopened packaging."` — verify it does **not** split `"original receipt and unopened packaging"` into a broken orphan claim.
  - Check `extract_numbers()` on `"$15 restocking fee"` and `"30-day window"` — verify both `15` and `30` are extracted cleanly.

### Phase 3: Omission Detector, CLI & Automated Tests (Minutes 30–45)
- **Agent Prompt:**
  > Implement `find_omissions()` in `scorer.py` and the CLI formatter in `cli.py` (supporting both human-readable terminal output and `--json`). Write `tests/test_grounding.py` with parametrized tests over all 5 cases in `fixtures/cases.json` plus unit tests for `split_claims`, numeric mismatch, and negation flip. Run `pytest -v`.
- **Verification Gate 3:**
  - Run `pytest -v` — all tests must pass on the first or second iteration without relaxing assertions.
  - Run the CLI against Case 3 and Case 4 manually and inspect the printed `evidence` and `reason` fields.

### Phase 4: Adversarial Audit & Documentation (Minutes 45–60)
- **Adversarial Check:** Test 2 unseen edge cases manually in the terminal:
  1. A paraphrase case (e.g., `"You have one month to send back unused goods."`) to observe and document paraphrase blindness.
  2. A multi-clause mixed answer (`"Returns are accepted within 30 days, and we provide free overnight courier pickup."`) to verify the first claim is `SUPPORTED` and the second is `UNSUPPORTED`.
- **Verification Gate 4:**
  - Update `README.md` with exact copy-pasteable commands and observed limitations.
  - Run `git status` and `grep -rn "sk-\|AIza\|ghp_" .` to guarantee zero secrets.

---

## 3. SafeAI Process Note (Important)
SafeAI's `/dashboard` (Step 01 & Step 03) specifies using **OpenAI Codex** and submitting a **public** Git repository (`github.com/you/your-repo`) when you are ready to submit. Keep this repo private while developing in Antigravity, then either run a final Codex review/pass or flip visibility to public when submitting on SafeAI's Step 04 form.
