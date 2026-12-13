"""Build user-selectable locations from campus-directory matches."""

import re

from app.ai.knowledge.location_retriever import LocationMatch
from app.ai.schemas import Locale, LocationOption, NormalizedLocation


def build_location_options(
    matches: tuple[LocationMatch, ...], locale: Locale
) -> list[LocationOption]:
    names = [match.location.display_name(locale) for match in matches]
    duplicate_names = {name for name in names if names.count(name) > 1}
    campus_labels = (
        {"HSSC": "Humanities and Social Sciences Campus", "NSC": "Natural Sciences Campus"}
        if locale == "en"
        else {"HSSC": "인문사회과학캠퍼스", "NSC": "자연과학캠퍼스"}
    )
    return [
        LocationOption(
            id=match.location.location_id,
            campus=match.location.campus,
            name=match.location.display_name(locale),
            label=(
                f"{campus_labels[match.location.campus]} {match.location.display_name(locale)}"
                if match.location.display_name(locale) in duplicate_names
                and match.location.campus in campus_labels
                else match.location.display_name(locale)
            ),
        )
        for match in matches
        if match.location.location_id is not None
    ]


def build_normalized_locations(
    matches: tuple[LocationMatch, ...], details: list[str], phrases: list[str] | None = None
) -> list[NormalizedLocation]:
    """Pair directory IDs with details without folding canonical names into them."""

    phrases = phrases or []
    aligned_details = details if len(details) == len(matches) else []

    def relative_detail(index: int, match: LocationMatch) -> str | None:
        if len(phrases) == len(matches):
            detail = phrases[index]
        elif aligned_details:
            detail = aligned_details[index]
        elif len(matches) == 1 and details:
            detail = " ".join(details)
        else:
            return match.floor
        for name in sorted(match.location.search_names(match.locale), key=len, reverse=True):
            detail = re.sub(re.escape(name), "", detail, count=1, flags=re.IGNORECASE)
        return detail.strip(" \t,，·-/")[:255] or match.floor

    return [
        NormalizedLocation(
            location_id=match.location.location_id,
            location_text=relative_detail(index, match),
        )
        for index, match in enumerate(matches)
        if match.location.location_id is not None
    ]
