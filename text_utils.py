# Text helpers

import re

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "of", "to", "in", "on", "for", "and", "or",
    "do", "does", "did", "i", "me", "my", "we", "our", "you", "your", "what", "how", "when", "where",
    "which", "who", "whose", "why", "can", "could", "should", "would", "will", "with", "about", "it",
    "its", "this", "that", "these", "those", "there", "tell", "more", "please", "get", "any", "some",
    "have", "has", "if", "so", "at", "by", "from", "as", "not", "no", "am", "um", "uh", "hey", "hi",
}


def stem(word):
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def content_terms(text):
    """Lower-cased, stemmed content words of a text (stop words removed), in order."""
    words = re.findall(r"[a-z0-9][a-z0-9\-]*", (text or "").lower())
    return [stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


def overlap_ratio(query, text):
    """Share of the query's content words that also appear in the text (0..1)."""
    terms = set(content_terms(query))
    if not terms:
        return 0.0
    return len(terms & set(content_terms(text))) / len(terms)


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a and b else 0.0
