"""Offline checks for the input-response harness. No Playwright, browser or network."""
import pathlib
import tempfile
import unittest
from unittest.mock import patch

import playtest


class FakeTarget:
    def __init__(self, page):
        self.page = page

    def wait_for(self, state):
        self.page.calls.append(("wait_for", state))

    def bounding_box(self):
        return {"x": self.page.boxes.pop(0)}


class FakeKeyboard:
    def __init__(self, page):
        self.page = page

    def down(self, key):
        self.page.calls.append(("down", key))

    def up(self, key):
        self.page.calls.append(("up", key))


class FakePage:
    def __init__(self, boxes, frames, error=None):
        self.boxes = list(boxes)
        self.frames = frames
        self.error = error
        self.calls = []
        self.handlers = {}
        self.keyboard = FakeKeyboard(self)
        self.evaluated = 0

    def on(self, event, handler):
        self.handlers[event] = handler

    def set_default_timeout(self, ms):
        self.calls.append(("timeout", ms))

    def goto(self, url, **kwargs):
        self.calls.append(("goto", url, kwargs.get("wait_until")))
        if self.error:
            self.handlers["pageerror"](RuntimeError("boom"))

    def locator(self, selector):
        self.calls.append(("locator", selector))
        return FakeTarget(self)

    def evaluate(self, script):
        self.evaluated += 1
        return None if self.evaluated == 1 else self.frames

    def wait_for_timeout(self, ms):
        self.calls.append(("wait", ms))


class OfflineContract(unittest.TestCase):
    def run_case(self, page, platform="darwin", **kwargs):
        with patch.object(playtest.sys, "platform", platform), \
                patch.object(playtest, "monotonic", side_effect=[10.0, 10.25]):
            return playtest.run(page, "file:///fixture", "#marker", "ArrowRight", 32, **kwargs)

    def test_passing_input_is_measured(self):
        page = FakePage([0, 544], frames=49)
        result = self.run_case(page)
        self.assertEqual(result, dict(passed=True, ready_ms=250, delta_x_px=544.0,
                                      animation_callbacks=49, page_errors=0,
                                      browser_pss_mib=None, processes_sampled=0))
        self.assertIn(("goto", "file:///fixture", "domcontentloaded"), page.calls)
        self.assertIn(("down", "ArrowRight"), page.calls)
        self.assertIn(("up", "ArrowRight"), page.calls)
        self.assertIn(("wait", 180), page.calls)
        self.assertIn(("wait", 120), page.calls)

    def test_stuck_control_fails(self):
        result = self.run_case(FakePage([0, 0], frames=47))
        self.assertFalse(result["passed"])
        self.assertEqual(result["delta_x_px"], 0.0)

    def test_short_travel_fails(self):
        result = self.run_case(FakePage([10, 41.9], frames=30))
        self.assertFalse(result["passed"])
        self.assertEqual(result["delta_x_px"], 31.9)

    def test_frozen_animation_loop_fails(self):
        result = self.run_case(FakePage([0, 544], frames=1))
        self.assertFalse(result["passed"])
        self.assertEqual(result["animation_callbacks"], 1)

    def test_page_error_fails_even_when_marker_moves(self):
        result = self.run_case(FakePage([0, 544], frames=20, error=True))
        self.assertFalse(result["passed"])
        self.assertEqual(result["page_errors"], 1)

    def test_memory_is_unavailable_without_proc(self):
        self.assertEqual(playtest.tree(12345), (None, 0))

    def test_linux_memory_sample_is_reported(self):
        with patch.object(playtest, "tree", return_value=(901.2, 7)) as sampled:
            result = self.run_case(FakePage([0, 544], frames=49), platform="linux")
        sampled.assert_called_once_with(playtest.os.getpid())
        self.assertEqual(result["browser_pss_mib"], 901.2)
        self.assertEqual(result["processes_sampled"], 7)
        self.assertTrue(result["passed"])

    def test_tree_sums_only_readable_chromium_descendants(self):
        with tempfile.TemporaryDirectory() as root:
            def write(pid, rel, text):
                target = pathlib.Path(root, str(pid), rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)

            write(100, "comm", "chromium\n")
            write(100, "smaps_rollup", "Rss: 999 kB\nPss: 512000 kB\n")
            write(100, "task/1/children", "101 102\n")
            write(101, "comm", "chrome\n")
            write(101, "smaps_rollup", "Pss: 256000 kB\n")
            write(101, "task/1/children", "100\n")   # cycle back to the parent
            write(102, "comm", "python\n")
            write(102, "smaps_rollup", "Pss: 409600 kB\n")
            write(103, "comm", "chrome-headless-shell\n")
            write(103, "task/1/children", "\n")       # missing smaps_rollup
            with patch.object(playtest, "Path", lambda *parts: pathlib.Path(root, parts[1])):
                self.assertEqual(playtest.tree(100), (750.0, 2))


if __name__ == "__main__":
    unittest.main()
