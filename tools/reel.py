"""Capture the homepage reel from the pinned demos in demos/ and from the Lab.

    py tools/reel.py            all three cuts
    py tools/reel.py quote      one cut

Each cut is a short muted loop: the 3D Quote Engine and the Apartment Walkthrough Studio
are orbited with a real mouse drag, the Construction Forecast has its weather slider moved
across its range. Frames are canvas or element screenshots, so nothing is screen-recorded.
The frames play forward then back, which makes the loop seamless. Output, in assets/reel/:
<cut>.webm (VP9), <cut>.mp4 (H.264), and the first frame as <cut>-still-1280.webp and
-640.webp. Every film must come in at LIMIT bytes or less: the quality is lowered until it
does, and tools/data/reel.json records what was written and from which demo commit.
"""

from __future__ import annotations

import http.server
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from build_demos import VercelLike  # noqa: E402   demos/ the way the site serves it
from sitekit import serve  # noqa: E402            the site's clean URLs, for the Lab

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "reel"
RECORD = ROOT / "tools" / "data" / "reel.json"
SIZE = (1280, 720)
STILLS = (1280, 640)
FPS = 24
STEPS = 72                    # frames one way: forward then back is 142 frames, 5.9 s
LIMIT = 1_500_000             # bytes per film
NL = chr(10)
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]


def frames(page, n: int) -> None:
    page.evaluate(f"() => new Promise(r => {{ let i = 0; const t = () => (++i < {n} ? requestAnimationFrame(t) : r()); "
                  "requestAnimationFrame(t); })")


def ease(t: float) -> float:
    return (1 - math.cos(math.pi * t)) / 2      # still at both ends, so the turn-around is not a jolt


def orbit(page, canvas, sweep: float, lift: float = 0.0) -> list[bytes]:
    box = canvas.bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(cx - sweep / 2, cy)
    page.mouse.down()
    shots = []
    for i in range(STEPS):
        k = ease(i / (STEPS - 1))
        page.mouse.move(cx - sweep / 2 + sweep * k, cy + lift * k)
        frames(page, 4)
        shots.append(canvas.screenshot())
    page.mouse.up()
    return shots


def quote(page, base: str) -> list[bytes]:
    el = "custom-quote-builder"
    page.goto(f"{base}/demos/quote-engine")
    page.wait_for_function(f"() => document.querySelector('{el}')?.shadowRoot?.querySelector('[data-output=range]')"
                           "?.textContent.includes('$')", timeout=60_000)
    page.locator(f'{el} input[data-addon="outdoorKitchen"]').check()
    page.locator(f'{el} [data-lighting="sunset"]').click()
    frames(page, 90)
    return orbit(page, page.locator(f"{el} canvas").first, sweep=260)


def apartment(page, base: str) -> list[bytes]:
    el = "apartment-walkthrough-studio"
    page.goto(f"{base}/demos/lakeview?quality=high")
    page.wait_for_function(f"() => document.querySelector('{el}')?.hasAttribute('data-ready')", timeout=300_000)
    frames(page, 120)
    return orbit(page, page.locator(f"{el} canvas").first, sweep=300)


def forecast(page, base: str) -> list[bytes]:
    """The Lab panel's two charts and the figures above them, while the weather slider crosses its range.
    Shot at twice the pixel density, because the charts are small on the page."""
    page = page.context.browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2,
                                         reduced_motion="reduce", color_scheme="dark")   # dark: it plays under white type
    page.goto(f"{base}/lab", wait_until="networkidle")
    page.add_style_tag(content=".site-header { visibility: hidden !important; }")
    clip = page.evaluate("""() => {
        const c = document.querySelector('#construction .cf-charts').getBoundingClientRect();
        const w = c.width + 48, h = w * 9 / 16, lift = h - c.height - 24;
        window.scrollTo(0, window.scrollY + c.top - lift - 20);
        const r = document.querySelector('#construction .cf-charts').getBoundingClientRect();
        return { x: r.left - 24, y: r.top - lift, width: w, height: h };
    }""")
    lo, hi = page.evaluate("() => { const s = document.querySelector('#cf-weather'); return [+s.min, +s.max]; }")
    shots = []
    for i in range(STEPS):
        value = lo + (hi - lo) * ease(i / (STEPS - 1))
        page.evaluate("""v => { const s = document.querySelector('#cf-weather'); s.value = v;
                                s.dispatchEvent(new Event('input', { bubbles: true }));
                                s.dispatchEvent(new Event('change', { bubbles: true })); }""", value)
        frames(page, 3)
        shots.append(page.screenshot(clip=clip))
    page.close()
    return shots


