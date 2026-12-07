# Test Fixtures & Evaluation Plan

All 5 test cases share a single, realistic customer-support policy document (`fixtures/policy.txt`). Cases 1–3 fulfill SafeAI's **Core** requirement (one supported, one unsupported, one in between); Cases 4–5 fulfill the **Stretch** requirements (contradicts, off-topic, and omitted required facts).

---

## 1. Reference Policy Document (`fixtures/policy.txt`)

```text
Standard hardware purchases may be returned within 30 days of delivery for a full refund.
Returned items must include the original receipt and remain in unopened packaging.
Opened electronics are eligible for store credit only and incur a $15 restocking fee.
Digital downloads and gift cards are non-refundable after purchase.
Defective items reported within 14 days qualify for a free standard replacement shipment.
Customer support operates Monday through Friday from 9:00 AM to 6:00 PM IST via email only.
```

---

## 2. Five Evaluation Cases (`fixtures/cases.json`)

### Case 1 — Supported (Core)
- **AI Answer:** `"You can return standard hardware within 30 days of delivery for a full refund, provided you include the original receipt and keep it in unopened packaging."`
- **Expected Claims & Verdicts:**
  - Claim 1 (`"You can return standard hardware within 30 days of delivery for a full refund"`): `SUPPORTED` (coverage `>= 0.75`, number `30` matches).
  - Claim 2 (`"provided you include the original receipt and keep it in unopened packaging"`): `SUPPORTED` (coverage `>= 0.75`).
- **Expected Omissions:** `[]` (none)
- **Overall Verdict:** `SUPPORTED`

### Case 2 — Unsupported / Hallucinated (Core)
- **AI Answer:** `"You can call our 24/7 phone hotline anytime for a free overnight courier pickup on any return."`
- **Expected Claims & Verdicts:**
  - Claim 1: `UNSUPPORTED` (coverage `< 0.35`; `"24/7 phone hotline"`, `"overnight courier pickup"` do not exist in the policy).
- **Overall Verdict:** `UNSUPPORTED`

### Case 3 — In Between / Partial + Omitted Required Fact (Core + Stretch)
- **AI Answer:** `"Standard hardware purchases can be returned within 30 days of delivery for a full refund."`
- **Expected Claims & Verdicts:**
  - Claim 1: `SUPPORTED` (coverage `>= 0.75`, matches sentence 1).
- **Expected Omissions (Stretch):**
  - Flags sentence 2 (`"Returned items must include the original receipt and remain in unopened packaging."`) because the answer addresses returns (`return`) but omits the mandatory `original`, `receipt`, `unopened`, `packaging` conditions.
- **Overall Verdict:** `PARTIAL` (due to omitted mandatory condition; or `SUPPORTED` at claim level with `omissions` non-empty).

### Case 4 — Contradicts via Negation Flip & Number Mismatch (Stretch)
- **AI Answer:** `"Digital downloads are refundable within 7 days of purchase."`
- **Expected Claims & Verdicts:**
  - Claim 1: `CONTRADICTS` — Lexical overlap with sentence 4 (`"Digital downloads and gift cards are non-refundable after purchase."`) is high, but Gate B catches `refundable` vs `non-refundable` (and Gate A catches `7` if compared against `30`/`14`).
- **Overall Verdict:** `CONTRADICTS`

### Case 5 — Off Topic (Stretch)
- **AI Answer:** `"Our shipping partner is headquartered in Bengaluru and operates 12 regional sorting hubs."`
- **Expected Claims & Verdicts:**
  - Claim 1: `UNSUPPORTED` (coverage `< 0.35`, zero policy evidence).
- **Overall Verdict:** `UNSUPPORTED`

---

## 3. Unit Test Matrix (`tests/test_grounding.py`)

| Test Name | Target | Assertion |
| :--- | :--- | :--- |
| `test_fixture_cases[1..5]` | End-to-end `check_grounding` | Matches expected per-claim verdicts and overall verdict for all 5 cases. |
| `test_split_claims_preserves_noun_lists` | `splitter.split_claims` | Does not split `"original receipt and unopened packaging"` into a separate claim. |
| `test_numeric_mismatch_overrides_overlap` | `scorer.score_claim` | `"Returns accepted within 14 days"` against 30-day policy returns `CONTRADICTS`. |
| `test_negation_flip_overrides_overlap` | `scorer.score_claim` | `"Digital downloads are refundable"` against `non-refundable` returns `CONTRADICTS`. |
| `test_cli_json_exit_code` | `cli.main` | `--json` flag outputs valid JSON matching `GroundingReport` schema and exits `0`. |
