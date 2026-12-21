"""
modules/match_engine.py - Combines text, image, location and date into one score.

    final score = weighted average of the signals that could be calculated

Weights come from config.MATCH_WEIGHTS (text 45%, image 25%, location 20%,
date 10%). A signal that cannot be calculated (for example no photos on one
side) is left out and the remaining weights are scaled up so they add up to
100% again. Nothing is ever filled in with a made-up value.

Labels:
    90-100%  Very High Match      75-89%  High Match
    50-74%   Possible Match       below 50%  Low Match

Two safety limits stop context from creating a match on its own:
  * TEXT GATE   - place and date can support a match but cannot create one. If
                  the text score is below 30%, the final score is limited to the
                  text score + 20 points.
  * DATE LIMIT  - an item cannot be found before it was lost. If the found date
                  is more than one day before the lost date, the final score is
                  limited to 45% (Low Match).

A high score only means "worth checking". It never proves that an item belongs
to someone.
"""

import config
from modules import image_matching, location_matching, text_matching


TEXT_GATE = 0.30             # below this text score, place and date cannot rescue the match
TEXT_GATE_BONUS = 0.20
IMPOSSIBLE_DATE_CAP = 0.45

# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------
def percent(score):
    return int(round(max(0.0, min(1.0, score)) * 100))


def confidence_label(percent_value):
    if percent_value >= 90:
        return "Very High Match"
    if percent_value >= 75:
        return "High Match"
    if percent_value >= 50:
        return "Possible Match"
    return "Low Match"


# ---------------------------------------------------------------------------
# Date compatibility
# ---------------------------------------------------------------------------
def compare_dates(lost_item, found_item):
    """
    Score how compatible the dates are. The found date should be on or after
    the lost date. Returns {"score": 0-1 or None, "reasons": [...], "cautions": [...]}.
    Dates are never proof of a match, so this signal has the smallest weight.
    """
    lost_date, found_date = lost_item.item_date, found_item.item_date
    if lost_date is None or found_date is None:
        return {"score": None, "reasons": [], "cautions": []}

    days = (found_date - lost_date).days
    full, zero = config.DATE_FULL_SCORE_DAYS, config.DATE_ZERO_SCORE_DAYS

    if days < -1:
        return {"score": 0.0, "impossible": True, "reasons": [],
                "cautions": [f"Found {abs(days)} days before it was reported lost, so it is unlikely to be the same item"]}
    if days < 0:
        return {"score": 0.9, "reasons": [], "cautions": []}      # one day of tolerance
    if days <= full:
        text = "Found on the same day it was lost" if days == 0 else \
            f"Found {days} day{'s' if days != 1 else ''} after it was lost"
        return {"score": 1.0, "reasons": [text], "cautions": []}
    if days >= zero:
        return {"score": 0.0, "reasons": [],
                "cautions": [f"Found {days} days after it was lost"]}
    score = 1.0 - (days - full) / (zero - full)
    result = {"score": score, "reasons": [], "cautions": []}
    (result["reasons"] if score >= 0.5 else result["cautions"]).append(f"Found {days} days after it was lost")
    return result


# ---------------------------------------------------------------------------
# Combining the signals
# ---------------------------------------------------------------------------
def combine_scores(signals, weights):
    """
    signals: {"text": 0.8, "image": None, ...}. None means "not available".
    Returns (final_score, used_weights) where used_weights add up to 1.0.
    """
    available = {k: v for k, v in signals.items() if v is not None and weights.get(k, 0) > 0}
    total = sum(weights[k] for k in available)
    if not available or total <= 0:
        return 0.0, {}
    used = {k: weights[k] / total for k in available}
    final = sum(signals[k] * used[k] for k in available)
    return max(0.0, min(1.0, final)), used


def compare_items(lost_item, found_item, idf=None):
    """Compare one lost report with one found report."""
    text = text_matching.compare_text(lost_item, found_item, idf)
    location = location_matching.compare_locations(lost_item, found_item)
    date = compare_dates(lost_item, found_item)
    image = image_matching.compare_images(getattr(lost_item, "image_path", None),
                                          getattr(found_item, "image_path", None))

    signals = {
        "text": text["score"],
        "image": image["score"] if image else None,
        "location": location["score"],
        "date": date["score"],
    }
    final, used_weights = combine_scores(signals, config.MATCH_WEIGHTS)

    reasons = list(text["reasons"]) + location["reasons"] + date["reasons"]
    cautions = list(text["cautions"]) + location["cautions"] + date["cautions"]

    # Safety limits (see the top of this file)
    if text["score"] < TEXT_GATE and final > text["score"] + TEXT_GATE_BONUS:
        final = text["score"] + TEXT_GATE_BONUS
        cautions.append("The descriptions look different, so place and date alone cannot make this a strong match")
    if date.get("impossible") and final > IMPOSSIBLE_DATE_CAP:
        final = IMPOSSIBLE_DATE_CAP
    if image is None:
        notes = ["Photos were not compared because one or both reports have no readable photo"]
    elif image["score"] >= 0.5:
        reasons.append("Photos have similar colours and layout (basic comparison)")
        notes = []
    elif image["score"] < 0.2:
        cautions.append("Photos look quite different (basic comparison)")
        notes = []
    else:
        notes = []

    pct = percent(final)
    return {
        "final_score": final,
        "percent": pct,
        "label": confidence_label(pct),
        "signals": signals,
        "used_weights": used_weights,
        "location_method": location["method"],
        "reasons": reasons,
        "cautions": cautions,
        "notes": notes,
    }


def find_matches(source_item, candidates, source_is_lost):
    """
    Compare one item with many candidates of the opposite type and return the
    results sorted from the highest to the lowest score. Each result is the
    dict from compare_items() plus "item" (the candidate).
    """
    candidates = [c for c in candidates if c.item_id != source_item.item_id]
    if not candidates:
        return []

    # Word importance (IDF) is learned from all texts being compared
    idf = text_matching.build_idf(
        [text_matching.combined_text(source_item)] + [text_matching.combined_text(c) for c in candidates]
    )

    results = []
    for candidate in candidates:
        lost, found = (source_item, candidate) if source_is_lost else (candidate, source_item)
        result = compare_items(lost, found, idf)
        result["item"] = candidate
        results.append(result)

    results.sort(key=lambda r: (r["final_score"], r["item"].item_id), reverse=True)
    return results