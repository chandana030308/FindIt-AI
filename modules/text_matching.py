"""
modules/text_matching.py - Compares the TEXT of two item reports.

Pure Python (standard library only). No internet, no API key, no model download.

compare_text() combines four parts into one score between 0.0 and 1.0:

    item name            30%   shared words + similar spelling
    description          35%   TF-IDF cosine + weighted keyword overlap
    category             15%   same category (or "Others" = neutral)
    attributes           20%   colours, brands and model numbers mentioned
                               (left out when neither report mentions any)

When the attribute part is not available, the other parts are re-weighted so
the score is still out of 100%.

The numbers are simple, explainable heuristics, not a trained AI model.
"""

import math
import re
from collections import Counter
from difflib import SequenceMatcher

# ---------------------------------------------------------------------------
# Word lists
# ---------------------------------------------------------------------------
STOPWORDS = set(
    "a an the and or of with in on at to for from by is it its this that these those was were be been "
    "has have had my our your their there here very some any one two three found lost near inside "
    "small big large medium old new item thing".split()
)

COLOUR_ALIASES = {
    "black": "black", "white": "white", "red": "red", "blue": "blue", "green": "green",
    "yellow": "yellow", "orange": "orange", "purple": "purple", "pink": "pink", "brown": "brown",
    "grey": "grey", "gray": "grey", "silver": "silver", "gold": "gold", "golden": "gold",
    "beige": "beige", "cream": "beige", "maroon": "red", "navy": "blue", "violet": "purple",
    "teal": "green", "tan": "brown",
}

# word -> brand name
BRAND_ALIASES = {
    "apple": "apple", "iphone": "apple", "ipad": "apple", "macbook": "apple", "airpods": "apple",
    "samsung": "samsung", "galaxy": "samsung", "xiaomi": "xiaomi", "redmi": "xiaomi", "mi": "xiaomi",
    "oneplus": "oneplus", "realme": "realme", "oppo": "oppo", "vivo": "vivo", "nokia": "nokia",
    "motorola": "motorola", "google": "google", "pixel": "google", "sony": "sony", "boat": "boat",
    "jbl": "jbl", "bose": "bose", "dell": "dell", "hp": "hp", "lenovo": "lenovo", "thinkpad": "lenovo",
    "asus": "asus", "acer": "acer", "msi": "msi", "canon": "canon", "nikon": "nikon", "casio": "casio",
    "titan": "titan", "fastrack": "fastrack", "fossil": "fossil", "rolex": "rolex", "nike": "nike",
    "adidas": "adidas", "puma": "puma", "reebok": "reebok", "wildcraft": "wildcraft",
    "skybags": "skybags", "samsonite": "samsonite", "fitbit": "fitbit", "garmin": "garmin",
    "parker": "parker", "camlin": "camlin", "classmate": "classmate", "kindle": "amazon",
}

# Weights of the four parts (renormalised when attributes are unavailable)
PART_WEIGHTS = {"name": 0.30, "description": 0.35, "category": 0.15, "attributes": 0.20}


# ---------------------------------------------------------------------------
# Text preparation
# ---------------------------------------------------------------------------
def raw_words(text):
    """Lower-case alphanumeric words."""
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def stem(word):
    """Very light plural handling: wallets -> wallet, watches -> watch, keys -> key."""
    if len(word) > 4 and word.endswith(("sses", "shes", "ches", "xes", "zes")):
        return word[:-2]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text):
    """Meaningful, stemmed words (stop words and 1-letter words removed)."""
    tokens = []
    for word in raw_words(text):
        if word in STOPWORDS or (len(word) < 2 and not word.isdigit()):
            continue
        tokens.append(stem(word))
    return tokens


def jaccard(set_a, set_b):
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def containment(set_a, set_b):
    """Share of the smaller set that appears in the other set."""
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / min(len(set_a), len(set_b))


# ---------------------------------------------------------------------------
# TF-IDF helpers
# ---------------------------------------------------------------------------
def build_idf(texts):
    """Inverse document frequency for every word in a list of texts."""
    documents = [set(tokenize(text)) for text in texts]
    count = len(documents)
    document_frequency = Counter(token for doc in documents for token in doc)
    return {token: math.log((1 + count) / (1 + df)) + 1.0 for token, df in document_frequency.items()}


def _vector(tokens, idf):
    counts = Counter(tokens)
    return {token: (1 + math.log(n)) * idf.get(token, 1.0) for token, n in counts.items()}


def _cosine(vector_a, vector_b):
    shared = set(vector_a) & set(vector_b)
    dot = sum(vector_a[t] * vector_b[t] for t in shared)
    norm_a = math.sqrt(sum(v * v for v in vector_a.values()))
    norm_b = math.sqrt(sum(v * v for v in vector_b.values()))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


# ---------------------------------------------------------------------------
# The four parts
# ---------------------------------------------------------------------------
def name_similarity(name_a, name_b):
    tokens_a, tokens_b = set(tokenize(name_a)), set(tokenize(name_b))
    word_score = max(jaccard(tokens_a, tokens_b), 0.85 * containment(tokens_a, tokens_b))
    spelling = SequenceMatcher(None, " ".join(sorted(tokens_a)), " ".join(sorted(tokens_b))).ratio()
    return min(1.0, 0.75 * word_score + 0.25 * spelling)


