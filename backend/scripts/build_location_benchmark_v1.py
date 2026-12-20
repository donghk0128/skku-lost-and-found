"""Build or verify the frozen, synthetic 80-pair location benchmark.

Run from backend: python -m scripts.build_location_benchmark_v1 --write
Subsequent runs without --write check that committed fixtures match this source.
"""

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "evaluation"
KST = timezone(timedelta(hours=9))

# Four variants per item family put visually similar but distinct objects in
# the same candidate pool. Each pair describes one fictional physical object.
FAMILIES = {
    "ELECTRONICS": [
        ("무선 이어폰", [
            ("검은 케이스에 초록 스티커가 붙어 있어요", "검정 충전 케이스에 녹색 스티커가 있습니다"),
            ("흰 케이스에 파란 고리를 달았어요", "하얀 이어폰 케이스에 푸른색 고리가 달려 있습니다"),
            ("회색 케이스 모서리가 깨져 있어요", "회색 충전함 한쪽 귀퉁이가 깨져 있습니다"),
            ("분홍 케이스에 별 모양 장식이 있어요", "핑크 케이스에 작은 별 장식이 붙었습니다"),
        ]),
        ("휴대폰", [
            ("검은 범퍼 케이스와 금색 카드 한 장이 있어요", "검정 테두리 케이스 뒤에 노란 카드가 꽂혀 있습니다"),
            ("투명 케이스에 붉은 꽃 스티커가 있어요", "맑은 케이스 뒷면에 빨간 꽃무늬가 있습니다"),
            ("남색 케이스 오른쪽이 갈라졌어요", "짙은 파란 보호 케이스 측면에 금이 가 있습니다"),
            ("은색 본체에 보라색 스트랩을 달았어요", "실버 휴대전화에 자주색 손목 줄이 있습니다"),
        ]),
        ("보조배터리", [
            ("흰색 본체에 검은 테이프가 둘러져 있어요", "하얀 배터리 몸통을 검정 절연테이프로 감았습니다"),
            ("검은색에 빨간 충전선이 붙어 있어요", "어두운 배터리에 붉은 케이블이 연결돼 있습니다"),
            ("파란 본체에 숫자 7 스티커가 있어요", "푸른 배터리 뒷면에 7 표시가 붙었습니다"),
            ("회색 본체 모서리에 작은 흠집이 있어요", "잿빛 배터리 귀퉁이가 살짝 찍혀 있습니다"),
        ]),
        ("노트북 충전기", [
            ("검은 어댑터 선에 노란 테이프를 붙였어요", "검정 충전기 케이블에 노랑 표시 테이프가 있습니다"),
            ("흰 어댑터에 파란 이름표가 달려 있어요", "하얀 전원 장치에 푸른 태그가 붙었습니다"),
            ("회색 충전기 플러그가 조금 휘었어요", "회색 전원 플러그 끝이 살짝 휘어 있습니다"),
            ("검은 충전선에 빨간 고무줄을 묶었어요", "어두운 케이블을 붉은 고무줄로 감아 두었습니다"),
        ]),
        ("USB 메모리", [
            ("은색 몸체에 파란 뚜껑이 있어요", "실버 저장 장치에 푸른색 캡이 끼워져 있습니다"),
            ("검정 USB에 흰 글씨로 이름을 적었어요", "검은 메모리 겉면에 하얀 글자가 있습니다"),
            ("노란 작은 USB에 열쇠고리가 달려 있어요", "황색 메모리에 금속 고리가 달려 있습니다"),
            ("빨간 USB 뚜껑이 조금 깨졌어요", "붉은 저장 장치 캡 끝이 부서져 있습니다"),
        ]),
    ],
    "WALLET": [
        ("카드지갑", [
            ("남색 가죽에 흰 박음질이 있어요", "짙은 파란 지갑 가장자리에 흰 실이 보입니다"),
            ("검은 가죽에 빨간 실밥이 있어요", "검정 카드 케이스 가장자리에 붉은 바느질이 있습니다"),
            ("갈색 지갑에 학생증이 들어 있어요", "밤색 카드지갑 안에 학생증 한 장이 있습니다"),
            ("초록 지갑에 교통카드 두 장이 있어요", "녹색 케이스에 교통카드가 두 개 있습니다"),
        ]),
        ("반지갑", [
            ("검은 가죽 안쪽에 은색 이니셜이 있어요", "검정 지갑 안에 은빛 영문자가 찍혀 있습니다"),
            ("갈색 가죽 모서리가 닳아 있어요", "밤색 지갑 귀퉁이가 오래 써서 헤졌습니다"),
            ("남색 지갑에 노란 영수증이 있어요", "짙은 파랑 지갑 속에 노란 종이 영수증이 있습니다"),
            ("회색 지갑 안에 사진 한 장이 있어요", "잿빛 지갑 안쪽에 작은 사진이 들어 있습니다"),
        ]),
        ("동전지갑", [
            ("빨간 지퍼에 방울이 달려 있어요", "붉은 지퍼 손잡이에 작은 금속 방울이 있습니다"),
            ("노란 파우치에 나무 구슬이 있어요", "황색 동전 주머니에 목재 구슬 장식이 달렸습니다"),
            ("검은 동전지갑에 흰 줄무늬가 있어요", "검정 동전 케이스에 하얀 선이 그어져 있습니다"),
            ("파란 파우치 안에 동전 몇 개가 있어요", "푸른 동전 주머니에 잔돈이 들어 있습니다"),
        ]),
        ("학생증 케이스", [
            ("투명 케이스에 파란 목걸이 줄이 있어요", "맑은 카드집에 푸른색 끈이 연결돼 있습니다"),
            ("검은 카드집에 빨간 고리가 있어요", "어두운 학생증 홀더에 붉은 링이 달려 있습니다"),
            ("흰 케이스에 별 스티커가 있어요", "하얀 카드 홀더에 작은 별 모양이 붙었습니다"),
            ("남색 줄에 노란 집게가 달려 있어요", "짙은 파란 목줄 끝에 노랑 클립이 있습니다"),
        ]),
        ("여권지갑", [
            ("갈색 커버에 은색 단추가 있어요", "밤색 여권 커버에 은빛 똑딱이가 달렸습니다"),
            ("검은 커버 안에 항공권 종이가 있어요", "검정 여권집 속에 비행기 표가 있습니다"),
            ("초록 커버에 흰 글씨가 적혀 있어요", "녹색 여권 케이스 표면에 하얀 문자가 있습니다"),
            ("파란 커버 모서리에 금색 장식이 있어요", "푸른 여권집 귀퉁이에 금빛 장식이 있습니다"),
        ]),
    ],
    "KEY": [
        ("열쇠 꾸러미", [
            ("은색 열쇠 세 개에 빨간 고리가 있어요", "쇠 열쇠 세 개가 붉은 링에 묶여 있습니다"),
            ("작은 열쇠 두 개에 파란 끈이 있어요", "열쇠 두 개와 푸른색 줄이 같이 있습니다"),
            ("긴 열쇠 하나에 검은 고무가 있어요", "길쭉한 쇠 열쇠 손잡이를 검정 고무로 감았습니다"),
            ("열쇠 네 개에 노란 이름표가 있어요", "쇠 열쇠 네 개와 황색 태그가 함께 있습니다"),
        ]),
        ("사물함 열쇠", [
            ("작은 열쇠에 17번 종이표가 있어요", "사물함 키에 숫자 17 표시가 붙었습니다"),
            ("은색 열쇠에 42번 스티커가 있어요", "쇠 키 손잡이에 42라고 적혀 있습니다"),
            ("검은 손잡이에 흰 번호표가 있어요", "어두운 키 머리에 하얀 번호 태그가 있습니다"),
            ("빨간 플라스틱 손잡이에 끈이 있어요", "붉은 손잡이 키에 짧은 줄이 달렸습니다"),
        ]),
        ("자전거 열쇠", [
            ("작은 검정 키에 초록 고리가 있어요", "검은 자전거 키에 녹색 링이 있습니다"),
            ("은색 키에 파란 플라스틱 머리가 있어요", "쇠 열쇠 손잡이가 푸른 플라스틱입니다"),
            ("노란 고리에 짧은 열쇠 두 개가 있어요", "황색 링에 작은 키 둘이 묶여 있습니다"),
            ("빨간 끈에 자물쇠 키가 있어요", "붉은 줄에 잠금장치 열쇠가 달렸습니다"),
        ]),
        ("자동차 스마트키", [
            ("검은 리모컨에 은색 고리가 있어요", "어두운 차량 키에 은빛 링이 달렸습니다"),
            ("흰 키 케이스에 파란 줄이 있어요", "하얀 스마트키 커버에 푸른 끈이 있습니다"),
            ("회색 키 버튼 하나가 닳았어요", "잿빛 차량 키의 단추 한 개가 지워졌습니다"),
            ("검은 키에 빨간 가죽 장식이 있어요", "검정 리모컨 키에 붉은 가죽 태그가 있습니다"),
        ]),
        ("키링", [
            ("곰 모양 고리에 작은 열쇠가 있어요", "곰 인형 장식에 쇠 열쇠 하나가 달렸습니다"),
            ("별 모양 고리에 파란 끈이 있어요", "별 장식 키링에 푸른 줄이 연결돼 있습니다"),
            ("노란 캐릭터 고리에 은색 열쇠가 있어요", "황색 인형 장식과 쇠 키가 함께 있습니다"),
            ("나무 조각 고리에 빨간 줄이 있어요", "목재 열쇠고리에 붉은 끈이 묶였습니다"),
        ]),
    ],
    "OTHER": [
        ("접이식 우산", [
            ("검은 우산 손잡이에 흰 끈이 있어요", "어두운 접이식 우산에 하얀 손목 줄이 있습니다"),
            ("파란 우산 끝에 빨간 표식이 있어요", "푸른 양산 끝에 붉은 표시가 붙었습니다"),
            ("남색 우산 손잡이가 나무예요", "짙은 파랑 접이식 우산에 목재 손잡이가 있습니다"),
            ("노란 우산 천에 작은 구멍이 있어요", "황색 접이식 우산 원단에 작은 구멍이 보입니다"),
        ]),
        ("텀블러", [
            ("흰 보온병에 검은 뚜껑이 있어요", "하얀 텀블러 위에 어두운 뚜껑이 있습니다"),
            ("초록 물병에 별 스티커가 있어요", "녹색 텀블러에 작은 별 그림이 붙었습니다"),
            ("은색 컵에 파란 손잡이가 있어요", "실버 텀블러 옆에 푸른 손잡이가 달렸습니다"),
            ("검은 물병 바닥에 이름표가 있어요", "어두운 텀블러 아래에 이름 스티커가 있습니다"),
        ]),
        ("머플러", [
            ("회색 목도리에 파란 줄무늬가 있어요", "잿빛 스카프에 푸른 선이 들어갔습니다"),
            ("붉은 목도리 끝에 흰 술이 있어요", "빨간 머플러 끝에 하얀 실 장식이 있습니다"),
            ("검은 목도리에 작은 꽃 자수가 있어요", "어두운 머플러에 꽃무늬 실밥이 있습니다"),
            ("갈색 목도리 안쪽에 이름표가 있어요", "밤색 스카프 안에 작은 이름 라벨이 있습니다"),
        ]),
        ("안경집", [
            ("검은 딱딱한 케이스에 금색 글씨가 있어요", "검정 하드 케이스 위에 금빛 문자가 보입니다"),
            ("파란 천 케이스에 흰 단추가 있어요", "푸른 안경 주머니에 하얀 똑딱이가 있습니다"),
            ("갈색 안경집 지퍼가 조금 고장 났어요", "밤색 케이스의 지퍼가 한쪽에서 걸립니다"),
            ("회색 케이스 안에 닦는 천이 있어요", "잿빛 안경집 속에 렌즈 천이 들어 있습니다"),
        ]),
        ("에코백", [
            ("베이지 가방에 검은 고양이 그림이 있어요", "연한 천 가방에 검정 고양이가 그려져 있습니다"),
            ("흰 가방 손잡이에 빨간 리본이 있어요", "하얀 에코백 손잡이에 붉은 줄이 묶였습니다"),
            ("남색 가방에 노란 글자가 적혀 있어요", "짙은 파랑 천 가방에 황색 문자가 있습니다"),
            ("검은 가방 안주머니가 찢어졌어요", "어두운 에코백 내부 작은 주머니가 찢어졌습니다"),
        ]),
    ],
}

