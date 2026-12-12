from app.ai.knowledge.location_retriever import find_locations
from app.ai.location_options import build_location_options, build_normalized_locations


def test_ai_location_keeps_directory_id_and_relative_detail_separate():
    matches = find_locations("디도 4층 소파 옆")

    assert [(option.id, option.name) for option in build_location_options(matches, "ko")] == [
        ("nsc_samsung_library", "삼성학술정보관")
    ]
    assert [location.model_dump() for location in build_normalized_locations(
        matches, ["디도 4층 소파 옆"], ["디도 4층 소파 옆"]
    )] == [
        {"location_id": "nsc_samsung_library", "location_text": "4층 소파 옆"}
    ]


def test_ai_location_uses_retrieved_floor_when_model_omits_details():
    matches = find_locations("디도 4층")

    assert [location.model_dump() for location in build_normalized_locations(matches, [])] == [
        {"location_id": "nsc_samsung_library", "location_text": "4층"}
    ]
