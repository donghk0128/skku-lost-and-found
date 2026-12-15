"""Shared, cached access to the curated campus location directory."""

from functools import lru_cache

from app.ai.knowledge.location_retriever import CampusLocation, load_locations


@lru_cache(maxsize=1)
def campus_locations() -> tuple[CampusLocation, ...]:
    return load_locations()


@lru_cache(maxsize=1)
def known_location_ids() -> frozenset[str]:
    return frozenset(
        location.location_id
        for location in campus_locations()
        if location.location_id is not None
    )


def is_known_location_id(location_id: str) -> bool:
    return location_id in known_location_ids()


def location_display_text(location_id: str | None, detail: str | None, locale: str = "ko") -> str | None:
    if location_id is None:
        return detail
    location = next(
        (item for item in campus_locations() if item.location_id == location_id),
        None,
    )
    if location is None:
        return detail
    name = location.display_name(locale)
    if detail is None or not detail.strip():
        return name
    if detail.strip().casefold() in {
        candidate.casefold() for candidate in location.search_names(locale)
    }:
        return name
    return f"{name} {detail.strip()}"