PLACES = [
    ("hssc_central_library", "중앙학술정보관", (37.5880, 126.9930)),
    ("hssc_student_center", "인사캠 학생회관", (37.5886, 126.9925)),
    ("hssc_business_school", "경영관", (37.5890, 126.9934)),
    ("hssc_law_school", "법학관", (37.5893, 126.9928)),
    ("nsc_samsung_library", "삼성학술정보관", (37.2939, 126.9751)),
    ("nsc_student_center", "자과캠 학생회관", (37.2934, 126.9745)),
    ("nsc_engineering_building_1", "제1공학관", (37.2943, 126.9765)),
    ("nsc_engineering_building_2", "제2공학관", (37.2948, 126.9760)),
]

SCENARIOS = (
    "id_only", "floor", "room", "same_id_pins", "near_other_id",
    "multiple_places", "legacy", "one_legacy", "found_before_loss", "same_id_far_pin",
)


def location(place: tuple, detail: str | None = None, pin: tuple | None = None, legacy: bool = False) -> dict:
    result = {"location_id": None if legacy else place[0], "location_text": detail}
    if legacy:
        result["location_text"] = f"{place[1]} {detail or ''}".strip()
    result["latitude"], result["longitude"] = pin if pin else (None, None)
    return result


def build_pair(index: int, category: str, name: str, lost_feature: str, found_feature: str) -> dict:
    place = PLACES[(index * 3) % len(PLACES)]
    nearby = PLACES[((index * 3) // 4 * 4 + ((index * 3 + 1) % 4)) % len(PLACES)]
    scenario = SCENARIOS[index % len(SCENARIOS)]
    pin = place[2]
    little_offset = (pin[0] + 0.00008, pin[1] + 0.00006)
    lost_locations = [location(place)]
    found_locations = [location(place)]
    if scenario == "floor":
        lost_locations = [location(place, "3층 소파")]
        found_locations = [location(place, "3 층 라운지")]
    elif scenario == "room":
        lost_locations = [location(place, "301호 강의실")]
        found_locations = [location(place, "301호 앞")]
    elif scenario == "same_id_pins":
        lost_locations = [location(place, pin=pin)]
        found_locations = [location(place, pin=little_offset)]
    elif scenario == "near_other_id":
        lost_locations = [location(place, pin=pin)]
        found_locations = [location(nearby, pin=little_offset)]
    elif scenario == "multiple_places":
        lost_locations = [location(nearby, "입구"), location(place, "2층 의자")]
        found_locations = [location(place, "2층 의자")]
    elif scenario == "legacy":
        lost_locations = [location(place, "로비", legacy=True)]
        found_locations = [location(place, "로비", legacy=True)]
    elif scenario == "one_legacy":
        lost_locations = [location(place, pin=pin)]
        found_locations = [location(place, "정문", pin=little_offset, legacy=True)]
    elif scenario == "found_before_loss":
        lost_locations = [location(place, "1층")]
        found_locations = [location(place, "1층")]
    elif scenario == "same_id_far_pin":
        lost_locations = [location(place, pin=pin)]
        found_locations = [location(place, pin=(pin[0] + 0.002, pin[1] + 0.002))]

    day = 1 + index // 16
    hour = 9 + index % 8
    lost_start = datetime(2026, 11, day, hour, tzinfo=KST)
    found_start = lost_start + (timedelta(hours=-2) if scenario == "found_before_loss" else timedelta(minutes=35))
    local_index = index % 20
    extra_dev = 3 if category in {"ELECTRONICS", "KEY"} else 2
    # Each category contributes one example of every scenario to dev, with
    # rotating extras; holdout retains every scenario and all four categories.
    split = "dev" if (
        local_index < 10 or (local_index % 10 - 3 * (index // 20)) % 10 < extra_dev
    ) else "holdout"
    code = f"{category[0]}{index:02d}"
    return {
        "code": code, "split": split, "category_code": category, "scenario": scenario,
        "lost": {
            "title": [f"{name}을 잃어버렸어요", f"{name} 찾습니다", f"혹시 {name} 보신 분", f"{name} 분실했습니다"][index % 4],
            "description": lost_feature,
            "locations": lost_locations,
            "event_start_at": lost_start.isoformat(),
            "event_end_at": (lost_start + timedelta(hours=1)).isoformat(),
        },
        "found": {
            "title": [f"{name} 주웠습니다", f"{name} 보관 중입니다", f"습득한 {name} 주인 찾아요", f"{name}을 발견했어요"][index % 4],
            "description": found_feature,
            "locations": found_locations,
            "event_start_at": found_start.isoformat(),
            "event_end_at": (found_start + timedelta(minutes=30)).isoformat(),
        },
    }


def build() -> dict[str, dict]:
    pairs = []
    for category, families in FAMILIES.items():
        for name, variants in families:
            for lost_feature, found_feature in variants:
                pairs.append(build_pair(len(pairs), category, name, lost_feature, found_feature))
    return {
        split: {
            "name": f"campus-location-v7-{split}-v1",
            "note": "Fictional posts and controlled test pins. Same-code LOST/FOUND is one item; other codes are nonmatches.",
            "pairs": [{key: value for key, value in pair.items() if key != "split"} for pair in pairs if pair["split"] == split],
        }
        for split in ("dev", "holdout")
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    directory = json.loads((ROOT.parent / "app/ai/knowledge/campus_locations.json").read_text(encoding="utf-8"))
    known_ids = {entry["id"] for entry in directory["locations"]}
    if any(place[0] not in known_ids for place in PLACES):
        raise SystemExit("Benchmark uses an unknown campus location ID")
    datasets = build()
    for split, data in datasets.items():
        path = ROOT / f"benchmark_location_v7_{split}_v1.json"
        content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if args.write:
            if path.exists() and path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Refusing to overwrite frozen fixture; create v2: {path}")
            if not path.exists():
                path.write_text(content, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != content:
            raise SystemExit(f"Frozen fixture differs: {path}")
        print(f"{split}: {len(data['pairs'])} pairs -> {path}")


if __name__ == "__main__":
    main()
