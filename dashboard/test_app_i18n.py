"""Render both dashboard languages against a small, isolated mart response."""

import os
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class DashboardLanguageTest(unittest.TestCase):
    def test_english_default_and_korean_switch(self):
        now = datetime.now(timezone.utc)
        rows = {
            "mart_post_inventory": [{"post_type": "LOST", "open_posts": 1, "completed_posts": 0}],
            "mart_recommendation_generation": [{"generated_runs": 1, "generated_items": 2}],
            "mart_raw_health": [{"table_name": "posts", "row_count": 1, "latest_source_at": now}],
        }

        def query(sql, **_kwargs):
            if "pipeline_status" in sql:
                result = [SimpleNamespace(state="READY", recorded_at=now)]
            else:
                name = next((name for name in rows if f".{name}`" in sql), None)
                result = rows.get(name, [])
            return SimpleNamespace(result=lambda: result)

        with patch.dict(os.environ, {"GCP_PROJECT_ID": "skku-demo-project", "BIGQUERY_ANALYTICS_DATASET": "analytics"}), \
                patch("google.cloud.bigquery.Client") as client:
            client.return_value.query.side_effect = query
            app = AppTest.from_file("app.py").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.title[0].value, "SKKU Finder Analytics")
            self.assertEqual(app.metric[0].label, "Open posts")
            self.assertIn("Post type", app.dataframe[0].value.columns)
            self.assertEqual(app.dataframe[0].value.iloc[0]["Post type"], "Lost")
            self.assertIn("Raw table", app.dataframe[-1].value.columns)

            app.selectbox[0].select("한국어").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.title[0].value, "SKKU Finder 분석")
            self.assertEqual(app.metric[0].label, "진행 중 게시글")
            self.assertIn("게시글 유형", app.dataframe[0].value.columns)
            self.assertEqual(app.dataframe[0].value.iloc[0]["게시글 유형"], "분실")


if __name__ == "__main__":
    unittest.main()
