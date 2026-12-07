# Known Failure Modes, Upgrade Path & SafeAI Submission Guide

## 1. Where This Deterministic Checker Breaks
SafeAI explicitly evaluates whether candidates know where their own solution breaks. Document these three concrete failure modes in `README.md`:

1. **Paraphrase & Synonym Blindness:**
   - *Failure:* `"You have one month to return unopened hardware"` vs `"within 30 days"`. Without an alias table or semantic embeddings, `"one month"` does not match `"30 days"`, causing a false `PARTIAL` or `UNSUPPORTED`.
2. **Cross-Sentence Synthesis:**
   - *Failure:* If an AI answer merges two policy sentences into one claim (e.g., `"Hardware returns take 30 days, while defective items must be reported in 14 days"` when not split cleanly, or `"Opened electronics cost $15 and cannot be returned for cash"`), matching against a single best policy sentence under-scores the combined claim.
3. **Scope & Quantifier Shifts:**
   - *Failure:* `"All items qualify for a free replacement"` vs `"Defective items reported within 14 days qualify for a free standard replacement shipment."` Lexical overlap is high and there is no explicit negation token, so a rule-based checker misses the dropped qualifier (`Defective`, `14 days`) unless a dedicated quantifier/condition gate is added.

## 2. What to Change With More Time (V2 Roadmap)
- **Two-Stage Hybrid Pipeline:** Keep the `< 50 ms` deterministic numeric + negation gate as **Stage 1** (since LLM judges still occasionally miss subtle number swaps), and replace raw token coverage in **Stage 2** with a local NLI cross-encoder (e.g., `DeBERTa-v3-small-nli`) to handle paraphrases and multi-sentence entailment without external API costs.
- **Structured Policy AST:** Parse policy documents into `(subject, condition, exception, numeric_bound)` tuples at index time so omission detection checks exact logical predicates instead of keyword overlap.
- **Calibration Benchmark:** Measure precision/recall on 100+ human-labeled support QA pairs (FActScore / RAGAS style) to tune the `0.35` and `0.75` thresholds empirically.

---

## 3. SafeAI Step 04 Submission Checklist & Draft Answers

### Pre-Submission Checklist
- [ ] All tests pass with one command (`pytest -v`).
- [ ] Repo is pushed to a **public** GitHub repository (`github.com/SudoAnirudh/safeai-groundcheck`) with no API keys, `.env` files, or employer code.
- [ ] `README.md` includes the 1-command run instruction and the 3 known failure modes.
- [ ] Step 01 (Codex) is confirmed on `https://hiring.safeai.global/dashboard`.

### Draft Answers for Submission Form
1. **What did you build?**
   > I built `groundcheck`, a zero-API Python CLI that splits AI support answers into atomic claims, verifies each claim against a policy document using numeric, negation-polarity, and lexical-coverage gates, and flags omitted mandatory conditions across five test cases.
2. **How did you use the coding agent?**
   > I used the coding agent to scaffold the package layout, draft initial clause-splitting regexes, and generate parametrized `pytest` fixtures. I rejected its initial bag-of-words-only scoring because it scored numeric contradictions (e.g., 14 vs 30 days) as supported, and added the deterministic numeric and polarity override gates myself.
3. **What would you change with more time?**
   > I would keep the deterministic numeric and negation gate as a fast Stage 1 filter and add a lightweight local NLI cross-encoder as Stage 2 to handle paraphrases and cross-sentence synthesis, calibrated on a labeled support-QA evaluation set.
