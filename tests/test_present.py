import unittest

from usage_dock.model import ProviderSnapshot, UsageWindow
from usage_dock.present import (
    apply_budgets,
    apply_order,
    clamp_round,
    fill_fraction,
    format_remaining,
    has_usage,
    label_for_minutes,
    mini_layout,
    resize_edge, resize_bounds, fit_rings, strip_layout,
    drop_index,
    shown_percent,
    summary_snapshot,
    summary_value,
    summary_window,
    tone,
    windows_from_rate_limits,
)
from usage_dock.settings import Settings


class PresentTest(unittest.TestCase):
    def test_summary_prefers_total_then_tightest_quota(self):
        snap = ProviderSnapshot("cursor", "Cursor", "C", windows=[
            UsageWindow("api", "API", 86), UsageWindow("auto", "Auto", 50),
            UsageWindow("total", "总", 30),
        ])
        self.assertEqual(summary_value(snap, False), ("70%", "总 剩余 70%", "green"))
        snap.windows.pop()
        self.assertEqual(summary_value(snap, True), ("86%", "API 已用 86%", "yellow"))

    def test_pinned_summary_is_scoped_to_one_account_and_does_not_mutate_cards(self):
        windows = [UsageWindow("session", "5h", 92), UsageWindow("weekly", "wk", 25)]
        work = ProviderSnapshot("codex:work", "Codex", "C", windows=windows)
        local = ProviderSnapshot("codex", "Codex", "C", windows=windows)
        settings = Settings(summary_keys={work.id: "weekly"})
        pinned = summary_snapshot(work, settings.summary_keys.get(work.id))
        self.assertEqual(summary_value(pinned, False)[0], "75%")
        self.assertEqual(summary_window(pinned).key, "weekly")
        self.assertEqual(summary_value(summary_snapshot(local, settings.summary_keys.get(local.id)), False)[0], "8%")
        self.assertEqual(len(work.windows), 2)
        self.assertIs(summary_snapshot(work, None), work)

    def test_pinned_summary_does_not_fall_back_to_another_model(self):
        snap = ProviderSnapshot("antigravity", "Antigravity", "A",
                                windows=[UsageWindow("gemini-5h", "Gemini 5h", 13)])
        missing = summary_snapshot(snap, "3p-wk")
        self.assertIsNone(summary_window(missing))
        self.assertEqual(summary_value(missing, True)[0], "—")
        snap.windows.append(UsageWindow("3p-wk", "Claude/GPT wk", 0))
        self.assertEqual(summary_value(summary_snapshot(snap, "3p-wk"), True)[0], "0%")

    def test_local_summary_and_invalid_preferences(self):
        snap = ProviderSnapshot("aider", "Aider", "A", windows=[
            UsageWindow("session", "5h", detail="$1.00"), UsageWindow("weekly", "7d", detail="$3.00")])
        self.assertEqual(summary_value(summary_snapshot(snap, "session"), True)[0], "$1.00")
        self.assertEqual(Settings(summary_keys=["bad"]).summary_keys, {})
        self.assertEqual(Settings(summary_keys={"a": None, "b": "", "c": "weekly"}).summary_keys,
                         {"c": "weekly"})

    def test_mini_layout_adapts_to_count_and_scale(self):
        for count, columns in [(0, 1), (1, 1), (2, 2), (3, 3), (4, 2), (5, 3), (9, 3), (10, 4)]:
            with self.subTest(count=count):
                cols, size = mini_layout(count, 100)
                self.assertEqual(cols, columns)
                self.assertEqual(mini_layout(count, 200), (max(1, min(count, columns * 2)), size * 2))
                self.assertLess(mini_layout(count, 75)[1], size)

    def test_grid_reflows_without_rescaling_icons(self):
        self.assertEqual(mini_layout(6, 75)[0], 2)
        self.assertEqual(mini_layout(6, 100), (3, 44))
        self.assertEqual(mini_layout(6, 200)[0], 6)
        self.assertEqual(mini_layout(6, 100, 2), (2, 44))
        self.assertEqual(mini_layout(2, 100, 5), (2, 48))

    def test_edge_targets_and_fixed_opposite_edges(self):
        for edge, x, y in [('n', 160, 2), ('s', 160, 199), ('e', 319, 100), ('w', 2, 100),
                           ('nw', 9, 9), ('sw', 10, 190), ('ne', 310, 9), ('se', 310, 190)]:
            with self.subTest(edge=edge):
                self.assertEqual(resize_edge(x, y, 320, 200), edge)
                left, top, w, h = resize_bounds(edge, (40, 50, 320, 200), 35, 25, (80, 40), (640, 900), 16)
                self.assertEqual(w, 288 if 'w' in edge else 352 if 'e' in edge else 320)
                self.assertEqual(h, 175 if 'n' in edge else 225 if 's' in edge else 200)
                self.assertEqual(left, 360 - w if 'w' in edge else 40)
                self.assertEqual(top, 250 - h if 'n' in edge else 50)
        self.assertEqual(resize_edge(50, 50, 320, 200), "")
        self.assertEqual(resize_bounds("nw", (0, 0, 320, 200), 999, 999, (80, 40), (640, 900)),
                         (240, 160, 80, 40))

    def test_manual_summary_layouts(self):
        self.assertEqual(fit_rings(6, 400, 112)[0], 6)
        self.assertEqual(fit_rings(6, 128, 260)[0], 2)
        self.assertEqual(fit_rings(1, 160, 70)[0], 1)
        self.assertEqual(fit_rings(16, 80, 100)[0], 1)
        self.assertEqual(strip_layout(6, 360, 45)[0], 6)
        self.assertEqual(strip_layout(6, 360, 72)[0], 3)
        self.assertEqual(Settings(strip_size=[220, 70]).strip_size, [220, 70])
        for invalid in ([], 5, [1], ["bad", 80], [-1, 55]):
            self.assertIsNone(Settings(ring_size=invalid).ring_size)

    def test_drop_thresholds_are_stable_for_unequal_card_heights(self):
        heights = [70, 140, 90]
        for index, y in enumerate((0, 77, 224)):
            self.assertEqual(drop_index(heights, index, y, 7), index)
            self.assertEqual(drop_index(heights, index, 0, 7), 0)
            self.assertEqual(drop_index(heights, index, 310, 7), 2)
        self.assertEqual(drop_index(heights, 0, 73, 7), 0)
        self.assertEqual(drop_index(heights, 0, 74, 7), 1)

    def test_ring_and_summary_agree_for_both_modes(self):
        snap = ProviderSnapshot("cursor", "Cursor", "C", windows=[
            UsageWindow("api", "API", 98), UsageWindow("total", "Total", 22.7),
        ])
        all_windows = snap.windows
        for used in (False, True):
            for windows in (all_windows, all_windows[:1]):
                snap.windows = windows
                quota = summary_window(snap)
                value, _, color = summary_value(snap, used)
                self.assertEqual(value, f"{fill_fraction(quota.used_percent, used):.0%}")
                self.assertEqual(color, tone(quota.used_percent))
        snap.windows.clear()
        self.assertIsNone(summary_window(snap))

    def test_summary_keeps_local_usage_units(self):
        snap = ProviderSnapshot("claude", "Claude", "C", windows=[
            UsageWindow("session", "5h", detail="$1.00"),
            UsageWindow("weekly", "7d", detail="$3.00 · 12k tok"),
        ])
        self.assertEqual(summary_value(snap, False)[0], "$3.00")
        snap.windows.clear()
        self.assertEqual(summary_value(snap, False)[0], "—")

    def test_thresholds_follow_consumption(self):
        self.assertEqual(tone(0), "green")
        self.assertEqual(tone(79.4), "green")
        self.assertEqual(tone(80), "yellow")
        self.assertEqual(tone(89.4), "yellow")
        self.assertEqual(tone(90), "red")
        self.assertEqual(tone(None), "muted")

    def test_used_and_remaining_share_one_rounded_value(self):
        self.assertEqual(shown_percent(66.2, True), 66)
        self.assertEqual(shown_percent(66.2, False), 34)
        self.assertAlmostEqual(fill_fraction(66.2, True), 0.66)
        self.assertAlmostEqual(fill_fraction(66.2, False), 0.34)
        self.assertEqual(clamp_round(float("nan")), 0)
        self.assertEqual(clamp_round(140), 100)

    def test_window_labels_and_codex_payload(self):
        self.assertEqual(label_for_minutes(300, "x"), "5h")
        self.assertEqual(label_for_minutes(10080, "x"), "wk")
        self.assertEqual(label_for_minutes(43200, "x"), "30d")
        windows = windows_from_rate_limits(
            {
                "primary": {"used_percent": 66, "window_minutes": 300, "resets_at": 100},
                "secondary": {"used_percent": 18, "window_minutes": 10080, "resets_at": 200},
                "plan_type": "plus",
            }
        )
        self.assertEqual([item.label for item in windows], ["5h", "wk"])
        self.assertEqual(windows[0].used_percent, 66)

    def test_monthly_spend_cap_when_windows_missing(self):
        windows = windows_from_rate_limits(
            {"primary": None, "secondary": None, "individual_limit": {"remaining_percent": 40, "resets_at": 5}}
        )
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0].key, "monthly")
        self.assertEqual(windows[0].used_percent, 60)

    def test_custom_order_keeps_tools_in_place(self):
        snaps = [ProviderSnapshot(id="b", name="B", mark="B"), ProviderSnapshot(id="a", name="A", mark="A")]
        ordered = apply_order(snaps, ["a", "b"])
        self.assertEqual([item.id for item in ordered], ["a", "b"])
        unknown = apply_order(snaps + [ProviderSnapshot(id="c", name="C", mark="C")], ["b"])
        self.assertEqual([item.id for item in unknown], ["b", "a", "c"])

    def test_reset_countdown(self):
        now = 1_796_270_000
        self.assertEqual(format_remaining(now + 2 * 3600 + 33 * 60, now), "2h 33m")
        self.assertEqual(format_remaining((now + 90) * 1000, now), "1m")

    def test_has_usage_and_hide_empty_default(self):
        self.assertTrue(Settings().hide_empty)
        self.assertFalse(has_usage(ProviderSnapshot(id="copilot", name="Copilot", mark="●")))
        self.assertFalse(
            has_usage(
                ProviderSnapshot(
                    id="empty",
                    name="Empty",
                    mark="E",
                    windows=[UsageWindow("session", "5h", detail="  ")],
                )
            )
        )
        self.assertTrue(
            has_usage(
                ProviderSnapshot(
                    id="codex",
                    name="Codex",
                    mark="⚙",
                    windows=[UsageWindow("session", "5h", used_percent=10)],
                )
            )
        )
        self.assertTrue(
            has_usage(ProviderSnapshot(id="opencode", name="OpenCode", mark="◇", note="$0.10"))
        )
        self.assertTrue(
            has_usage(ProviderSnapshot(id="cursor", name="Cursor", mark="▶", error="网络失败"))
        )

    def test_apply_budgets_converts_spend_to_percent_bar(self):
        s = Settings(budgets={"claude": 20, "bad": -5, "nan": "oops"})
        self.assertEqual(s.budgets, {"claude": 20.0})
        snaps = [
            ProviderSnapshot(
                id="claude",
                name="Claude",
                mark="✳",
                windows=[
                    UsageWindow("session", "5h", detail="$0.50 · 10k tok"),
                    UsageWindow("weekly", "7d", detail="$5.00 · 100k tok"),
                ],
            ),
            ProviderSnapshot(id="aider", name="Aider", mark="⚡", note="$2.50 · 5k tok"),
        ]
        out = apply_budgets(snaps, {"claude": 20.0, "aider": 10.0})
        self.assertIsNone(out[0].windows[0].used_percent)
        self.assertAlmostEqual(out[0].windows[1].used_percent, 25.0)
        self.assertEqual(out[0].windows[1].detail, "$5.00 / $20 · 100k tok")
        self.assertAlmostEqual(out[1].windows[0].used_percent, 25.0)
        self.assertEqual(out[1].windows[0].detail, "$2.50 / $10 · 5k tok")
        # Original snapshot remains unmutated
        self.assertIsNone(snaps[0].windows[1].used_percent)


if __name__ == "__main__":
    unittest.main()
