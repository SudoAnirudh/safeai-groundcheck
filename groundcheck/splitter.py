"""Small, explicit lexical rules without external language models."""
import re
import unicodedata

# Function words and modal/requirement scaffolding do not measure topic coverage.
STOPWORDS = frozenset("""
a an the and or but however if as long that provided unless you your we our
it its they their this these those of for to from in on at by with within
through after before any all can could may might will would should must be
been being is are was were do does did have has had include keep remain
require required need only
""".split())
NEGATION_RE = re.compile(
    r"\b(?:not|no|never|none|neither|nor|non[-\s]?refundable|cannot|excluded|"
    r"ineligible|prohibited|without|can't|won't|don't|doesn't|didn't|isn't|"
    r"aren't|wasn't|weren't)\b",
    re.I,
)
MANDATORY_RE = re.compile(r"\b(?:must|required|require|only\s+if|provided\s+that|need)\b", re.I)
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
NUMBER_RE = re.compile(r"(?<!\w)(?:[$£€]\s*)?\d+(?:,\d{3})*(?:\.\d+)?")
CLAUSE_RE = re.compile(r";\s*|,\s+(?:and|but|however)\s+|,\s+(?=(?:provided|unless|as\s+long\s+as)\b)", re.I)


def normalize_text(text: str) -> str:
    """Normalize Unicode compatibility characters and case."""
    return unicodedata.normalize("NFKC", text).lower()


def stem(token: str) -> str:
    """Normalize a few common inflections, without a synonym dictionary."""
    if token == "refundable":
        return "refund"
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("ed") and token != "unopened":
        return token[:-2]
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def content_tokens(text: str) -> frozenset[str]:
    """Return unique normalized content tokens; numbers are retained."""
    normalized = normalize_text(text)
    normalized = re.sub(r"\bnon[-\s]?refundable\b", "refundable", normalized)
    return frozenset(stem(t) for t in TOKEN_RE.findall(normalized) if t not in STOPWORDS)


def split_sentences(text: str) -> list[str]:
    """Split at terminal punctuation followed by whitespace/EOF, preserving decimals."""
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def split_claims(answer: str) -> list[str]:
    """Split guarded coordinated/conditional clauses while preserving noun lists."""
    claims: list[str] = []
    for sentence in split_sentences(answer):
        remainder = sentence
        while True:
            for match in CLAUSE_RE.finditer(remainder):
                left, right = remainder[:match.start()].strip(), remainder[match.end():].strip()
                if len(content_tokens(left)) >= 3 and len(content_tokens(right)) >= 3:
                    claims.append(left)
                    remainder = right
                    break
            else:
                if remainder:
                    claims.append(remainder)
                break
    return claims


def extract_numbers(text: str) -> frozenset[str]:
    """Extract canonical numeric values from currencies, durations and other numbers.

    Unit hints remain in content tokens; 15 and $15.00 share the value '15'.
    String normalization avoids floating-point rounding for long decimals.
    """
    values = set()
    for match in NUMBER_RE.finditer(normalize_text(text)):
        value = re.sub(r"[$£€,\s]", "", match.group())
        whole, dot, fraction = value.partition(".")
        whole = whole.lstrip("0") or "0"
        fraction = fraction.rstrip("0")
        values.add(whole + ("." + fraction if dot and fraction else ""))
    return frozenset(values)


def negation_terms(text: str) -> frozenset[str]:
    """Extract the explicit exclusion markers used by the polarity gate."""
    return frozenset(m.group() for m in NEGATION_RE.finditer(normalize_text(text)))


def has_negation(text: str) -> bool:
    """Whether text contains an explicit negation/exclusion marker."""
    return bool(negation_terms(text))
