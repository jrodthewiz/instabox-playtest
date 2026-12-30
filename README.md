# InstaBox Playtest

A page can finish loading and still ignore input. This small Playwright test presses a key and measures how far a visible element actually moves.

| Before input | After ArrowRight |
| --- | --- |
| ![Keyboard test at zero pixels](docs/before.png) | ![Input moved the marker 544 pixels to the target](docs/after.png) |

In the local Chrome run above, the working page produced 49 animation callbacks. With input disabled it still produced 47, but the marker stayed at zero. Counting frames alone would have missed the bug.

## Run the two cases

Use Python 3.10 or newer in the repository root. The sample is a local HTML file. No server or account is needed.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python playtest.py --out out/pass
python playtest.py --broken --out out/stuck
```

The first command that runs the test should report **544 pixels** and exit 0. The last command deliberately disables the key handler. The page still draws frames, but the marker moves **zero pixels** and the test exits 1. Open the two PNGs and `result.json` in each fresh output directory. If you have Google Chrome installed, use `--chrome` to run with that browser instead.

## Repeat on InstaBox

In the terminal of an existing Linux box with Python, Git and the browser libraries installed, run

```sh
git clone https://github.com/jrodthewiz/instabox-playtest.git
cd instabox-playtest
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest -v
```

The unittest checks both outcomes and should pass. On a bare Linux image, install the [Chromium system dependencies](https://playwright.dev/python/docs/browsers#install-system-dependencies) first. For repeated checks from your desktop, substitute the box name and use the directory where you cloned the tool.

```sh
instabox exec BOX -- 'cd instabox-playtest && .venv/bin/python playtest.py'
```

The script closes its browser. You manage the VM separately. Download any evidence you want to keep before stopping your box.

## Use your own page

```sh
python playtest.py --url http://127.0.0.1:8000 --selector "#cursor" --key ArrowRight --distance 16
```

Use a page you control with one visible, stationary element that moves horizontally on input. Keys go to the page. A canvas with motion drawn inside a fixed rectangle needs a different position measurement. Compare to a disabled-input run to rule out automatic motion.

- `ready_ms` measures navigation to a visible target, excluding browser startup.
- `animation_callbacks` counts browser callbacks during the test. A pass needs at least two, sufficient movement and no uncaught page errors.
- `browser_pss_mib` samples readable Chromium processes under the runner on Linux. It can be null and is a single sample, not peak memory.

Captures are opt-in. Check them for private content before sharing.
