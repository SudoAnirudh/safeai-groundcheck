# System Architecture: `safeai-groundcheck`

## 1. High-Level Pipeline
The checker processes inputs through four sequential, stateless stages. Splitting the answer into atomic claims before matching prevents a grounded first clause from masking a hallucinated second clause.

```text
Policy Text ──▶ [1. Policy Indexer] ──────────────────────┐
                                                          ▼
AI Answer   ──▶ [2. Claim Splitter] ──▶ [3. Gated Scorer] ──▶ [4. Verdict & Omission Reporter]
```

## 2. Module Boundaries

| Module | Responsibility | Public Interface |
| :--- | :--- | :--- |
| `groundcheck/models.py` | Immutable dataclasses for claims, evidence, verdicts, and full report. | `Verdict`, `ClaimResult`, `OmissionFlag`, `GroundingReport` |
| `groundcheck/splitter.py` | Sentence segmentation, clause splitting, token normalization, number/negation extraction. | `split_sentences(text)`, `split_claims(answer)`, `extract_numbers(text)`, `has_negation(text)` |
| `groundcheck/scorer.py` | Policy matching, numeric/polarity override gates, coverage scoring, and omission detection. | `score_claim(claim, policy_sentences)`, `find_omissions(answer, policy_sentences)`, `check_grounding(policy, answer)` |
| `groundcheck/cli.py` | Argument parsing, file loading, human-readable table formatting, and `--json` output. | `main(argv=None) -> int` |

## 3. Data Contracts (`groundcheck/models.py`)

```python
from dataclasses import dataclass, field
from enum import Enum

class Verdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIAL = "PARTIAL"
    UNSUPPORTED = "UNSUPPORTED"
    CONTRADICTS = "CONTRADICTS"

@dataclass(frozen=True)
class ClaimResult:
    claim: str
    verdict: Verdict
    score: float                  # 0.00 to 1.00 content-token coverage
    evidence: str | None          # Best-matching policy sentence (None if score == 0)
    reason: str                   # Human-readable explanation of gate or score

@dataclass(frozen=True)
class OmissionFlag:
    policy_sentence: str
    missing_terms: list[str]
    reason: str

@dataclass(frozen=True)
class GroundingReport:
    claims: list[ClaimResult]
    omissions: list[OmissionFlag] = field(default_factory=list)
    overall_verdict: Verdict = Verdict.SUPPORTED
```

## 4. Stage-by-Stage Specification

### Stage 1: Policy Indexer
1. Split `policy_text` into sentences on `[.!?]+` followed by whitespace or EOF (preserving decimal numbers like `$15.00`).
2. For each policy sentence, precompute:
   - `tokens`: lowercase alphanumeric content tokens with English stopwords removed and lightweight suffix normalization (`returns -> return`, `days -> day`, `unopened -> unopened`, `refundable -> refund`).
   - `numbers`: normalized numeric values + unit hints (e.g., `30`, `15`, `7`).
   - `negation_terms`: set of explicit negation/exclusion tokens (`not`, `no`, `never`, `non-refundable`, `cannot`, `excluded`, `without`).
   - `is_mandatory`: boolean `True` if the sentence contains `must`, `required`, `require`, `only if`, `provided that`, or `need`.

### Stage 2: Atomic Claim Splitter
1. Split `answer_text` into sentences.
2. Split compound sentences on `;` and on `, and `, `, but `, `, however ` **only when** both resulting fragments contain at least 3 content tokens (prevents breaking simple noun lists like `"receipt and unopened packaging"`).
3. Strip leading/trailing whitespace and drop empty fragments.

### Stage 3: Gated Scorer (`score_claim`)
For each atomic `claim`:
1. Compute `coverage(claim, sent)` against every indexed policy sentence:
   $$\text{coverage} = \frac{|\text{tokens}(\text{claim}) \cap \text{tokens}(\text{sent})|}{|\text{tokens}(\text{claim})|}$$
   (If $|\text{tokens}(\text{claim})| = 0$, return `UNSUPPORTED` with score `0.0`.)
2. Select `best_sent` maximizing `coverage` (tie-break by Jaccard similarity).
3. **Gate A — Numeric Conflict Gate:**
   - Extract `claim_nums = extract_numbers(claim)` and `sent_nums = extract_numbers(best_sent)`.
   - If `claim_nums` is non-empty and `sent_nums` is non-empty and `claim_nums != sent_nums` (e.g., claim says `14` or `7` while policy says `30`), immediately return `Verdict.CONTRADICTS` with reason `"Numeric mismatch against matched policy rule"`.
   - If `claim_nums` is non-empty and `sent_nums` is empty and `coverage < 0.50`, return `Verdict.UNSUPPORTED` (invented metric/timeframe).
4. **Gate B — Negation & Polarity Gate:**
   - Check if `has_negation(claim) != has_negation(best_sent)` when `coverage >= 0.40` (indicating they discuss the same subject/action, e.g., `"digital downloads"` + `"refund"`).
   - Also check explicit antonym pairs (`non-refundable` vs `refundable`, `free` vs `fee`/`$15`).
   - If polarity is inverted, immediately return `Verdict.CONTRADICTS` with reason `"Negation or polarity reversal against matched policy rule"`.
5. **Gate C — Coverage Thresholds:**
   - `coverage >= 0.75` → `Verdict.SUPPORTED`
   - `0.35 <= coverage < 0.75` → `Verdict.PARTIAL`
   - `coverage < 0.35` → `Verdict.UNSUPPORTED`

### Stage 4: Omission Detection & Overall Verdict
- **Omissions:** For each `is_mandatory` policy sentence, if it shares `>= 2` content tokens with the full `answer_text` (meaning the answer touched that topic, e.g., `return`) but `< 50%` of the mandatory sentence's non-topic condition tokens appear in `answer_text` (e.g., `receipt`, `unopened`, `packaging`), emit an `OmissionFlag`.
- **Overall Verdict Rollup:**
  - Any `CONTRADICTS` → `CONTRADICTS`
  - Else any `UNSUPPORTED` → `UNSUPPORTED` (or `PARTIAL` if other claims are `SUPPORTED` and user wants mixed rollup; default: `CONTRADICTS > UNSUPPORTED > PARTIAL > SUPPORTED`, with `PARTIAL` also triggered if all claims are `SUPPORTED` but `len(omissions) > 0`).