def description_similarity(text_a, text_b, idf=None):
    """Returns (score, shared_keywords)."""
    idf = idf or {}
    tokens_a, tokens_b = tokenize(text_a), tokenize(text_b)
    set_a, set_b = set(tokens_a), set(tokens_b)
    shared = set_a & set_b
    if not shared:
        return 0.0, []

    cosine = _cosine(_vector(tokens_a, idf), _vector(tokens_b, idf))
    weight_shared = sum(idf.get(t, 1.0) for t in shared)
    weight_smaller = min(sum(idf.get(t, 1.0) for t in set_a), sum(idf.get(t, 1.0) for t in set_b))
    overlap = weight_shared / weight_smaller if weight_smaller else 0.0

    keywords = sorted(shared, key=lambda t: idf.get(t, 1.0), reverse=True)
    return min(1.0, 0.5 * cosine + 0.5 * overlap), keywords


def category_similarity(category_a, category_b):
    a, b = (category_a or "").strip().lower(), (category_b or "").strip().lower()
    if a and a == b:
        return 1.0
    if "others" in (a, b) or "other" in (a, b):
        return 0.5          # "Others" could be anything, so it is neutral
    return 0.0


def extract_attributes(text):
    """Colours, brands and model numbers mentioned in a text."""
    words = raw_words(text)
    return {
        "colours": {COLOUR_ALIASES[w] for w in words if w in COLOUR_ALIASES},
        "brands": {BRAND_ALIASES[w] for w in words if w in BRAND_ALIASES},
        "numbers": {w for w in words if any(c.isdigit() for c in w) and len(w) >= 2},
    }


def attribute_similarity(attrs_a, attrs_b):
    """
    Returns (score or None, reasons, cautions).
    A sub-check only counts when BOTH reports mention that kind of detail.
    Model numbers count only when they match (numbers like "2 cards" are too noisy to penalise).
    """
    parts, reasons, cautions = [], [], []

    colours_a, colours_b = attrs_a["colours"], attrs_b["colours"]
    if colours_a and colours_b:
        common = colours_a & colours_b
        parts.append(jaccard(colours_a, colours_b))
        if common:
            reasons.append("Both mention the colour " + ", ".join(sorted(common)))
        else:
            cautions.append(f"Different colours mentioned ({', '.join(sorted(colours_a))} vs {', '.join(sorted(colours_b))})")

    brands_a, brands_b = attrs_a["brands"], attrs_b["brands"]
    if brands_a and brands_b:
        common = brands_a & brands_b
        parts.append(1.0 if common else 0.0)
        if common:
            reasons.append("Both mention the brand " + ", ".join(sorted(common)).title())
        else:
            cautions.append(f"Different brands mentioned ({', '.join(sorted(brands_a))} vs {', '.join(sorted(brands_b))})")

    common_numbers = attrs_a["numbers"] & attrs_b["numbers"]
    if common_numbers:
        parts.append(1.0)
        reasons.append("Both mention " + ", ".join(sorted(common_numbers)) + " (a model or identifying number)")

    if not parts:
        return None, reasons, cautions
    return sum(parts) / len(parts), reasons, cautions


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------
def combined_text(item):
    return f"{item.item_name or ''} {item.description or ''}"


def compare_text(item_a, item_b, idf=None):
    """
    Compare two items (any objects with item_name, description, category).
    Returns {"score": 0-1, "parts": {...}, "reasons": [...], "cautions": [...]}.
    """
    reasons, cautions = [], []

    name_score = name_similarity(item_a.item_name, item_b.item_name)
    description_score, keywords = description_similarity(combined_text(item_a), combined_text(item_b), idf)
    category_score = category_similarity(item_a.category, item_b.category)
    attribute_score, attr_reasons, attr_cautions = attribute_similarity(
        extract_attributes(combined_text(item_a)), extract_attributes(combined_text(item_b)))

    parts = {"name": name_score, "description": description_score,
             "category": category_score, "attributes": attribute_score}

    available = {k: v for k, v in parts.items() if v is not None}
    total_weight = sum(PART_WEIGHTS[k] for k in available)
    score = sum(v * PART_WEIGHTS[k] for k, v in available.items()) / total_weight

    # Plain-language reasons
    if category_score == 1.0:
        reasons.append(f"Same category ({item_a.category})")
    elif category_score == 0.0:
        cautions.append(f"Different categories ({item_a.category} vs {item_b.category})")
    if name_score >= 0.55:
        reasons.append(f"Item names are similar (\u201c{item_a.item_name}\u201d and \u201c{item_b.item_name}\u201d)")
    if keywords and description_score >= 0.25:
        reasons.append("Descriptions share keywords: " + ", ".join(keywords[:5]))
    reasons.extend(attr_reasons)
    cautions.extend(attr_cautions)

    return {"score": max(0.0, min(1.0, score)), "parts": parts, "reasons": reasons, "cautions": cautions}