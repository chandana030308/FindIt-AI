"""
models/ai_models.py - Reusable, safe helpers around FindIt AI's matching modules.

The real algorithms already exist in modules/ and are NOT copied here:

    modules/text_matching.py      TF-IDF cosine + keyword overlap + attributes
    modules/image_matching.py     colour histogram + difference hash (basic)
    modules/location_matching.py  Haversine distance, or place-name comparison
    modules/match_engine.py       weighted combination with safety limits

This file adds what a page or the matching engine needs around them:

  * input checks      invalid or incomplete items never crash the page
  * score handling    every score is a float from 0.0 to 1.0, or None if it
                      could not be calculated (None is never turned into a
                      made-up number)
  * simple functions  text_similarity(), image_similarity(),
                      location_similarity(), compare_pair(), rank_matches()
  * save_match()      stores a result in the existing `matches` table

Nothing here is random. Every score comes from the functions in modules/.
"""

import math
from datetime import date
from types import SimpleNamespace

import config
from modules import image_matching, location_matching, match_engine, text_matching

# match_engine.compare_dates() reads these two settings from config.py. If they
# are missing there, these in-memory defaults are used (config.py is not edited).
DEFAULT_MATCH_SETTINGS = {
    "DATE_FULL_SCORE_DAYS": 3,     # found within 3 days of being lost = full date score
    "DATE_ZERO_SCORE_DAYS": 30,    # found 30 or more days later = date score 0
}


def ensure_match_settings():
    """Make sure the settings that match_engine needs exist. Safe to call often."""
    for name, default in DEFAULT_MATCH_SETTINGS.items():
        if not hasattr(config, name):
            setattr(config, name, default)


