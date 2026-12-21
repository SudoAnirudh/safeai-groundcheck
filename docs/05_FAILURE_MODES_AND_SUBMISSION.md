# Failure Modes, Trade-offs & Submission Notes

This document summarizes where `safeai-groundcheck` succeeds, where its deterministic lexical approach breaks, and how to evolve it while keeping its zero-dependency core intact.

## 1. Known Failure Modes

1. **Paraphrase blindness**
   - Example: `"You have one month to send back unused goods."` vs `"Standard hardware purchases may be returned within 30 days of delivery for a full refund."`
   - Outcome: `UNSUPPORTED`.
   - Why: Lightweight stemming cannot map `"one month"` → `"30 days"` or `"send back unused goods"` → `"standard hardware purchases ... returned"`.

2. **Cross-sentence synthesis**
   - Example: `"Returns are accepted within 30 days with an original receipt."`
   - Outcome: `PARTIAL` (50% coverage) because each claim is scored against a single best-matching policy sentence.
   - Trade-off: Single-sentence scoring keeps evidence attribution unambiguous and prevents unrelated sentences from masking contradictions.

3. **Scope and quantifier shifts**
   - Example: `"All items qualify for a free replacement"` vs `"Defective items reported within 14 days qualify for a free standard replacement shipment."`
   - Outcome: High lexical overlap can appear `SUPPORTED` even though `"Defective"` and the 14-day reporting condition were dropped.
   - Why: Subject modifiers are not modeled as logical preconditions, and mandatory-marker omission checks only trigger on explicit markers (`must`, `required`, `require`, `only if`, `provided that`, `need`).

4. **Unit and currency conflation**
   - `extract_numbers()` returns canonical numeric strings (`"15"`, `"30"`, `"9"`, `"0"`), stripping currency symbols and unit words. While units remain in lexical tokens, `"$15"` and `"15 days"` share the same numeric value `"15"`.

## 2. Hardening Applied in This Repository

- Expanded negation markers to include contractions (`don't`, `can't`, `won't`, `isn't`, `aren't`, etc.) and exclusion terms (`nonrefundable`, `ineligible`, `prohibited`, `none`, `neither`, `nor`).
- Double-negative fee awareness: `"no fee"` / `"without a fee"` is treated as free-equivalent rather than a raw negation, avoiding false contradictions against `"free"` while still contradicting paid rules (`$15` / `fee`).
- Subset-tolerant numeric gate: claims citing a valid subset of numbers from a multi-number sentence (e.g., `"9:00 AM"` vs `"9:00 AM to 6:00 PM"`) no longer trigger false numeric contradictions.
- Invented numbers on numberless policy sentences are capped at `PARTIAL` even when lexical coverage is ≥ 0.50 (and `UNSUPPORTED` below 0.50).
- Generic nouns (`item`, `thing`, `product`, `purchase`) do not trigger omission flags on their own.
- CLI validation/IO errors go to `stderr`, with `--answer-file`, `--fail-on`, `--version`, and a `groundcheck` console script entry point.

## 3. Evaluation

Run the core and adversarial benchmarks with zero external dependencies:

```bash
python scripts/eval.py
```

Core fixtures (`fixtures/cases.json`) remain verbatim with `docs/04_TEST_FIXTURES_AND_EVAL.md`. Adversarial cases live in `fixtures/adversarial_cases.json`.

## 4. Next Steps (Beyond the Deterministic Core)

1. **Optional local NLI verifier** for borderline lexical matches (`0.35 <= coverage < 0.75`) while keeping deterministic numeric/polarity gates as hard overrides.
2. **Unit-aware quantity extraction** (pairing canonical values with dimension tags: `money`, `duration`, `time`, `percent`).
3. **Structured rule parsing** for subject, action, precondition, and exception clauses to detect quantifier drops and implicit requirements.
4. **Larger labeled benchmark** (100+ real support Q/A pairs) to calibrate thresholds and track false-positive/false-negative rates over time.
