# safeai-groundcheck

Deterministic claim-level grounding checker for AI customer-support answers. Python 3.11+, standard-library-only runtime, no API keys or network calls. It splits an answer into claims, matches each against policy sentences, applies numeric and polarity gates, and flags omitted mandatory conditions.

## Setup

From the repository root, create and activate an environment, then install the package and its sole direct development/test dependency, `pytest >= 8.0`:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

On Windows, activate with `.venv\Scripts\activate` instead. Editable installation uses setuptools as the packaging backend; it is not a runtime dependency. Pytest also installs its own transitive dependencies. No external NLP packages or model APIs are used.

## One-command run

After setup, run from the repository root, without manual `PYTHONPATH` changes:

```bash
pytest -v && python -m groundcheck --policy fixtures/policy.txt --answer "Returns are accepted within 30 days with an original receipt."
```

The sample reports `PARTIAL` with 50% coverage: it combines a return window and receipt condition from different policy sentences, but scoring uses one best sentence. It reports no omission because `original receipt` covers exactly half the four required condition tokens; omissions require strictly less than 50%.

For structured output:

```bash
python -m groundcheck --policy fixtures/policy.txt --answer "Digital downloads are refundable within 7 days of purchase." --json
```

Successful analysis exits `0` by default, including unsupported or contradictory answers. Pass `--fail-on {PARTIAL,UNSUPPORTED,CONTRADICTS}` to exit `2` when the overall verdict meets or exceeds that severity (useful in CI). Use `--answer-file <path>` for long or multi-line UTF-8 answers, and `--version` to print the installed version. Invalid arguments, unreadable/non-UTF-8 files, or blank inputs write errors to `stderr` and exit `1`. `--help` exits `0`. JSON contains `claims` (`claim`, `verdict`, `score`, `evidence`, `reason`), `omissions` (`policy_sentence`, `missing_terms`, `reason`), and `overall_verdict`.

Editable installation also exposes the `groundcheck` console script. To run the core + adversarial evaluation summary:

```bash
python scripts/eval.py
```

The library is also available directly:

```python
from groundcheck import check_grounding

report = check_grounding("Returns accepted within 30 days.", "Returns accepted within 14 days.")
print(report.overall_verdict.value)  # CONTRADICTS
```

## Rules and approved specification resolutions

- Split sentences without breaking decimals. Split semicolons, comma-prefixed `and`, `but`, `however`, and conditional `provided`, `unless`, `as long as` clauses only when both sides have at least three unique content tokens. Preserve conditional introducers and noun lists.
- Normalize case/Unicode and simple suffixes; remove function words. Match by claim-token coverage, then Jaccard similarity, then policy order. Evidence is absent when coverage is zero.
- Numeric disagreement overrides to `CONTRADICTS` only at coverage ≥0.35. Numeric values normalize currencies and decimals (`$15.00` → `15`); units remain in lexical tokens. Numbers without numeric evidence at coverage <0.50 are unsupported.
- Explicit negation or free/fee polarity reversal overrides at coverage ≥0.40. Otherwise, coverage ≥0.75 is `SUPPORTED`, ≥0.35 is `PARTIAL`, and lower coverage is `UNSUPPORTED`.
- Mandatory markers are `must`, `required`, `require`, `only if`, `provided that`, and `need`. The pre-marker subject supplies core topic tokens; the remaining content tokens supply conditions. Relevance requires one core topic token, two sentence tokens, or a shared topic through a matched policy sentence. Flag conditions covered by less than 50%, with missing terms sorted for deterministic output.
- Roll up `CONTRADICTS > UNSUPPORTED > PARTIAL > SUPPORTED`; omissions turn an otherwise supported report into `PARTIAL`. Empty library answers return `UNSUPPORTED`.
- Report dataclasses are frozen, with the list fields specified by the architecture. Freezing prevents field reassignment, not mutation of the contained lists.

`fixtures/policy.txt` reproduces the specification's policy verbatim. `fixtures/cases.json` preserves all five answer strings and expected verdicts, encoding the prose examples as JSON. Cases 1 and 3 also encode their prescribed omission expectations. The other cases do not prescribe omission results.

## Tests and observed limitations

The test suite covers all five fixtures, clause guards and noun lists, decimals/currencies/durations, numeric and polarity overrides, relevance and coverage thresholds, direct/transitive omissions, deterministic reports, JSON, module execution, and invalid CLI inputs.

The required adversarial mixed answer (`Returns are accepted within 30 days, and we provide free overnight courier pickup.`) produces `SUPPORTED` then `UNSUPPORTED`. The paraphrase `You have one month to send back unused goods.` produces `UNSUPPORTED`.

Three known failure modes:

1. **Paraphrase blindness:** `one month` and `send back unused goods` do not map to `30 days` and hardware returns. Lightweight stemming cannot establish semantic equivalence, so valid paraphrases can be partial or unsupported.
2. **Cross-sentence synthesis:** A claim combining facts from multiple sentences can be under-scored because evidence is restricted to one best sentence. The sample command demonstrates this. A combined claim can also trigger a numeric conflict when its numbers belong to separate rules.
3. **Scope/quantifier shifts:** `All items qualify for a free replacement` can appear supported despite dropping `Defective` and the 14-day reporting condition. A subject modifier is not an explicit negation; mandatory-marker omission checks do not capture every implicit qualifier.

Conditional splitting is lexical and does not model implication or exceptions. Negation can attach to the wrong action, and topic matching can over-flag generic words such as `item`. Scores measure token coverage, not calibrated confidence or logical entailment.

With more time: preserve deterministic numeric/polarity checks, evaluate a local NLI model for semantic matching, parse structured subject/condition/exception rules, and calibrate on 100+ human-labeled support examples. These are future directions, not installed dependencies.

## Specifications

- [PRD](docs/01_PRD.md)
- [Architecture and data contracts](docs/02_ARCHITECTURE.md)
- [Agentic workflow](docs/03_AGENTIC_WORKFLOW.md)
- [Fixtures and evaluation](docs/04_TEST_FIXTURES_AND_EVAL.md)
- [Failure modes and submission](docs/05_FAILURE_MODES_AND_SUBMISSION.md)
