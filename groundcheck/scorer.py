"""Single-sentence lexical matching with deterministic contradiction gates."""
from dataclasses import dataclass
import re

from .models import ClaimResult, GroundingReport, OmissionFlag, Verdict
from .splitter import (
    MANDATORY_RE, content_tokens, extract_numbers, has_negation,
    negation_terms, normalize_text, split_claims, split_sentences,
)

GENERIC_TOPIC_TOKENS = frozenset({"item", "thing", "product", "purchase"})
NO_FEE_RE = re.compile(r"\b(?:no|without(?:\s+a|\s+any)?)\s+(?:fee|fees|cost|costs|charge|charges)\b", re.I)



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


def _is_free_equivalent(text: str, tokens: frozenset[str]) -> bool:
    return "free" in tokens or bool(NO_FEE_RE.search(text))


def _is_paid(text: str, tokens: frozenset[str]) -> bool:
    if NO_FEE_RE.search(text):
        return False
    return bool(tokens & {"fee", "cost", "charge"}) or bool(re.search(r"[$£€]\s*\d", text))


def _polarity_flip(claim: str, sentence: PolicySentence) -> bool:
    claim_tokens = content_tokens(claim)
    policy_tokens = sentence.tokens
    claim_free = _is_free_equivalent(claim, claim_tokens)
    policy_free = _is_free_equivalent(sentence.text, policy_tokens)
    claim_paid = _is_paid(claim, claim_tokens)
    policy_paid = _is_paid(sentence.text, policy_tokens)
    if (claim_free and policy_paid) or (policy_free and claim_paid):
        return True
    claim_no_fee = bool(NO_FEE_RE.search(claim))
    policy_no_fee = bool(NO_FEE_RE.search(sentence.text))
    if claim_no_fee or policy_no_fee:
        # "no fee" / "without a fee" carries free-equivalent polarity, not a raw action negation.
        return False
    return has_negation(claim) != bool(sentence.negation_terms)


def score_claim(claim: str, policy_sentences: list[PolicySentence] | list[str]) -> ClaimResult:
    """Score against one best sentence; applicable conflict gates precede coverage."""
    best, coverage = _best(content_tokens(claim), _indexed(policy_sentences))
    if best is None:
        return ClaimResult(claim, Verdict.UNSUPPORTED, 0.0, None, "No content-token evidence in policy")
    numbers = extract_numbers(claim)
    if coverage >= 0.35 and numbers and best.numbers and not numbers.issubset(best.numbers):
        verdict, reason = Verdict.CONTRADICTS, "Numeric mismatch against matched policy rule"
    elif coverage >= 0.40 and _polarity_flip(claim, best):
        verdict, reason = Verdict.CONTRADICTS, "Negation or polarity reversal against matched policy rule"
    elif numbers and not best.numbers:
        verdict = Verdict.UNSUPPORTED if coverage < 0.50 else Verdict.PARTIAL
        reason = "Invented metric or timeframe without matching numeric evidence"
    else:
        verdict = Verdict.SUPPORTED if coverage >= 0.75 else Verdict.PARTIAL if coverage >= 0.35 else Verdict.UNSUPPORTED
        reason = f"Content-token coverage {coverage:.2%} against matched policy rule"
    return ClaimResult(claim, verdict, coverage, best.text, reason)


def _specific_topics(tokens: frozenset[str]) -> frozenset[str]:
    specific = tokens - GENERIC_TOPIC_TOKENS
    return specific if specific else tokens


def _find_omissions_with_matches(
    answer: str,
    sentences: list[PolicySentence],
    matched: list[PolicySentence],
) -> list[OmissionFlag]:
    answer_tokens = content_tokens(answer)
    omissions = []
    for sentence in sentences:
        if not sentence.is_mandatory or not sentence.condition_tokens:
            continue
        topic = _specific_topics(sentence.topic_tokens)
        relevant = (bool(topic & answer_tokens)
                    or len(sentence.tokens & answer_tokens) >= 2
                    or any(topic & _specific_topics(other.topic_tokens) for other in matched))
        present = sentence.condition_tokens & answer_tokens
        if relevant and len(present) / len(sentence.condition_tokens) < 0.50:
            omissions.append(OmissionFlag(
                sentence.text, sorted(sentence.condition_tokens - answer_tokens),
                "Relevant mandatory condition has less than 50% condition-token coverage",
            ))
    return omissions


def find_omissions(answer: str, policy_sentences: list[PolicySentence] | list[str]) -> list[OmissionFlag]:
    """Flag relevant mandatory sentences with less than half their conditions covered.

    Core topics are the subject before the requirement marker. Relevance may
    also pass through a policy sentence matched by an answer claim at >=0.35.
    Generic nouns (e.g. 'item', 'product') do not establish relevance alone.
    This is a lexical heuristic, not a general grammatical condition parser.
    """
    sentences = _indexed(policy_sentences)
    matched = []
    for claim in split_claims(answer):
        best, coverage = _best(content_tokens(claim), sentences)
        if best is not None and coverage >= 0.35:
            matched.append(best)
    return _find_omissions_with_matches(answer, sentences, matched)


def check_grounding(policy_text: str, answer_text: str) -> GroundingReport:
    """Return per-claim results, omissions and the highest-severity overall verdict."""
    sentences = index_policy(policy_text)
    by_text = {s.text: s for s in sentences}
    claims = [score_claim(claim, sentences) for claim in split_claims(answer_text)]
    matched = [by_text[c.evidence] for c in claims if c.evidence in by_text and c.score >= 0.35]
    omissions = _find_omissions_with_matches(answer_text, sentences, matched)
    priority = (Verdict.CONTRADICTS, Verdict.UNSUPPORTED, Verdict.PARTIAL, Verdict.SUPPORTED)
    overall = next((v for v in priority if any(c.verdict == v for c in claims)), Verdict.UNSUPPORTED)
    if overall == Verdict.SUPPORTED and omissions:
        overall = Verdict.PARTIAL
    return GroundingReport(claims, omissions, overall)
