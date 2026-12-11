"""Read-only dashboard over validated BigQuery marts."""

import os
import re
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st
from google.cloud import bigquery


TEXT = {
    "en": {
        "title": "SKKU Finder Analytics", "synthetic": "Synthetic test data. These are not production results.",
        "production": "Production data · Korea time (Asia/Seoul) · recorded events may undercount actual activity if logging fails",
        "config_error": "Set GCP_PROJECT_ID and BIGQUERY_ANALYTICS_DATASET.",
        "status_error": "Could not read the pipeline status. Check the dataset and access permissions.",
        "no_run": "No run yet", "not_ready": "Validated analytics are unavailable. Current state: {state}",
        "ready": "Raw ingestion and dbt checks completed: {time}",
        "stale": "The last successful run was over 36 hours ago. Check the Airflow schedule and errors.",
        "mart_error": "Could not read the marts. Older results are not displayed.",
        "open_posts": "Open posts", "completed_posts": "Completed posts",
        "generated_runs": "Recommendation runs", "generated_items": "Generated candidates",
        "posts": "Post inventory", "posts_empty": "No posts have been loaded.",
        "posts_note": "Deleted posts are excluded from open and completed counts. AI-assisted posts count only non-deleted posts.",
        "generation": "Recommendation generation", "generation_empty": "No recommendation runs have been recorded.",
        "generation_note": "Generated runs and candidates are not actual impressions or clicks. A cached run ID may be reused.",
        "service": "Service activity", "service_empty": "No service events have been recorded.",
        "service_note": "Chat starts and reported returns are total counts; they are not attributed to recommendation clicks.",
        "recommendation": "Recommendation impressions and clicks",
        "recommendation_empty": "No impression or click events have been recorded. Generated runs are not counted as impressions.",
        "recommendation_note": "Clicks per impression = recorded candidate click events ÷ recorded candidate impression events. The rate is blank when impressions are zero.",
        "algorithm": "Results by algorithm version", "algorithm_empty": "No impression or click events are linked to an algorithm version.",
        "pairs": "Recommendation rank of confirmed return pairs",
        "pairs_empty": "No mutually confirmed return pairs are linked to recommendation runs.",
        "pairs_note": "Only recommendation runs linked to confirmed pairs are counted. Do not generalize this to all returns.",
        "health": "Data quality and freshness",
        "health_note": "Latest source time refers to the source data. The successful ingestion time is shown above. Empty tables have no latest source time.",
        "unshown": "Not shown",
    },
    "ko": {
        "title": "SKKU Finder 분석", "synthetic": "합성 검증 데이터입니다. 운영 성과가 아닙니다.",
        "production": "운영 데이터 기준 · 한국 시간(Asia/Seoul) · 이벤트 기록 실패 시 실제 행동보다 적을 수 있음",
        "config_error": "GCP_PROJECT_ID와 BIGQUERY_ANALYTICS_DATASET을 설정하세요.",
        "status_error": "분석 실행 상태를 읽지 못했습니다. 데이터 세트와 접근 권한을 확인하세요.",
        "no_run": "아직 실행 없음", "not_ready": "검증된 분석 결과가 준비되지 않았습니다. 현재 상태: {state}",
        "ready": "Raw 적재와 dbt 검사 완료: {time}",
        "stale": "마지막 성공 실행이 36시간을 넘었습니다. Airflow 예약 실행과 오류를 확인하세요.",
        "mart_error": "Mart 조회에 실패했습니다. 대시보드가 이전 결과를 보여주지 않습니다.",
        "open_posts": "진행 중 게시글", "completed_posts": "완료 게시글",
        "generated_runs": "추천 생성 기록", "generated_items": "생성된 추천 후보",
        "posts": "게시글 현황", "posts_empty": "적재된 게시글이 없습니다.",
        "posts_note": "삭제 표시된 게시글은 진행 중·완료 건수에서 제외합니다. AI 보조 작성은 삭제되지 않은 게시글만 셉니다.",
        "generation": "추천 생성 현황", "generation_empty": "저장된 추천 생성 기록이 없습니다.",
        "generation_note": "추천 생성 기록과 후보 수는 실제 화면 노출·클릭 횟수가 아닙니다. 캐시된 실행 ID는 다시 쓰일 수 있습니다.",
        "service": "서비스 이용", "service_empty": "수집된 서비스 이벤트가 없습니다.",
        "service_note": "채팅 시작·반환 완료는 전체 건수입니다. 추천 클릭의 결과로 연결된 건수는 아닙니다.",
        "recommendation": "추천 노출과 클릭",
        "recommendation_empty": "추천 노출·클릭 이벤트가 없습니다. 추천 실행 기록을 노출로 대신 세지 않습니다.",
        "recommendation_note": "클릭/노출 = 기록된 추천 클릭 이벤트 수 ÷ 기록된 후보 노출 이벤트 수. 노출 0이면 비율이 비어 있습니다.",
        "algorithm": "알고리즘 버전별 결과", "algorithm_empty": "버전에 연결된 추천 노출·클릭 이벤트가 없습니다.",
        "pairs": "확인된 반환 쌍의 추천 순위", "pairs_empty": "추천 실행과 연결되는 양측 확인 반환 쌍이 없습니다.",
        "pairs_note": "확인된 쌍이 연결된 추천 실행만 집계합니다. 전체 반환 성과로 일반화할 수 없습니다.",
        "health": "데이터 품질과 최신성",
        "health_note": "latest_source_at은 원본 데이터의 마지막 시각입니다. 적재 성공 시각은 위의 검사 완료 시각을 보세요. 빈 테이블의 최신 시각은 비어 있습니다.",
        "unshown": "미노출",
    },
}

