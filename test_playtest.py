import unittest
import playtest


class BrowserInput(unittest.TestCase):
    def test_live_and_stuck(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page()
                for suffix, expected in [('', 544), ('?broken', 0)]:
                    result = playtest.run(page, playtest.FIXTURE.as_uri()+suffix, '#marker', 'ArrowRight', 32)
                    self.assertEqual(result['delta_x_px'], expected)
                    self.assertEqual(result['passed'], bool(expected))
            finally:
                browser.close()
