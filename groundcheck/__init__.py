"""Deterministic, standard-library-only policy grounding."""
from .models import ClaimResult, GroundingReport, OmissionFlag, Verdict
from .scorer import check_grounding

__all__ = ["ClaimResult", "GroundingReport", "OmissionFlag", "Verdict", "check_grounding"]