# ---------------------------------------------------------------------------
# 1. Score helpers
# ---------------------------------------------------------------------------
def to_unit_score(value):
    """
    Convert any score-like value to a float from 0.0 to 1.0.
    Values from 1 to 100 are treated as percentages. Returns None for None,
    text that is not a number, NaN and infinity.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    if number > 1.0:
        number = number / 100.0
    return max(0.0, min(1.0, number))


def score_to_percent(score):
    """0.0-1.0 -> whole percent (0-100). None becomes 0."""
    unit = to_unit_score(score)
    return match_engine.percent(unit if unit is not None else 0.0)


def score_label(score):
    """'Very High Match', 'High Match', 'Possible Match' or 'Low Match'."""
    return match_engine.confidence_label(score_to_percent(score))


# ---------------------------------------------------------------------------
# 2. Item checks and simple item objects
# ---------------------------------------------------------------------------
def is_valid_item(item):
    """
    True if the object has everything the matching code needs: an id, a Lost or
    Found type, and a non-empty name, description, category and location.
    """
    if item is None:
        return False
    if getattr(item, "item_id", None) is None:
        return False
    if getattr(item, "report_type", None) not in config.REPORT_TYPES:
        return False
    for field in ("item_name", "description", "category", "location_name"):
        value = getattr(item, field, None)
        if not isinstance(value, str) or not value.strip():
            return False
    return True


def make_item(item_id, report_type, item_name, description, category="Others",
              location_name="", latitude=None, longitude=None, item_date=None,
              image_path=None, user_id=None):
    """
    Build a lightweight item (no database needed). Handy for tests and for
    comparing text that has not been saved yet.
    """
    return SimpleNamespace(
        item_id=item_id, user_id=user_id, report_type=report_type,
        item_name=item_name, description=description, category=category,
        location_name=location_name, latitude=latitude, longitude=longitude,
        item_date=item_date, image_path=image_path,
    )


def orient_pair(item_a, item_b):
    """Return (lost_item, found_item) in the right order, or None if the pair is not Lost + Found."""
    type_a, type_b = getattr(item_a, "report_type", None), getattr(item_b, "report_type", None)
    if type_a == "Lost" and type_b == "Found":
        return item_a, item_b
    if type_a == "Found" and type_b == "Lost":
        return item_b, item_a
    return None


# ---------------------------------------------------------------------------
# 3. One function per signal (each returns a dict, or None when not possible)
# ---------------------------------------------------------------------------
def text_similarity(item_a, item_b, idf=None):
    """
    Text similarity of two items (name, description, category, colours, brands).
    Returns {"score": 0-1, "reasons": [...], "cautions": [...]} or None.
    """
    if not (is_valid_item(item_a) and is_valid_item(item_b)):
        return None
    try:
        result = text_matching.compare_text(item_a, item_b, idf)
    except Exception:
        return None
    score = to_unit_score(result.get("score"))
    if score is None:
        return None
    return {"score": score, "reasons": result.get("reasons", []), "cautions": result.get("cautions", [])}


def text_similarity_from_strings(name_a, description_a, name_b, description_b,
                                 category_a="Others", category_b="Others"):
    """Compare two pieces of text directly, without saving anything. Returns a score 0-1 or None."""
    item_a = make_item(1, "Lost", name_a or "", description_a or "", category_a or "Others", "x")
    item_b = make_item(2, "Found", name_b or "", description_b or "", category_b or "Others", "x")
    result = text_similarity(item_a, item_b)
    return result["score"] if result else None


def image_similarity(path_a, path_b):
    """
    Basic photo similarity (colours + layout). Paths are relative to the project
    folder, as stored in the database. Returns {"score", "colour", "layout"} or
    None when a photo is missing or unreadable.
    """
    if not isinstance(path_a, str) or not isinstance(path_b, str):
        return None
    if not path_a.strip() or not path_b.strip():
        return None
    try:
        return image_matching.compare_images(path_a, path_b)
    except Exception:
        return None


def location_similarity(item_a, item_b):
    """
    Location similarity: distance if both items have coordinates, otherwise
    place names. Returns the result dict of modules/location_matching or None.
    """
    if item_a is None or item_b is None:
        return None
    if not (getattr(item_a, "location_name", None) and getattr(item_b, "location_name", None)):
        return None
    try:
        result = location_matching.compare_locations(item_a, item_b)
    except Exception:
        return None
    score = to_unit_score(result.get("score"))
    if score is None:
        return None
    result["score"] = score
    return result


# ---------------------------------------------------------------------------
# 4. Full comparison (uses match_engine, so text + image + location + date)
# ---------------------------------------------------------------------------
def compare_pair(item_a, item_b, idf=None):
    """
    Compare one Lost and one Found item (given in either order).

    Returns the dict from match_engine.compare_items() plus "lost_item_id" and
    "found_item_id", or None if the input is invalid or not a Lost + Found pair.
    """
    if not (is_valid_item(item_a) and is_valid_item(item_b)):
        return None
    pair = orient_pair(item_a, item_b)
    if pair is None or item_a.item_id == item_b.item_id:
        return None
    lost, found = pair

    ensure_match_settings()
    try:
        result = match_engine.compare_items(lost, found, idf)
    except Exception:
        return None
    result["lost_item_id"] = lost.item_id
    result["found_item_id"] = found.item_id
    return result


def rank_matches(source_item, candidates, min_score=None, limit=None):
    """
    Compare one item with many candidates of the opposite type.
    Returns results sorted from best to worst (each has an "item" key).

    min_score  keep only results at or above this score (0-1, default: config.MATCH_THRESHOLD)
    limit      keep at most this many results
    """
    if not is_valid_item(source_item):
        return []
    wanted_type = "Found" if source_item.report_type == "Lost" else "Lost"
    valid = [c for c in (candidates or [])
             if is_valid_item(c) and c.report_type == wanted_type]
    if not valid:
        return []

    ensure_match_settings()
    try:
        results = match_engine.find_matches(source_item, valid, source_is_lost=(source_item.report_type == "Lost"))
    except Exception:
        return []

    threshold = to_unit_score(min_score) if min_score is not None else getattr(config, "MATCH_THRESHOLD", 0.0)
    results = [r for r in results if r["final_score"] >= (threshold or 0.0)]
    return results[:limit] if limit else results


# ---------------------------------------------------------------------------
# 5. Saving a result in the existing `matches` table
# ---------------------------------------------------------------------------
def save_match(result):
    """
    Store one compare_pair() result in the `matches` table and return the match id.

    The matching engine's calculated final score is saved along with its
    component scores. A signal that was not available (for example no photos)
    is stored as 0.0 because the column cannot be empty.
    """
    import database

    if not result or "lost_item_id" not in result:
        raise ValueError("save_match needs a result returned by compare_pair().")

    signals = result.get("signals", {})
    match = database.create_match(
        result["lost_item_id"], result["found_item_id"],
        text_score=signals.get("text") or 0.0,
        image_score=signals.get("image") or 0.0,
        location_score=signals.get("location") or 0.0,
        final_score=result["final_score"],
    )
    return match.match_id


__all__ = [
    "ensure_match_settings", "to_unit_score", "score_to_percent", "score_label",
    "is_valid_item", "make_item", "orient_pair",
    "text_similarity", "text_similarity_from_strings", "image_similarity",
    "location_similarity", "compare_pair", "rank_matches", "save_match",
]


if __name__ == "__main__":
    # Self-test with made-up TEST ITEMS (nothing is saved to your database).
    lost = make_item(1, "Lost", "Black leather wallet",
                     "Black Fastrack leather wallet with two cards and a college ID",
                     "Accessories", "Central Library", item_date=date(2026, 3, 10))
    found = make_item(2, "Found", "Wallet",
                      "Found a black leather wallet near the library, Fastrack brand",
                      "Accessories", "Library", item_date=date(2026, 3, 11))
    other = make_item(3, "Found", "Blue umbrella",
                      "Large blue umbrella with a wooden handle",
                      "Others", "Bus Station", item_date=date(2026, 3, 12))

    print("Text only (wallet vs wallet):", score_to_percent(text_similarity(lost, found)["score"]), "%")
    print("Text only (wallet vs umbrella):", score_to_percent(text_similarity(lost, other)["score"]), "%")
    print("Invalid input handled:", text_similarity(None, found), image_similarity(None, "x.png"))

    for result in rank_matches(lost, [found, other], min_score=0):
        print(f'{result["item"].item_name}: {result["percent"]}% ({result["label"]})')