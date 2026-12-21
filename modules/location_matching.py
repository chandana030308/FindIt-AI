"""
modules/location_matching.py - Compares where two items were reported.

Two methods, used in this order:

  1. DISTANCE  - only when BOTH reports have latitude and longitude saved.
                 Haversine formula (pure Python). Within 0.2 km scores 1.0, then
                 the score falls in a straight line to 0 at
                 config.MAX_MATCH_DISTANCE_KM.
  2. NAME      - otherwise the place NAMES are compared (for example "Library"
                 and "Central Library"). No distance is ever guessed or
                 invented from a name.

compare_locations() always says which method was used, so the page can describe
the result honestly.
"""

import math

import config
from modules.text_matching import containment, jaccard, tokenize

EARTH_RADIUS_KM = 6371.0088
FULL_SCORE_KM = 0.2


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two coordinates in kilometres."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _has_coordinates(item):
    lat, lon = getattr(item, "latitude", None), getattr(item, "longitude", None)
    return lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180


def name_similarity(name_a, name_b):
    """Compare two place names by their words."""
    tokens_a, tokens_b = set(tokenize(name_a)), set(tokenize(name_b))
    if not tokens_a or not tokens_b:
        return 0.0
    if tokens_a == tokens_b:
        return 1.0
    if tokens_a <= tokens_b or tokens_b <= tokens_a:
        return 0.8                       # e.g. "Library" inside "Central Library"
    return min(0.7, max(jaccard(tokens_a, tokens_b), 0.5 * containment(tokens_a, tokens_b)))


def compare_locations(item_a, item_b):
    """
    Returns {"score": 0-1, "method": "distance" or "name", "distance_km": float or None,
             "reasons": [...], "cautions": [...]}.
    """
    name_a, name_b = item_a.location_name, item_b.location_name

    if _has_coordinates(item_a) and _has_coordinates(item_b):
        km = haversine_km(item_a.latitude, item_a.longitude, item_b.latitude, item_b.longitude)
        if km <= FULL_SCORE_KM:
            score = 1.0
        else:
            score = max(0.0, 1.0 - (km - FULL_SCORE_KM) / (config.MAX_MATCH_DISTANCE_KM - FULL_SCORE_KM))
        result = {"score": score, "method": "distance", "distance_km": km, "reasons": [], "cautions": []}
        if score >= 0.5:
            result["reasons"].append(f"Reported about {km:.1f} km apart")
        else:
            result["cautions"].append(f"Reported about {km:.1f} km apart")
        return result

    score = name_similarity(name_a, name_b)
    result = {"score": score, "method": "name", "distance_km": None, "reasons": [], "cautions": []}
    if score >= 0.8:
        result["reasons"].append(f"Similar place names (\u201c{name_a}\u201d and \u201c{name_b}\u201d)")
    elif score > 0:
        result["reasons"].append(f"Place names partly overlap (\u201c{name_a}\u201d and \u201c{name_b}\u201d)")
    else:
        result["cautions"].append(f"Different place names (\u201c{name_a}\u201d and \u201c{name_b}\u201d)")
    return result