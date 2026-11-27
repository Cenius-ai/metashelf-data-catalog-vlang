"""The one shared ordering rule for the catalog and the leaderboard.

Popular: query_count DESC, created_at DESC, id DESC
Recent:  created_at DESC, id DESC

The ordering is expressed once, inside the single static statement in
``app/repository/datasets.py`` (:data:`LIST_SQL`) as

    CASE WHEN ? = 'popular' THEN query_count END DESC, created_at DESC, id DESC

so /catalog?sort=popular, /catalog?sort=recent and /leaderboard all read the
same deterministic rule and can never disagree about two datasets' relative
order. This module owns the accepted sort keys and their normalisation.
"""

from __future__ import annotations

SORT_POPULAR = "popular"
SORT_RECENT = "recent"
SORT_OPTIONS = (SORT_POPULAR, SORT_RECENT)


def normalise_sort(value: str | None) -> str:
    """An unknown ?sort= value falls back to Popular instead of erroring."""
    candidate = (value or "").strip().lower()
    return candidate if candidate in SORT_OPTIONS else SORT_POPULAR