CUTS = {"quote": (quote, "quote-engine"), "apartment": (apartment, "lakeview"), "forecast": (forecast, None)}   # None: a site page


def fit(png: bytes, top: bool) -> Image.Image:
    img = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = img.size
    ratio = SIZE[0] / SIZE[1]
    crop_h = min(h, round(w / ratio))
    crop_w = round(crop_h * ratio)
    left = (w - crop_w) // 2
    upper = 0 if top else (h - crop_h) // 2
    return img.crop((left, upper, left + crop_w, upper + crop_h)).resize(SIZE, Image.LANCZOS)


def ffmpeg(args: list[str]) -> None:
    done = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"ffmpeg failed: {done.stderr.strip()[:400]}")


def film(src: str, path: Path, codec: list[str], start: int, stop: int) -> dict:
    draft = Path(src).parent / ("draft" + path.suffix)       # the film in place stays until a good one replaces it
    for crf in range(start, stop + 1, 2):
        ffmpeg(["-framerate", str(FPS), "-i", src, *codec, "-crf", str(crf), "-pix_fmt", "yuv420p", "-an", str(draft)])
        if draft.stat().st_size <= LIMIT:
            shutil.copyfile(draft, path)
            return {"file": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "crf": crf}
    raise SystemExit(f"{path.name}: still over {LIMIT} bytes at crf {stop}")


def write(name: str, shots: list[bytes]) -> list[dict]:
    images = [fit(s, top=name == "forecast") for s in shots]
    loop = images + images[-2:0:-1]
    files = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, img in enumerate(loop):
            img.save(Path(tmp) / f"{i:04d}.png")
        src = str(Path(tmp) / "%04d.png")
        files.append(film(src, OUT / f"{name}.webm", ["-c:v", "libvpx-vp9", "-b:v", "0", "-row-mt", "1"], 32, 50))
        files.append(film(src, OUT / f"{name}.mp4", ["-c:v", "libx264", "-preset", "slow", "-movflags", "+faststart"], 23, 37))
    for width in STILLS:
        path = OUT / f"{name}-still-{width}.webp"
        images[0].resize((width, round(width * SIZE[1] / SIZE[0])), Image.LANCZOS).save(path, "WEBP", quality=80, method=6)
        files.append({"file": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size})
    return files


def main() -> int:
    from playwright.sync_api import sync_playwright
    wanted = sys.argv[1:] or list(CUTS)
    unknown = [w for w in wanted if w not in CUTS]
    if unknown:
        raise SystemExit(f"unknown cut {unknown}: choose from {list(CUTS)}")
    pins = json.loads((ROOT / "tools" / "data" / "demos.json").read_text(encoding="utf-8"))
    record = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else {}
    OUT.mkdir(parents=True, exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: VercelLike(*a, directory=str(ROOT), **k))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    site, site_server = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=GPU)
            for name in wanted:
                shoot, pin = CUTS[name]
                page = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
                files = write(name, shoot(page, base if pin else site))
                page.close()
                record[name] = {"frames": 2 * STEPS - 2, "fps": FPS, "files": files,
                                "source": f"demo commit {pins[pin]['commit']}" if pin else "the Lab's Construction Forecast panel"}
                RECORD.write_text(json.dumps(record, indent=1, sort_keys=True) + NL, encoding="utf-8", newline=NL)
                print(f"{name}: " + ", ".join(f"{Path(f['file']).name} {f['bytes'] // 1024} KB" for f in files))
            browser.close()
    finally:
        server.shutdown()
        site_server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
