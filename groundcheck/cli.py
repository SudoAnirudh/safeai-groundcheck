"""Command-line output and input validation."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path

from .scorer import check_grounding


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage()
        self.exit(1, f"{self.prog}: error: {message}\n")


def main(argv: list[str] | None = None) -> int:
    """Print a terminal report or JSON; return 0 on success and 1 on input errors."""
    parser = _Parser(prog="groundcheck", description="Check answer claims against a plain-text policy.")
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--answer", required=True)
    parser.add_argument("--json", action="store_true", dest="json_output")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)
    try:
        policy = args.policy.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"groundcheck: error: cannot read policy: {exc}")
        return 1
    if not policy.strip() or not args.answer.strip():
        print("groundcheck: error: policy and answer must be non-empty")
        return 1
    report = check_grounding(policy, args.answer)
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
    return 0
