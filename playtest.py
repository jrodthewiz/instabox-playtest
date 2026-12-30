"""Exercise one visible control in headless Chromium."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from time import monotonic
from urllib.parse import urlsplit

FIXTURE = Path(__file__).with_name("input.html").resolve()


def tree(pid):
    """Sum Linux proportional set sizes, limited to readable Chromium descendants."""
    stack, seen = [pid], set()
    pss = count = 0
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        proc = Path('/proc', str(current))
        try:
            for f in (proc / 'task').glob('*/children'):
                stack.extend(map(int, f.read_text().split()))
            if (proc / 'comm').read_text().strip() in (
                'chromium', 'chrome', 'chrome-headless', 'headless_shell', 'chrome-headless-shell'
            ):
                match = re.search(r'^Pss:\s+(\d+)', (proc / 'smaps_rollup').read_text(), re.M)
                if match:
                    pss += int(match[1])
                    count += 1
        except (OSError, ValueError):
            continue
    return round(pss / 1024, 1) if count else None, count


def run(page, url, selector, key, distance, folder=None):
    errors = []
    page.on('pageerror', lambda error: errors.append(type(error).__name__))
    page.set_default_timeout(12000)
    start = monotonic()
    page.goto(url, wait_until='domcontentloaded', timeout=25000)
    target = page.locator(selector)
    target.wait_for(state='visible')
    ready = round((monotonic() - start) * 1000)
    before = target.bounding_box()['x']
    if folder:
        page.screenshot(path=str(folder / 'before.png'))
    page.evaluate("""() => {
        window.__inputFrames = 0;
        requestAnimationFrame(function tick() {
            if (++window.__inputFrames < 1000) requestAnimationFrame(tick);
        });
    }""")
    page.keyboard.down(key)
    try:
        page.wait_for_timeout(180)
    finally:
        page.keyboard.up(key)
    page.wait_for_timeout(120)
    after = target.bounding_box()['x']
    frames = page.evaluate('window.__inputFrames')
    if folder:
        page.screenshot(path=str(folder / 'after.png'))
    memory, count = tree(os.getpid()) if sys.platform.startswith('linux') else (None, 0)
    delta = round(after - before, 2)
    return dict(passed=abs(delta) >= distance and frames >= 2 and not errors,
                ready_ms=ready, delta_x_px=delta, animation_callbacks=frames,
                page_errors=len(errors), browser_pss_mib=memory, processes_sampled=count)


def main():
    from playwright.sync_api import sync_playwright, Error
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--broken', action='store_true', help='Disable input in the sample')
    p.add_argument('--url', help='Your own HTTP(S) test page')
    p.add_argument('--selector', default='#marker')
    p.add_argument('--key', default='ArrowRight')
    p.add_argument('--distance', type=int, default=32)
    p.add_argument('--chrome', action='store_true', help='Use installed Google Chrome')
    p.add_argument('--out', type=Path, help='New directory for two PNGs and result.json')
    args = p.parse_args()
    if args.distance < 1 or (args.url and args.broken):
        p.error('Use a positive distance and reserve --broken for the sample.')
    if args.url:
        parsed = urlsplit(args.url)
        if parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username is not None:
            p.error('Provide a test URL without credentials.')
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
    url = args.url or FIXTURE.as_uri() + ('?broken' if args.broken else '')
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome' if args.chrome else None, headless=True)
            try:
                page = browser.new_page(viewport={'width':760, 'height':300})
                result = run(page, url, args.selector, args.key, args.distance, args.out)
            finally:
                browser.close()
    except Error:
        sys.exit('Browser or target failed. Check installation, page and selector.')
    text = json.dumps(result, indent=2)
    print(text)
    if args.out:
        (args.out / 'result.json').write_text(text, encoding='utf8')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
