"""Shoot the stills for the homepage's three image tiles, from the pinned demos in demos/ and from the Lab.

    py tools/home_shots.py              all three
    py tools/home_shots.py forecast     one of them (quote, apartment, forecast)

Output, in assets/home/, is <name>-1280.webp (1280x720) and <name>-640.webp (640x360):

    quote       the 3D Quote Engine's pergola at sunset with the outdoor kitchen, set 20 ft wide
                and moved in on until it fills most of the frame: the canvas only
    apartment   the Apartment Walkthrough Studio's dollhouse view: the canvas only
    forecast    the first chart of the Lab's Construction Forecast with its legend, whole, mounted
                on the panel's own background colour with a margin all round

Both demos lay their controls over the canvas, so the controls are hidden for the shot. The render
is not touched: the pergola is sized with the demo's own sliders and the camera is moved with
the mouse and the demo's own view button, as a visitor would move it. The forecast's
colours are read from the page when it is shot and never written here, and its ground colour is
recorded for the tile behind it. Requests to anything but the local servers are refused, so a
shoot sends nothing out. tools/data/home_shots.json records what was written, when, and from what.
"""

from __future__ import annotations

import http.server
import io
import json
import sys
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Iterator

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from build_demos import VercelLike  # noqa: E402   demos/ the way the site serves it

# The launch flags that make WebGL render here, and no browser housekeeping traffic of its own.
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--disable-background-networking"]


def frames(page, n: int) -> None:
    """Wait for n rendered frames."""
    page.evaluate("n => new Promise(r => { let i = 0; const t = () => (++i < n ? requestAnimationFrame(t) : r()); "
                  "requestAnimationFrame(t); })", n)
from sitekit import serve  # noqa: E402            the site's clean URLs, for the Lab

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Locator, Page

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "home"
RECORD = ROOT / "tools" / "data" / "home_shots.json"
PINS = ROOT / "tools" / "data" / "demos.json"
SIZES = ((1280, 720), (640, 360))
BUDGET = {1280: 90_000, 640: 30_000}    # bytes aimed for: the quality is lowered until a picture fits, down to 62
QUALITIES = range(90, 58, -4)
MARGIN = 48                             # px at 1280 wide, least space round the chart. The 640 is the same picture, so 24
QUOTE_SIZE = {"width": 20, "length": 16}    # ft, on the demo's sliders: wide across the frame, as the picture is
QUOTE_ZOOM = 9                          # wheel notches in from the Isometric view, which frames the pergola small
QUOTE_PAN = (10, -22)                   # px, a right-button drag that centres it after the zoom
APARTMENT_TILT = (0, 6)                 # px, a drag that looks a few degrees further down: the backdrop's edge leaves the top corners
APARTMENT_ZOOM = 6                      # wheel notches in from the studio's opening view
APARTMENT_PAN = (24, -25)               # px, a right-button drag that centres the building after the other two
OPEN_GROUND = (150, 150)                # where the drags start, so no furniture is picked up
FIGURE = "#construction .cf-charts figure.chart-wrap"

# The chart and its legend, without the "show the numbers" link under them. Returns the box to shoot, any
# label that does not lie whole inside it, the panel's background as bytes, and the chart's own title.
MEASURE = """selector => {
    const figure = document.querySelector(selector), svg = figure.querySelector('svg.chart');
    const legend = figure.querySelector('figcaption');
    figure.scrollIntoView({ block: 'center' });
    const a = svg.getBoundingClientRect(), b = legend.getBoundingClientRect();
    const within = (el, box) => { const r = el.getBoundingClientRect();
        return r.left >= box.left && r.right <= box.right && r.top >= box.top && r.bottom <= box.bottom; };
    const cut = [...svg.querySelectorAll('text')].filter(t => !within(t, a))
        .concat([...legend.children].filter(k => !within(k, b))).map(el => el.textContent);
    const x = Math.floor(Math.min(a.left, b.left)), y = Math.floor(a.top);
    const ink = document.createElement('canvas').getContext('2d');
    ink.fillStyle = getComputedStyle(figure.closest('.cf')).backgroundColor;
    ink.fillRect(0, 0, 1, 1);
    return { clip: { x, y, width: Math.ceil(Math.max(a.right, b.right)) - x, height: Math.ceil(b.bottom) - y }, cut,
             ground: [...ink.getImageData(0, 0, 1, 1).data], chart: svg.querySelector('title')?.textContent || '' };
}"""


@dataclass(frozen=True)
class Shot:
    image: Image.Image
    facts: dict[str, str]       # recorded beside the files. A "ground" colour means: mount it whole, do not crop


@contextmanager
def page_at(browser: Browser, base: str, width: int, height: int, **more: str) -> Iterator[Page]:
    """A page at twice the pixel density that can reach the local server at base and nothing else."""
    context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                                  service_workers="block", **more)
    local = base.rstrip("/") + "/"            # with the slash, so a port that merely starts the same is not let through
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(local) else route.abort())
    try:
        yield context.new_page()
    finally:
        context.close()


