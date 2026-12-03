import json
import tempfile
import unittest
from pathlib import Path

from usage_dock.local_spend import format_spend, spend_windows
from usage_dock.providers.aider import AiderProvider
from usage_dock.providers.claude import summarize_transcript
from usage_dock.providers.cline import ClineProvider
from usage_dock.providers.codex import CodexProvider, latest_rate_limits, snapshot_from_file
from usage_dock.providers.continue_dev import ContinueProvider
from usage_dock.providers.feeds import snapshot_from_feed
from usage_dock.quota import parse_agy_summary, parse_cursor_period, parse_zhipu_quota


class CodexParseTest(unittest.TestCase):
    def test_reads_latest_rate_limits_from_rollout_tail(self):
        line = {
            "type": "event_msg",
            "payload": {
                "type": "token_count",
                "rate_limits": {
                    "primary": {"used_percent": 66.0, "window_minutes": 300, "resets_at": 1796270290},
                    "secondary": {"used_percent": 18.0, "window_minutes": 10080, "resets_at": 1796795781},
                    "plan_type": "plus",
                },
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rollout-test.jsonl"
            path.write_text("not json\n" + json.dumps({"used_percent": 1}) + "\n" + json.dumps(line) + "\n", encoding="utf-8")
            self.assertEqual(latest_rate_limits(path.read_text())["plan_type"], "plus")
            snap = snapshot_from_file(path)
        self.assertEqual(snap.plan, "Plus")
        self.assertEqual([item.label for item in snap.windows], ["5h", "wk"])
        self.assertEqual(snap.windows[0].used_percent, 66)

    def test_reads_most_recently_modified_rollout_across_days(self):
        import os

        old_line = json.dumps(
            {
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "rate_limits": {"primary": {"used_percent": 66.0, "window_minutes": 300}},
                },
            }
        )
        new_line = json.dumps(
            {
                "type": "event_msg",
                "payload": {
                    "type": "token_count",
                    "rate_limits": {"primary": {"used_percent": 37.0, "window_minutes": 300}},
                },
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            day1 = home / "sessions" / "2026" / "12" / "02"
            day2 = home / "sessions" / "2026" / "12" / "03"
            day1.mkdir(parents=True)
            day2.mkdir(parents=True)
            f_prev_day_active = day1 / "rollout-active.jsonl"
            f_today_older = day2 / "rollout-older.jsonl"
            f_today_older.write_text(old_line + "\n", encoding="utf-8")
            f_prev_day_active.write_text(new_line + "\n", encoding="utf-8")
            os.utime(f_today_older, (1_796_266_000, 1_796_266_000))
            os.utime(f_prev_day_active, (1_796_278_000, 1_796_278_000))
            snap = CodexProvider(home=home).read()
        self.assertEqual(snap.windows[0].used_percent, 37.0)


class ClaudeParseTest(unittest.TestCase):
    def test_sums_turn_tokens_and_keeps_last_cost(self):
        rows = [
            {"type": "assistant", "message": {"usage": {"input_tokens": 1000, "output_tokens": 250}}},
            {"type": "cost-state", "totalCostUSD": 0.10},
            {"type": "assistant", "message": {"usage": {"input_tokens": 20, "output_tokens": 5}}},
            {"type": "cost-state", "totalCostUSD": 0.25},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            cost, tokens, windows = summarize_transcript(path)
        self.assertEqual(cost, 0.25)
        self.assertEqual(tokens, 1275)
        self.assertEqual(windows, [])


class QuotaParseTest(unittest.TestCase):
    def test_zhipu_credit_windows(self):
        windows = parse_zhipu_quota(
            {
                "success": True,
                "data": {
                    "limits": [
                        {"type": "CREDIT_LIMIT", "unit": 3, "percentage": 12, "nextResetTime": 1796300000000},
                        {"type": "CREDIT_LIMIT", "unit": 6, "percentage": 41, "nextResetTime": 1796900000000},
                        {"type": "OTHER", "unit": 3, "percentage": 99},
                    ]
                },
            }
        )
        self.assertEqual([(item.label, item.used_percent) for item in windows], [("5h", 12), ("wk", 41)])

    def test_zhipu_without_plan_is_empty(self):
        self.assertEqual(parse_zhipu_quota({"code": 500, "success": False, "msg": "no plan"}), [])

    def test_cursor_period_percents(self):
        windows = parse_cursor_period(
            {
                "billingCycleEnd": "1798769644000",
                "planUsage": {"apiPercentUsed": 99.52, "autoPercentUsed": 55.3, "totalPercentUsed": 62.4},
                "spendLimitUsage": {
                    "pooledLimit": "175000",
                    "pooledUsed": 43,
                    "pooledRemaining": "174957",
                    "limitType": "team",
                },
            }
        )
        self.assertEqual([w.label for w in windows], ["API", "Auto", "总", "团队"])
        self.assertEqual(windows[0].label, "API")
        self.assertAlmostEqual(windows[0].used_percent, 99.52)
        self.assertEqual(windows[0].resets_at, 1798769644000)
        self.assertAlmostEqual(windows[3].used_percent, 43 / 175000 * 100)
        self.assertEqual(windows[3].detail, "0.43 / 1,750$")

    def test_agy_remaining_becomes_used_percent(self):
        windows = parse_agy_summary(
            {
                "groups": [
                    {
                        "buckets": [
                            {"bucketId": "gemini-5h", "remainingFraction": 0.833, "resetTime": "2026-12-03T06:12:55Z"},
                            {"bucketId": "gemini-weekly", "remainingFraction": 0.393},
                            {"bucketId": "3p-5h", "remainingFraction": 1},
                            {"bucketId": "3p-weekly", "remainingFraction": 1},
                            {"bucketId": "future-bucket", "remainingFraction": 0.3},
                        ]
                    }
                ]
            }
        )
        self.assertEqual(
            [(item.label, round(item.used_percent)) for item in windows],
            [("Gemini 5h", 17), ("Gemini wk", 61), ("3p 5h", 0), ("3p wk", 0)],
        )
        self.assertIsNotNone(windows[0].resets_at)


class SpendTest(unittest.TestCase):
    def test_rolls_five_hour_and_week(self):
        import sqlite3

        now = 1_800_000_000
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cc.db"
            con = sqlite3.connect(path)
            con.execute(
                """CREATE TABLE proxy_request_logs (
                    created_at REAL, total_cost_usd REAL, input_tokens INT, output_tokens INT,
                    cache_read_tokens INT, cache_creation_tokens INT, app_type TEXT)"""
            )
            con.execute(
                "INSERT INTO proxy_request_logs VALUES (?,?,?,?,?,?,?)",
                (now - 60, 1.5, 1000, 500, 0, 0, "agy"),
            )
            con.execute(
                "INSERT INTO proxy_request_logs VALUES (?,?,?,?,?,?,?)",
                (now - 3 * 86400, 2, 2000, 0, 0, 0, "agy"),
            )
            con.commit()
            con.close()
            windows = spend_windows("agy", db_path=path, now=now)
        self.assertEqual(windows[0].label, "5h")
        self.assertEqual(windows[0].detail, "$1.50 · 1.5k tok")
        self.assertIn("3.50", windows[1].detail)
        self.assertEqual(format_spend(0, 0, 3), "3 次")


class FeedTest(unittest.TestCase):
    def test_feed_becomes_a_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grok.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "grok",
                        "name": "Grok",
                        "mark": "G",
                        "plan": "Super",
                        "windows": [{"label": "5h", "usedPercent": 12, "resetsAt": 1796300000}],
                    }
                ),
                encoding="utf-8",
            )
            snap = snapshot_from_feed(path)
        self.assertEqual(snap.name, "Grok")
        self.assertEqual(snap.windows[0].used_percent, 12)
        self.assertEqual(snap.windows[0].label, "5h")


class NewProvidersTest(unittest.TestCase):
    def test_cline_reads_task_history(self):
        import time

        now_ms = int(time.time() * 1000)
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            state_dir = home / ".config" / "Code" / "User" / "globalStorage" / "saoudrizwan.claude-dev" / "state"
            state_dir.mkdir(parents=True)
            (state_dir / "taskHistory.json").write_text(
                json.dumps([{"ts": now_ms - 60_000, "totalCost": 1.25, "tokensIn": 1000, "tokensOut": 500}]),
                encoding="utf-8",
            )
            provider = ClineProvider(home=home)
            self.assertTrue(provider.detect())
            snap = provider.read()
        self.assertEqual(snap.id, "cline")
        self.assertEqual([w.label for w in snap.windows], ["5h", "7d"])
        self.assertIn("$1.25", snap.windows[0].detail)

    def test_aider_and_continue_read_local_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".aider").mkdir()
            (home / ".aider" / "analytics.jsonl").write_text(
                json.dumps({"properties": {"cost": 0.42, "total_tokens": 2500}}) + "\n",
                encoding="utf-8",
            )
            (home / ".continue" / "sessions").mkdir(parents=True)
            (home / ".continue" / "sessions" / "sessions.json").write_text(
                json.dumps([{"id": "1"}, {"id": "2"}]),
                encoding="utf-8",
            )
            aider_snap = AiderProvider(home=home).read()
            cont_snap = ContinueProvider(home=home).read()
        self.assertIn("$0.42", aider_snap.note)
        self.assertIn("2.5k tok", aider_snap.note)
        self.assertEqual(cont_snap.note, "2 个会话")


if __name__ == "__main__":
    unittest.main()
