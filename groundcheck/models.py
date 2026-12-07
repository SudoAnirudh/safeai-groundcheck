"""Public report contracts; frozen fields match the specification."""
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
    score: float
    evidence: str | None
    reason: str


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