COLUMNS = {
    "en": {
        "post_type": "Post type", "open_posts": "Open posts", "completed_posts": "Completed posts",
        "deleted_posts": "Deleted posts", "ai_assisted_posts": "AI-assisted posts", "raw_posts": "Raw posts",
        "algorithm_version": "Algorithm version", "generated_runs": "Recommendation runs",
        "generated_items": "Generated candidates", "avg_items_per_run": "Average candidates per run",
        "zero_item_runs": "Runs with no candidates", "activity_date": "Activity date",
        "screen_views": "Screen views", "post_views": "Post views", "posts_created": "Posts created",
        "searches": "Searches", "filters": "Filters", "chats_started": "Chats started",
        "returns_reported": "Returns reported", "pair_confirmations": "Pair confirmations",
        "active_users_with_events": "Active users with events", "event_date": "Event date",
        "impressions": "Impressions", "clicks": "Clicks", "click_per_impression": "Clicks per impression",
        "rank_label": "Matched rank", "recommendation_runs": "Recommendation runs",
        "confirmed_pairs": "Confirmed pairs", "table_name": "Raw table", "row_count": "Rows",
        "latest_source_at": "Latest source time",
    },
    "ko": {
        "post_type": "게시글 유형", "open_posts": "진행 중 게시글", "completed_posts": "완료 게시글",
        "deleted_posts": "삭제 게시글", "ai_assisted_posts": "AI 보조 작성", "raw_posts": "Raw 게시글",
        "algorithm_version": "알고리즘 버전", "generated_runs": "추천 생성 기록",
        "generated_items": "생성된 추천 후보", "avg_items_per_run": "실행당 평균 후보",
        "zero_item_runs": "후보 없는 실행", "activity_date": "이용 날짜",
        "screen_views": "화면 방문", "post_views": "게시글 조회", "posts_created": "게시글 작성",
        "searches": "검색", "filters": "필터", "chats_started": "채팅 시작",
        "returns_reported": "반환 완료 신고", "pair_confirmations": "반환 쌍 확인",
        "active_users_with_events": "이벤트 발생 사용자", "event_date": "이벤트 날짜",
        "impressions": "노출", "clicks": "클릭", "click_per_impression": "클릭/노출",
        "rank_label": "정답 순위", "recommendation_runs": "추천 실행",
        "confirmed_pairs": "확인된 반환 쌍", "table_name": "Raw 테이블", "row_count": "행 수",
        "latest_source_at": "원본 최신 시각",
    },
}

st.set_page_config(page_title="SKKU Finder Analytics", layout="wide")
language = st.selectbox("Language / 언어", ("English", "한국어"))
locale = "en" if language == "English" else "ko"


def tr(key: str, **values: object) -> str:
    return TEXT[locale][key].format(**values)


def show_table(frame: pd.DataFrame) -> None:
    shown = frame.copy()
    if "post_type" in shown:
        shown["post_type"] = shown["post_type"].replace(
            {"LOST": "Lost", "FOUND": "Found"} if locale == "en"
            else {"LOST": "분실", "FOUND": "습득"}
        )
    st.dataframe(shown.rename(columns=COLUMNS[locale]), hide_index=True)


st.title(tr("title"))

