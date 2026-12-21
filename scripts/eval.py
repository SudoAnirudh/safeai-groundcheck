"""Stdlib-only evaluation runner for core and adversarial grounding fixtures."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from groundcheck import check_grounding  # noqa: E402

POLICY_PATH = ROOT / "fixtures/policy.txt"
SUITES = [
    ("core", ROOT / "fixtures/cases.json"),
    ("adversarial", ROOT / "fixtures/adversarial_cases.json"),
]


def run_eval() -> int:
    policy = POLICY_PATH.read_text(encoding="utf-8")
    total = 0
    passed = 0
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()

    for suite_name, path in SUITES:
        cases = json.loads(path.read_text(encoding="utf-8"))
        print(f"=== Suite: {suite_name} ({len(cases)} cases) ===")
        for case in cases:
            total += 1
            report = check_grounding(policy, case["answer"])
            actual_claims = [c.verdict.value for c in report.claims]
            actual_overall = report.overall_verdict.value
            expected_overall = case["expected_overall_verdict"]

            ok = (
                actual_claims == case["expected_claim_verdicts"]
                and actual_overall == expected_overall
            )
            if "expected_omissions" in case:
                actual_omissions = [o.policy_sentence for o in report.omissions]
                ok = ok and actual_omissions == case["expected_omissions"]

            if actual_overall == expected_overall:
                tp[expected_overall] += 1
            else:
                fp[actual_overall] += 1
                fn[expected_overall] += 1

            status = "PASS" if ok else "FAIL"
            if ok:
                passed += 1
            print(f"[{status}] {case['id']}: expected={expected_overall} actual={actual_overall}")
            if not ok:
                print(f"       expected_claims={case['expected_claim_verdicts']} actual_claims={actual_claims}")
                if "expected_omissions" in case:
                    print(
                        f"       expected_omissions={case['expected_omissions']} "
                        f"actual_omissions={[o.policy_sentence for o in report.omissions]}"
                    )

    print(f"\nOverall accuracy: {passed}/{total} ({passed / total:.1%})")
    print("Per-verdict precision / recall:")
    for verdict in ("SUPPORTED", "PARTIAL", "UNSUPPORTED", "CONTRADICTS"):
        prec_denom = tp[verdict] + fp[verdict]
        rec_denom = tp[verdict] + fn[verdict]
        if prec_denom == 0 and rec_denom == 0:
            continue
        prec = f"{tp[verdict] / prec_denom:.1%}" if prec_denom else "n/a"
        rec = f"{tp[verdict] / rec_denom:.1%}" if rec_denom else "n/a"
        print(f"  {verdict:<12} precision={prec:<6} recall={rec:<6} (tp={tp[verdict]}, fp={fp[verdict]}, fn={fn[verdict]})")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(run_eval())
