"""Command-line output and input validation."""
import argparse
from dataclasses import asdict
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import sys

from .models import Verdict
from .scorer import check_grounding

_SEVERITY_ORDER = {
    Verdict.SUPPORTED: 0,
    Verdict.PARTIAL: 1,
    Verdict.UNSUPPORTED: 2,
    Verdict.CONTRADICTS: 3,
}


def _package_version() -> str:
    try:
        return version("safeai-groundcheck")
    except PackageNotFoundError:
        return "0.1.0"


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        self.exit(1, f"{self.prog}: error: {message}\n")


def main(argv: list[str] | None = None) -> int:
    """Print a terminal report or JSON; return 0 on success, 1 on input errors, 2 on --fail-on."""
    parser = _Parser(prog="groundcheck", description="Check answer claims against a plain-text policy.")
    parser.add_argument("--policy", required=True, type=Path)
    answer_group = parser.add_mutually_exclusive_group(required=True)
    answer_group.add_argument("--answer")
    answer_group.add_argument("--answer-file", type=Path)
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument("--fail-on", choices=["PARTIAL", "UNSUPPORTED", "CONTRADICTS"])
    parser.add_argument("--version", action="version", version=f"%(prog)s {_package_version()}")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    try:
        policy = args.policy.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"groundcheck: error: cannot read policy: {exc}", file=sys.stderr)
        return 1
    if args.answer_file is not None:
        try:
            answer = args.answer_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            print(f"groundcheck: error: cannot read answer file: {exc}", file=sys.stderr)
            return 1
    else:
        answer = args.answer
    if not policy.strip() or not answer.strip():
        print("groundcheck: error: policy and answer must be non-empty", file=sys.stderr)
        return 1
    report = check_grounding(policy, answer)
    if args.json_output:
        print(json.dumps(asdict(report), indent=2, ensure_ascii=False))
    else:
        print(f"Overall verdict: {report.overall_verdict.value}")
        for i, claim in enumerate(report.claims, 1):
            print(f"\n{i}. {claim.verdict.value} (coverage {claim.score:.2%}) — {claim.claim}")
            print(f"   Evidence: {claim.evidence or '(none)'}")
            print(f"   Reason: {claim.reason}")
        print(f"\nOmissions: {len(report.omissions)}")
        for omission in report.omissions:
            print(f"- {omission.policy_sentence}")
            print(f"  Missing terms: {', '.join(omission.missing_terms)}")
            print(f"  Reason: {omission.reason}")
    if args.fail_on and _SEVERITY_ORDER[report.overall_verdict] >= _SEVERITY_ORDER[Verdict(args.fail_on)]:
        return 2
    return 0
