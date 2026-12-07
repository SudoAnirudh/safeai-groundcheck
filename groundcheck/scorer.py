"""Single-sentence lexical matching with deterministic contradiction gates."""
from dataclasses import dataclass
import re

from .models import ClaimResult, GroundingReport, OmissionFlag, Verdict
from .splitter import (
    MANDATORY_RE, content_tokens, extract_numbers, has_negation,
    negation_terms, normalize_text, split_claims, split_sentences,
)


@dataclass(frozen=True)
class PolicySentence:
    text: str
    tokens: frozenset[str]
    numbers: frozenset[str]
    negation_terms: frozenset[str]
    is_mandatory: bool
    topic_tokens: frozenset[str]
    condition_tokens: frozenset[str]


def index_policy(policy_text: str) -> list[PolicySentence]:
    """Precompute sentence features, using the pre-modal subject as core topic."""
    result = []
    for sentence in split_sentences(policy_text):
        tokens = content_tokens(sentence)
        mandatory = MANDATORY_RE.search(normalize_text(sentence))
        topic = content_tokens(normalize_text(sentence)[:mandatory.start()]) if mandatory else tokens
        conditions = tokens - topic if mandatory else frozenset()
        result.append(PolicySentence(sentence, tokens, extract_numbers(sentence),
                                     negation_terms(sentence), bool(mandatory), topic, conditions))
    return result


def _indexed(policy_sentences: list[PolicySentence] | list[str]) -> list[PolicySentence]:
    return [item for sentence in policy_sentences
            for item in (index_policy(sentence) if isinstance(sentence, str) else [sentence])]


def _best(claim_tokens: frozenset[str], sentences: list[PolicySentence]) -> tuple[PolicySentence | None, float]:
    if not claim_tokens or not sentences:
        return None, 0.0

    def rank(sentence: PolicySentence) -> tuple[float, float]:
        overlap = len(claim_tokens & sentence.tokens)
        return overlap / len(claim_tokens), overlap / len(claim_tokens | sentence.tokens)

    best = max(sentences, key=rank)  # Stable source order breaks remaining ties.
    coverage = rank(best)[0]
    return (best if coverage else None), coverage


def _polarity_flip(claim: str, sentence: PolicySentence) -> bool:
    if has_negation(claim) != bool(sentence.negation_terms):
        return True
    claim_tokens = content_tokens(claim)
    policy_tokens = sentence.tokens
    claim_paid = bool(claim_tokens & {"fee", "cost", "charge"}) or bool(re.search(r"[$£€]\s*\d", claim))
    policy_paid = bool(policy_tokens & {"fee", "cost", "charge"}) or bool(re.search(r"[$£€]\s*\d", sentence.text))
    return ("free" in claim_tokens and policy_paid) or ("free" in policy_tokens and claim_paid)


def score_claim(claim: str, policy_sentences: list[PolicySentence] | list[str]) -> ClaimResult:
    """Score against one best sentence; applicable conflict gates precede coverage."""
    best, coverage = _best(content_tokens(claim), _indexed(policy_sentences))
    if best is None:
        return ClaimResult(claim, Verdict.UNSUPPORTED, 0.0, None, "No content-token evidence in policy")
    numbers = extract_numbers(claim)
    if coverage >= 0.35 and numbers and best.numbers and numbers != best.numbers:
        verdict, reason = Verdict.CONTRADICTS, "Numeric mismatch against matched policy rule"
    elif numbers and not best.numbers and coverage < 0.50:
        verdict, reason = Verdict.UNSUPPORTED, "Invented metric or timeframe without matching numeric evidence"
    elif coverage >= 0.40 and _polarity_flip(claim, best):
        verdict, reason = Verdict.CONTRADICTS, "Negation or polarity reversal against matched policy rule"
    else:
        verdict = Verdict.SUPPORTED if coverage >= 0.75 else Verdict.PARTIAL if coverage >= 0.35 else Verdict.UNSUPPORTED
        reason = f"Content-token coverage {coverage:.2%} against matched policy rule"
    return ClaimResult(claim, verdict, coverage, best.text, reason)


def find_omissions(answer: str, policy_sentences: list[PolicySentence] | list[str]) -> list[OmissionFlag]:
    """Flag relevant mandatory sentences with less than half their conditions covered.

    Core topics are the subject before the requirement marker. Relevance may
    also pass through a policy sentence matched by an answer claim at >=0.35.
    This is a lexical heuristic, not a general grammatical condition parser.
    """
    sentences = _indexed(policy_sentences)
    answer_tokens = content_tokens(answer)
    matched = []
    for claim in split_claims(answer):
        best, coverage = _best(content_tokens(claim), sentences)
        if best is not None and coverage >= 0.35:
            matched.append(best)
    omissions = []
    for sentence in sentences:
        if not sentence.is_mandatory or not sentence.condition_tokens:
            continue
        relevant = (bool(sentence.topic_tokens & answer_tokens)
                    or len(sentence.tokens & answer_tokens) >= 2
                    or any(sentence.topic_tokens & other.topic_tokens for other in matched))
        present = sentence.condition_tokens & answer_tokens
        if relevant and len(present) / len(sentence.condition_tokens) < 0.50:
            omissions.append(OmissionFlag(
                sentence.text, sorted(sentence.condition_tokens - answer_tokens),
                "Relevant mandatory condition has less than 50% condition-token coverage",
            ))
    return omissions


def check_grounding(policy_text: str, answer_text: str) -> GroundingReport:
    """Return per-claim results, omissions and the highest-severity overall verdict."""
    sentences = index_policy(policy_text)
    claims = [score_claim(claim, sentences) for claim in split_claims(answer_text)]
    omissions = find_omissions(answer_text, sentences)
    priority = (Verdict.CONTRADICTS, Verdict.UNSUPPORTED, Verdict.PARTIAL, Verdict.SUPPORTED)
    overall = next((v for v in priority if any(c.verdict == v for c in claims)), Verdict.UNSUPPORTED)
    if overall == Verdict.SUPPORTED and omissions:
        overall = Verdict.PARTIAL
    return GroundingReport(claims, omissions, overall)