project = os.environ.get("GCP_PROJECT_ID", "")
dataset = os.environ.get("BIGQUERY_ANALYTICS_DATASET", "")
location = os.environ.get("BIGQUERY_LOCATION", "asia-northeast3")
if "_test_" in dataset:
    st.warning(tr("synthetic"))
else:
    st.caption(tr("production"))
if not re.fullmatch(r"[a-z][a-z0-9-]{4,61}[a-z0-9]", project) or not re.fullmatch(
    r"[A-Za-z_][A-Za-z0-9_]{0,1023}", dataset
):
    st.error(tr("config_error"))
    st.stop()

client = bigquery.Client(project=project)


@st.cache_data(ttl=300)
def read_table(name: str, version: str) -> pd.DataFrame:
    allowed = {"mart_service_daily", "mart_recommendation_daily",
               "mart_algorithm_daily", "mart_confirmed_pair_rank", "mart_raw_health",
               "mart_post_inventory", "mart_recommendation_generation"}
    if name not in allowed:
        raise ValueError("Unknown mart")
    rows = client.query(f"SELECT * FROM `{project}.{dataset}.{name}`",
                        location=location).result()
    return pd.DataFrame([dict(row.items()) for row in rows])


try:
    status = list(client.query(
        f"SELECT state, recorded_at FROM `{project}.{dataset}.pipeline_status` "
        "ORDER BY recorded_at DESC LIMIT 1", location=location).result())
except Exception as exc:
    st.error(tr("status_error"))
    st.caption(type(exc).__name__)
    st.stop()
if not status or status[0].state != "READY":
    state = status[0].state if status else tr("no_run")
    st.warning(tr("not_ready", state=state))
    st.stop()

st.success(tr("ready", time=status[0].recorded_at))
if datetime.now(timezone.utc) - status[0].recorded_at > timedelta(hours=36):
    st.warning(tr("stale"))
version = status[0].recorded_at.isoformat()
try:
    service = read_table("mart_service_daily", version)
    recommendation = read_table("mart_recommendation_daily", version)
    algorithm = read_table("mart_algorithm_daily", version)
    pairs = read_table("mart_confirmed_pair_rank", version)
    health = read_table("mart_raw_health", version)
    posts = read_table("mart_post_inventory", version)
    generation = read_table("mart_recommendation_generation", version)
except Exception as exc:
    st.error(tr("mart_error"))
    st.caption(type(exc).__name__)
    st.stop()

open_posts = int(posts["open_posts"].sum()) if not posts.empty else 0
completed_posts = int(posts["completed_posts"].sum()) if not posts.empty else 0
generated_runs = int(generation["generated_runs"].sum()) if not generation.empty else 0
generated_items = int(generation["generated_items"].sum()) if not generation.empty else 0
columns = st.columns(4)
columns[0].metric(tr("open_posts"), open_posts)
columns[1].metric(tr("completed_posts"), completed_posts)
columns[2].metric(tr("generated_runs"), generated_runs)
columns[3].metric(tr("generated_items"), generated_items)

st.subheader(tr("posts"))
if posts.empty:
    st.info(tr("posts_empty"))
else:
    show_table(posts.sort_values("post_type"))
    st.caption(tr("posts_note"))

st.subheader(tr("generation"))
if generation.empty:
    st.info(tr("generation_empty"))
else:
    show_table(generation.sort_values("generated_runs", ascending=False))
    st.caption(tr("generation_note"))

st.subheader(tr("service"))
if service.empty:
    st.info(tr("service_empty"))
else:
    show_table(service.sort_values("activity_date", ascending=False))
    st.caption(tr("service_note"))

st.subheader(tr("recommendation"))
if recommendation.empty:
    st.info(tr("recommendation_empty"))
else:
    show_table(recommendation.sort_values("event_date", ascending=False))
    st.caption(tr("recommendation_note"))

st.subheader(tr("algorithm"))
if algorithm.empty:
    st.info(tr("algorithm_empty"))
else:
    show_table(algorithm.sort_values("event_date", ascending=False))

st.subheader(tr("pairs"))
if pairs.empty:
    st.info(tr("pairs_empty"))
else:
    pair_summary = (pairs.assign(
        rank_label=pairs["matched_rank"].fillna(tr("unshown")).astype(str)
    ).groupby(["algorithm_version", "rank_label"], dropna=False)
        .agg(recommendation_runs=("run_id", "count"),
             confirmed_pairs=("pair_id", "nunique"))
        .reset_index())
    show_table(pair_summary)
    st.caption(tr("pairs_note"))

st.subheader(tr("health"))
show_table(health)
st.caption(tr("health_note"))
