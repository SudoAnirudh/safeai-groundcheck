"""Fixture evaluation and focused checks of rule boundaries."""
from dataclasses import FrozenInstanceError, asdict
import json
from pathlib import Path
import subprocess
import sys

import pytest

from groundcheck import Verdict, check_grounding
from groundcheck.cli import main
from groundcheck.scorer import find_omissions, index_policy, score_claim
from groundcheck.splitter import content_tokens, extract_numbers, has_negation, split_claims, split_sentences

ROOT = Path(__file__).resolve().parents[1]
POLICY = (ROOT / "fixtures/policy.txt").read_text(encoding="utf-8")
CASES = json.loads((ROOT / "fixtures/cases.json").read_text(encoding="utf-8"))
ADVERSARIAL_CASES = json.loads((ROOT / "fixtures/adversarial_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=lambda c: str(c["id"]))
def test_fixture_cases(case):
    report = check_grounding(POLICY, case["answer"])
    assert [c.verdict.value for c in report.claims] == case["expected_claim_verdicts"]
    assert report.overall_verdict.value == case["expected_overall_verdict"]
    if "expected_omissions" in case:
        assert [o.policy_sentence for o in report.omissions] == case["expected_omissions"]
    assert all(0 <= c.score <= 1 for c in report.claims)
    assert all(c.evidence in split_sentences(POLICY) for c in report.claims if c.evidence)


def test_split_claims_preserves_noun_lists():
    answer = "You can return items within 30 days with an original receipt and unopened packaging."
    assert split_claims(answer) == [answer]


@pytest.mark.parametrize("delimiter", ["; ", ", and ", ", but ", ", however ", ", provided ", ", unless ", ", as long as "])
def test_split_claims_guarded_delimiters(delimiter):
    answer = "Customers return unused hardware" + delimiter + "customers retain original receipts."
    assert len(split_claims(answer)) == 2
    short = "Customers return unused hardware" + delimiter + "receipt."
    assert split_claims(short) == [short]


def test_sentence_decimals():
    assert split_sentences("Fee is $15.00. Refund is $20.50! Why?") == [
        "Fee is $15.00.", "Refund is $20.50!", "Why?",
    ]


@pytest.mark.parametrize("text, expected", [
    ("$15 restocking fee", {"15"}), ("30-day window", {"30"}),
    ("$0015.00 and €1,250.50", {"15", "1250.5"}), ("24/7", {"24", "7"}),
])
def test_extract_numbers(text, expected):
    assert extract_numbers(text) == expected


@pytest.mark.parametrize("marker", ["not", "no", "never", "non-refundable", "cannot", "excluded", "without"])
def test_negation_markers(marker):
    assert has_negation("Items are " + marker)
    assert not has_negation("notable products")


def test_numeric_mismatch_overrides_overlap():
    result = score_claim("Returns accepted within 14 days", ["Returns accepted within 30 days."])
    assert result.verdict == Verdict.CONTRADICTS
    assert result.score >= 0.75
    assert result.reason == "Numeric mismatch against matched policy rule"


def test_numeric_conflict_requires_relevance():
    result = score_claim("Our company operates 12 regional sorting hubs", ["Support operates from 9 to 6."])
    assert result.score < 0.35
    assert result.verdict == Verdict.UNSUPPORTED


def test_negation_flip_overrides_overlap():
    result = score_claim("Digital downloads are refundable", ["Digital downloads are non-refundable."])
    assert result.verdict == Verdict.CONTRADICTS
    assert result.score == 1


@pytest.mark.parametrize("claim, policy", [
    ("Electronics incur a free restocking service", "Electronics incur a $15 restocking fee."),
    ("Electronics incur a $15 restocking fee", "Electronics incur a free restocking service."),
])
def test_free_fee_polarity(claim, policy):
    assert score_claim(claim, [policy]).verdict == Verdict.CONTRADICTS


@pytest.mark.parametrize("claim, expected", [
    ("alpha beta gamma delta", Verdict.SUPPORTED),
    ("alpha beta gamma epsilon", Verdict.SUPPORTED),
    ("alpha beta epsilon zeta", Verdict.PARTIAL),
    ("alpha epsilon zeta theta", Verdict.UNSUPPORTED),
])
def test_coverage_thresholds(claim, expected):
    assert score_claim(claim, ["alpha beta gamma delta"]).verdict == expected


def test_omission_condition_threshold():
    policy = index_policy("Returned items must include original receipt and unopened packaging.")
    assert len(find_omissions("Return items with receipt.", policy)) == 1
    assert find_omissions("Return items with original receipt.", policy) == []
    assert find_omissions("Customer support by email.", policy) == []


def test_omission_transitive_topic():
    policy = index_policy("Hardware returns receive full refunds. Returns must include original receipt.")
    omissions = find_omissions("Hardware receives full refunds.", policy)
    assert len(omissions) == 1
    assert omissions[0].missing_terms == ["original", "receipt"]


def test_mixed_answer_and_rollup():
    report = check_grounding(POLICY, "Returns are accepted within 30 days, and we provide free overnight courier pickup.")
    assert [c.verdict for c in report.claims] == [Verdict.SUPPORTED, Verdict.UNSUPPORTED]
    assert report.overall_verdict == Verdict.UNSUPPORTED


def test_empty_and_no_evidence():
    assert check_grounding(POLICY, "").overall_verdict == Verdict.UNSUPPORTED
    result = score_claim("the and", split_sentences(POLICY))
    assert result.verdict == Verdict.UNSUPPORTED and result.evidence is None and result.score == 0
    assert score_claim("hardware", []).evidence is None


def test_frozen_report_and_determinism():
    first = check_grounding(POLICY, CASES[0]["answer"])
    assert first == check_grounding(POLICY, CASES[0]["answer"])
    with pytest.raises(FrozenInstanceError):
        first.overall_verdict = Verdict.PARTIAL


def test_cli_json_exit_code(capsys):
    answer = CASES[0]["answer"]
    assert main(["--policy", str(ROOT / "fixtures/policy.txt"), "--answer", answer, "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(json.dumps(asdict(check_grounding(POLICY, answer))))


@pytest.mark.parametrize("args", [[], ["--unknown"], ["--policy", "missing-policy.txt", "--answer", "Return items"],
    ["--policy", str(ROOT / "fixtures/policy.txt"), "--answer", "   "]])
def test_cli_invalid_inputs(args, capsys):
    assert main(args) == 1
    assert "error:" in "".join(capsys.readouterr())


def test_module_entrypoint():
    result = subprocess.run([sys.executable, "-m", "groundcheck", "--policy", str(ROOT / "fixtures/policy.txt"),
                             "--answer", CASES[0]["answer"], "--json"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["overall_verdict"] == "SUPPORTED"


def test_policy_fixture_verbatim():
    specification = (ROOT / "docs/04_TEST_FIXTURES_AND_EVAL.md").read_text()
    assert POLICY == specification.split("```text\n", 1)[1].split("```", 1)[0]
    assert len(CASES) == 5
    for case, section in zip(CASES, specification.split("### Case ")[1:]):
        assert case["answer"] == section.split('**AI Answer:** `"', 1)[1].split('"`', 1)[0]


@pytest.mark.parametrize("marker", ["nonrefundable", "don't", "can't", "won't", "isn't", "aren't", "ineligible", "prohibited", "none"])
def test_expanded_negation_markers(marker):
    assert has_negation(f"Items are {marker} here")


def test_double_negative_fee_polarity():
    free_policy = ["Defective items reported within 14 days qualify for a free standard replacement shipment."]
    paid_policy = ["Opened electronics are eligible for store credit only and incur a $15 restocking fee."]
    claim = "Defective items reported within 14 days qualify for a standard replacement shipment with no fee."
    assert score_claim(claim, free_policy).verdict == Verdict.SUPPORTED
    paid_claim = "Opened electronics are eligible for store credit only with no restocking fee."
    assert score_claim(paid_claim, paid_policy).verdict == Verdict.CONTRADICTS


def test_numeric_subset_does_not_contradict():
    policy = ["Customer support operates Monday through Friday from 9:00 AM to 6:00 PM IST via email only."]
    result = score_claim("Customer support operates Monday through Friday from 9:00 AM via email only.", policy)
    assert result.verdict == Verdict.SUPPORTED


def test_invented_number_high_coverage_capped_at_partial():
    policy = ["Digital downloads and gift cards are non-refundable after purchase."]
    result = score_claim("Digital downloads and gift cards are non-refundable after 30 days of purchase.", policy)
    assert result.verdict == Verdict.PARTIAL
    assert result.score >= 0.50
    assert result.reason == "Invented metric or timeframe without matching numeric evidence"


def test_generic_topic_does_not_trigger_omission():
    policy = index_policy(POLICY)
    omissions = find_omissions("Defective items reported within 14 days qualify for a free standard replacement shipment.", policy)
    assert omissions == []


def test_cli_errors_go_to_stderr(capsys):
    assert main(["--policy", "missing-policy.txt", "--answer", "Return items"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "error:" in captured.err


def test_cli_answer_file_and_fail_on(tmp_path):
    answer_file = tmp_path / "answer.txt"
    answer_file.write_text("Digital downloads are refundable within 7 days of purchase.", encoding="utf-8")
    assert main(["--policy", str(ROOT / "fixtures/policy.txt"), "--answer-file", str(answer_file)]) == 0
    assert main([
        "--policy", str(ROOT / "fixtures/policy.txt"),
        "--answer-file", str(answer_file),
        "--fail-on", "CONTRADICTS",
    ]) == 2
    assert main([
        "--policy", str(ROOT / "fixtures/policy.txt"),
        "--answer", CASES[0]["answer"],
        "--fail-on", "PARTIAL",
    ]) == 0


def test_cli_version(capsys):
    assert main(["--version"]) == 0
    assert "groundcheck" in capsys.readouterr().out


@pytest.mark.parametrize("case", ADVERSARIAL_CASES, ids=lambda c: c["id"])
def test_adversarial_cases(case):
    report = check_grounding(POLICY, case["answer"])
    assert [c.verdict.value for c in report.claims] == case["expected_claim_verdicts"]
    assert report.overall_verdict.value == case["expected_overall_verdict"]
    if "expected_omissions" in case:
        assert [o.policy_sentence for o in report.omissions] == case["expected_omissions"]
