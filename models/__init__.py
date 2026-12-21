"""
models/__init__.py - Makes `models` a package and exposes its public names.

    from models import Item, User, Match          # existing database classes
    from models import compare_pair, rank_matches  # AI helpers

Import order is one-way, so there are no circular imports:

    config  <-  database  <-  models.database_models
    config  <-  modules   <-  models.ai_models

Neither database.py nor anything in modules/ imports from models/.
"""

from .database_models import (
    MATCHABLE_STATUSES,
    REPORT_FOUND,
    REPORT_LOST,
    Base,
    Item,
    Match,
    User,
    check_schema,
    get_found_items,
    get_lost_items,
    get_match_candidates,
    get_user_items,
    is_found,
    is_lost,
    item_to_dict,
    opposite_type,
)
from .ai_models import (
    compare_pair,
    ensure_match_settings,
    image_similarity,
    is_valid_item,
    location_similarity,
    make_item,
    orient_pair,
    rank_matches,
    save_match,
    score_label,
    score_to_percent,
    text_similarity,
    text_similarity_from_strings,
    to_unit_score,
)

__all__ = [
    # database models and helpers
    "Base", "Item", "Match", "User",
    "REPORT_LOST", "REPORT_FOUND", "MATCHABLE_STATUSES",
    "is_lost", "is_found", "opposite_type",
    "get_lost_items", "get_found_items", "get_user_items", "get_match_candidates",
    "item_to_dict", "check_schema",
    # AI helpers
    "ensure_match_settings", "to_unit_score", "score_to_percent", "score_label",
    "is_valid_item", "make_item", "orient_pair",
    "text_similarity", "text_similarity_from_strings", "image_similarity",
    "location_similarity", "compare_pair", "rank_matches", "save_match",
]