def veil(page: Page, host: str, css: str) -> None:
    """Hide a demo's controls for the shot. They live in its shadow root, where a page stylesheet cannot reach."""
    page.evaluate("""([host, css]) => { const style = document.createElement('style'); style.textContent = css;
                     document.querySelector(host).shadowRoot.appendChild(style); }""", [host, css])


def press(button: Locator, on: bool) -> None:
    if (button.get_attribute("aria-pressed") == "true") != on:
        button.click()


def drag(page: Page, by: tuple[int, int], button: str, start: tuple[float, float] = OPEN_GROUND) -> None:
    page.mouse.move(*start)
    page.mouse.down(button=button)
    page.mouse.move(start[0] + by[0], start[1] + by[1], steps=10)
    page.mouse.up(button=button)
    frames(page, 30)


def slide(slider: Locator, value: int) -> None:
    """Set a range input the way dragging it does: the value, then the events a drag sends."""
    slider.evaluate("""(input, value) => { input.value = value;
                       for (const kind of ['input', 'change']) input.dispatchEvent(new Event(kind, { bubbles: true })); }""",
                    str(value))
    if slider.input_value() != str(value):
        raise SystemExit(f"quote: the slider did not take {value}, it reads {slider.input_value()}")


def png(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def quote(browser: Browser, base: str) -> Shot:
    """At 900 px wide the demo stacks its panel under a stage that is 16:9 to within a few pixels, so nothing
    has to be cropped off the picture. The demo's own views stand well back from the pergola, which left it
    small in the tile, so the pergola is set wide and the camera is wheeled in until it fills most of the
    frame, whole. The camera has to come to rest before the wheel: a wheel during its glide is thrown away."""
    el = "custom-quote-builder"
    with page_at(browser, base, 900, 900) as page:
        page.goto(f"{base}/demos/quote-engine")
        page.wait_for_function(f"() => document.querySelector('{el}')?.shadowRoot?.querySelector('[data-output=range]')"
                               "?.textContent.includes('$')", timeout=60_000)
        page.locator(f'{el} input[data-addon="outdoorKitchen"]').check()
        press(page.locator(f'{el} [data-lighting="sunset"]'), True)
        press(page.locator(f'{el} [data-action="dims"]'), False)     # its own switch: the measuring lines are in the canvas
        for field, feet in QUOTE_SIZE.items():
            slide(page.locator(f'{el} input[data-field="{field}"]'), feet)
        frames(page, 30)
        page.locator(f'{el} [data-camera="isometric"]').click()
        frames(page, 120)
        canvas = page.locator(f"{el} canvas").first
        canvas.evaluate("c => c.scrollIntoView({ block: 'end' })")   # clear of the demo page's sticky header
        veil(page, el, ".qb-toolbar, .qb-hint { visibility: hidden !important; }"
                       " .qb-root, .qb-stage { border-radius: 0 !important; }")    # the frame's round corners show the page
        frames(page, 60)
        box = canvas.bounding_box()
        middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        for _ in range(QUOTE_ZOOM):
            page.mouse.move(*middle)
            page.mouse.wheel(0, -100)
            frames(page, 60)
        drag(page, QUOTE_PAN, "right", start=(box["x"] + 40, box["y"] + box["height"] - 30))    # open patio, no pergola under it
        page.mouse.move(2, 2)
        frames(page, 90)
        return Shot(png(canvas.screenshot()), {"pergola": " by ".join(f"{feet} ft" for feet in QUOTE_SIZE.values()),
                                               "view": f"Isometric, {QUOTE_ZOOM} wheel notches in"})


def apartment(browser: Browser, base: str) -> Shot:
    """The studio has a Collapse control, but it leaves the panel's header, the title bar and the Walk button,
    so everything laid over the viewport is hidden instead. Hidden controls take no clicks: the wheel and the
    drag below land on the canvas wherever they start."""
    el, width, height = "apartment-walkthrough-studio", 1280, 720
    with page_at(browser, base, width, height) as page:
        page.goto(f"{base}/demos/lakeview?quality=high")
        page.wait_for_function(f"() => document.querySelector('{el}')?.hasAttribute('data-ready')", timeout=300_000)
        frames(page, 120)
        veil(page, el, ".studio > :not(.viewport) { visibility: hidden !important; }")
        drag(page, APARTMENT_TILT, "left")
        page.mouse.move(width / 2, height / 2)
        for _ in range(APARTMENT_ZOOM):
            page.mouse.wheel(0, -100)
            frames(page, 6)
        drag(page, APARTMENT_PAN, "right")
        page.mouse.move(2, 2)
        frames(page, 90)
        return Shot(png(page.locator(f"{el} canvas").first.screenshot()), {})


def forecast(browser: Browser, base: str) -> Shot:
    """At 720 px wide the panel's two charts stack, and one chart with its legend is close to the shape of the
    space inside the margin. Refuses when a label is cut off or when the ground is not the colour behind the chart."""
    with page_at(browser, base, 720, 900, color_scheme="dark", reduced_motion="reduce") as page:
        page.goto(f"{base}/lab#construction", wait_until="networkidle")
        page.wait_for_function("selector => !!document.querySelector(selector + ' svg.chart text')", arg=FIGURE)
        page.evaluate("() => document.fonts.ready.then(() => true)")
        seen = page.evaluate(MEASURE, FIGURE)
        if seen["cut"]:
            raise SystemExit(f"forecast: not whole inside the chart: {seen['cut']}")
        red, green, blue, alpha = seen["ground"]
        if alpha != 255:
            raise SystemExit("forecast: the panel's background is not opaque, so it has no one ground colour")
        frames(page, 3)
        image = png(page.screenshot(clip=seen["clip"]))
        corners = (image.getpixel((0, 0)), image.getpixel((image.width - 1, 0)))
        if any(abs(got - want) > 2 for corner in corners for got, want in zip(corner, (red, green, blue))):
            raise SystemExit(f"forecast: the panel's colour {(red, green, blue)} is not behind the chart: {corners}")
        return Shot(image, {"ground": f"#{red:02x}{green:02x}{blue:02x}", "chart": seen["chart"]})


SUBJECTS = {"quote": (quote, "quote-engine"), "apartment": (apartment, "lakeview"), "forecast": (forecast, None)}   # None: a site page


def fill(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """The middle of the image at the picture's shape."""
    width = min(image.width, round(image.height * size[0] / size[1]))
    height = min(image.height, round(width * size[1] / size[0]))
    left, top = (image.width - width) // 2, (image.height - height) // 2
    return image.crop((left, top, left + width, top + height)).resize(size, Image.LANCZOS)


def mount(image: Image.Image, ground: str, size: tuple[int, int]) -> Image.Image:
    """The whole image, centred on its ground colour, as large as the margin allows."""
    margin = round(MARGIN * size[0] / SIZES[0][0])
    scale = min((size[0] - 2 * margin) / image.width, (size[1] - 2 * margin) / image.height)
    scaled = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    picture = Image.new("RGB", size, ground)
    picture.paste(scaled, ((size[0] - scaled.width) // 2, (size[1] - scaled.height) // 2))
    return picture


def encode(picture: Image.Image, limit: int) -> tuple[bytes, int]:
    for quality in QUALITIES:
        buffer = io.BytesIO()
        picture.save(buffer, "WEBP", quality=quality, method=6)
        if buffer.tell() <= limit:
            break
    return buffer.getvalue(), quality


def write(name: str, shot: Shot) -> list[dict]:
    files = []
    for size in SIZES:
        ground = shot.facts.get("ground")
        picture = mount(shot.image, ground, size) if ground else fill(shot.image, size)
        data, quality = encode(picture, BUDGET[size[0]])
        path = OUT / f"{name}-{size[0]}.webp"
        path.write_bytes(data)
        files.append({"file": path.relative_to(ROOT).as_posix(), "bytes": len(data), "width": picture.width,
                      "height": picture.height, "quality": quality})
    return files


def shoot(browser: Browser, name: str, base: str, source: str, record: dict) -> dict:
    """One subject: shot, written, and the record on disk brought up to date. Returns the new record."""
    shot = SUBJECTS[name][0](browser, base)
    files = write(name, shot)
    entry = {"files": files, "shot_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": source, **shot.facts}
    record = {**record, name: entry}
    RECORD.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"{name}: " + ", ".join(f"{Path(f['file']).name} {f['bytes'] / 1024:.0f} KB q{f['quality']}" for f in files))
    return record


def main() -> int:
    from playwright.sync_api import sync_playwright
    wanted = sys.argv[1:] or list(SUBJECTS)
    unknown = [w for w in wanted if w not in SUBJECTS]
    if unknown:
        raise SystemExit(f"unknown subject {unknown}: choose from {list(SUBJECTS)}")
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    record = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else {}
    OUT.mkdir(parents=True, exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: VercelLike(*a, directory=str(ROOT), **k))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    demos = f"http://127.0.0.1:{server.server_address[1]}"
    site, site_server = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=GPU)
            try:
                for name in wanted:
                    pin = SUBJECTS[name][1]
                    source = f"demos/{pin} at demo commit {pins[pin]['commit']}" if pin else "the Lab's Construction Forecast, /lab#construction"
                    record = shoot(browser, name, demos if pin else site, source, record)
            finally:
                browser.close()
    finally:
        server.shutdown()
        site_server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
