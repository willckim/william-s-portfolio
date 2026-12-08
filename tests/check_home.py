"""Home: the cover and its portrait, the phone menu, the work tiles, Now, and the role.

    py tests/check_home.py

Where the expected values come from. Each one is copied from an owner's brief or
measured from a source the page is not, never read off the page under test:

- Brief of 2026-12-06 (direction C, picked by the owner from /_proto/c): the tiles'
  order and links, the section headline, the three numbers, "30m to 10m" with no
  tilde and "about" in the small text under it, captions below the pictures on phones,
  only the name and a Menu button in the phone header, the portrait small on phones
  and served to them as a smaller WebP file.
- The face box (FACE) was measured by eye on assets/me.jpg, the owner's photograph,
  in fractions of that photograph. PHONE_CROP is the box the phone files were cut
  from. It is a fact about how the files were made, so it is graded here against
  the pixels: the crop of me.jpg must match the phone file, and a shifted box must
  not (the control).
- Brief of 2026-12-07 (the owner's notes on the first screenshots): no big empty gap
  between a number and its text on desktop, the caption card never over the Quote
  Engine picture, the headline moved up so the buttons show without scrolling on a
  1366 by 768 laptop, and the photo filling more of the cobalt column. The numbers
  that turn those into rows (LAPTOP, TOP_QUARTER, BARS, FILLS, NEAR, UNUSED) are this
  check's reading of that brief, written before the page was changed, and each row
  was seen failing on the page as it stood.
- Brief of 2026-10-20: the three Now lines and the One Website Project wording.
- Brief of 2026-12-06 (role): CRM Developer, IT, November 2026 to present, and before
  that Staff Accountant, March 2026 to November 2026.

What this does NOT grade: whether the face box was measured well, or how much of its
picture the pergola fills (a person has to look at the screenshots for both), and
whether the briefs' facts are true. The résumé is the
only second source for those, and it is a PDF this check does not read.

Each stat appears once on Home. Home loads no demo code, no 3D library and no frame:
the demos load on their own pages, on a click.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright

from check_copy import TextOf, page_file
from sitekit import ROOT, Report, serve, site_pages

HEADLINE = "Open it. Break it. Check the numbers."
TILES = [("3D Quote Engine", "/work/quote-engine"), ("Apartment Walkthrough Studio", "/work/apartment-studio"),
         ("Construction Forecast", "/lab#construction")]
STATS = [("12h to 10m", "/work/concur"), ("95–97%", "/work/concur#results-h"), ("30m to 10m", "/work/royalty")]
ONCE = ("12h", "95–97%", "30m")
NOW = [("CPA exams", "January 2027"),
       ("One Website Project", "In progress, with ongoing improvements through 2027"),
       ("Recently shipped", "3D Quote Engine and Apartment Walkthrough Studio, both live on this site.")]
ONGOING = "in progress, with ongoing improvements through 2027"
# Where the One Website Project is described, and the element that describes it there.
ONE_WEBSITE = {"/": ".now", "/about": "main", "/work": '.ix-row[data-preview="consolidation"]',
               "/work/consolidation": "main", "/quick": 'li:has(a[href="/work/consolidation"])'}
SELECTED = "the VP of Accounting selected me to lead the team's automation work"
DEMO_CODE = re.compile(r"/demos/|\.(?:glb|gltf|hdr|ktx2|exr)(?:\?|$)|jspdf|quote-builder|three(?:\.module)?(?:\.min)?\.js|/three@", re.I)
ROLE = "CRM Developer, IT"
ROLE_SINCE = "November 2026 to present"
BEFORE = "March 2026 to November 2026"
CRM_ITEMS = [("Trade Show Lead Import Tool", "In use"), ("Rep Offboarding Flow", "Built and tested")]
TALK = "Happy to talk about CRM, financial systems, and applied AI work"
OLD_TALK = "Open to finance systems, solutions, and applied AI roles"
QUANTUM = re.compile(r"quantum|grover|qiskit|mosca|sixteen (?:states|bars)", re.I)
HEAD_TAGS = """() => ({ title: document.title,
    description: document.querySelector('meta[name=description]')?.content || '',
    ogTitle: document.querySelector('meta[property="og:title"]')?.content || '',
    ogDescription: document.querySelector('meta[property="og:description"]')?.content || '' })"""

DESKTOP = {"viewport": {"width": 1280, "height": 900}}
PHONE = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}
NARROW = (("small phone", 320, 640), ("phone", 390, 844), ("tablet", 768, 1024))
WIDE = ((960, 800), (1280, 900), (1366, 768), (1920, 1080))     # the desktop layout, from its narrowest
# A 1366 by 768 laptop. The screen itself, then what a browser leaves of it under its own
# bars and the taskbar (about 135 px), then the same with a bookmarks bar as well.
LAPTOP = ((1366, 768), (1366, 633), (1366, 600))
BARS = 100              # px. On the full 768 the buttons end at least this far above the bottom
TOP_QUARTER = 0.25      # the headline starts in this share of the screen, at most
FILLS = 0.60            # the portrait takes at least this share of the cobalt column
NEAR = 64               # px, the most between a number and its text
UNUSED = 0.25           # the most of a number tile's height that may hold nothing

# The portrait. All boxes are (left, top, right, bottom) in fractions of assets/me.jpg.
FACE = (0.285, 0.102, 0.683, 0.522)          # hairline to chin, ear to ear, measured by eye
PHONE_CROP = (150 / 1200, 60 / 1500, 1050 / 1200, 960 / 1500)
FULL = (0.0, 0.0, 1.0, 1.0)
PORTRAIT_FILES = {"me-phone-240.webp": PHONE_CROP, "me-phone-400.webp": PHONE_CROP,
                  "me-640.webp": FULL, "me-960.webp": FULL}
SAME_PICTURE = 6.0      # mean difference, 0 to 255, between a file and the crop it claims to be

# What part of its own file the portrait is showing, after object-fit: cover.
PORTRAIT = """() => {
  const img = document.querySelector('.portrait img');
  if (!img || !img.closest('.cover-side')) return null;
  const r = img.getBoundingClientRect();
  const scale = Math.max(r.width / img.naturalWidth, r.height / img.naturalHeight);
  const w = r.width / scale / img.naturalWidth, h = r.height / scale / img.naturalHeight;
  const fig = img.closest('.cover-side').getBoundingClientRect();
  return { src: img.currentSrc.split('/').pop(), width: Math.round(r.width), height: Math.round(r.height),
           fit: getComputedStyle(img).objectFit, loaded: img.complete && img.naturalWidth > 0,
           centred: getComputedStyle(img).objectPosition === '50% 50%',     // "shows" below assumes it
           column: Math.round(fig.width * fig.height),
           shows: [(1 - w) / 2, (1 - h) / 2, (1 + w) / 2, (1 + h) / 2],
           inside: r.left >= fig.left - 1 && r.right <= fig.right + 1 && r.top >= fig.top - 1 && r.bottom <= fig.bottom + 1
                   && r.left >= 0 && r.right <= innerWidth + 1,
           vh: innerHeight, vw: innerWidth }; }"""

HEADER = """() => {
  const shown = e => { const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const head = document.querySelector('.site-header'), panel = document.querySelector('.cover-side');
  if (!head || !panel || !head.querySelector('.menu-btn') || !head.querySelector('.brand')) return null;
  const side = panel.getBoundingClientRect();
  const controls = [...head.querySelectorAll('a, button')].filter(shown);
  const rect = e => e.getBoundingClientRect();
  const hits = controls.filter(c => { const r = rect(c);
    return r.left < side.right && r.right > side.left && r.top < side.bottom && r.bottom > side.top; });
  const brand = rect(head.querySelector('.brand')), btn = rect(head.querySelector('.menu-btn'));
  return { names: controls.map(c => (c.innerText.trim() || c.className).replace(/\\s+/g, ' ')),
           height: Math.round(rect(head).height), oneRow: brand.top < btn.bottom && btn.top < brand.bottom,
           wraps: controls.filter(c => rect(c).height > 60 || rect(c).right > innerWidth + 1 || rect(c).left < -1)
                          .map(c => c.textContent.trim()),
           inPhoto: hits.map(c => c.textContent.trim() || c.className),
           photoControls: document.querySelectorAll('.cover-side a, .cover-side button').length,
           over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
           expanded: head.querySelector('.menu-btn').getAttribute('aria-expanded'),
           focus: document.activeElement.className }; }"""

# Each picture tile: where the caption sits against the picture, and whether anything is
# painted over the picture (hit-tested at its centre and just inside each corner).
TILE_PROBE = """() => [...document.querySelectorAll('.tile-img')].map(t => {
  const img = t.querySelector('img'), cap = t.querySelector('.cap');
  img.scrollIntoView({ block: 'center', behavior: 'instant' });
  const r = img.getBoundingClientRect(), c = cap.getBoundingClientRect();
  const pts = [[.5, .5], [.04, .04], [.96, .04], [.04, .96], [.96, .96]];
  const force = document.createElement('style');
  force.textContent = '* { pointer-events: auto !important; } .tile-img a::after { display: none !important; }';
  document.head.appendChild(force);
  const clear = pts.every(([x, y]) => document.elementFromPoint(r.left + r.width * x, r.top + r.height * y) === img);
  force.remove();
  return { name: t.querySelector('h3').textContent.trim(), href: t.querySelector('a').getAttribute('href'),
           src: img.getAttribute('src'), alt: img.getAttribute('alt'), what: t.querySelector('p').textContent.trim(),
           loaded: img.complete && img.naturalWidth > 0, fit: getComputedStyle(img).objectFit,
           capBelow: c.top >= r.bottom - 1, clear, chart: t.classList.contains('tile-chart'),
           ratio: r.width / r.height, natural: img.naturalWidth / img.naturalHeight }; })"""

# Text that runs past its own box or the screen. overflow: hidden hides this from
# scrollWidth, so the text's own extent is measured.
CLIPPED = """() => {
  const out = [];
  for (const el of document.querySelectorAll('h1, h2, h3, .n, .btn, .deck, .now li, figcaption, .brand, .tabs a')) {
    if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
    const range = document.createRange();
    range.selectNodeContents(el);
    const text = range.getBoundingClientRect();
    if (text.right > innerWidth + 1 || text.left < -1) out.push('off screen: ' + el.textContent.trim().slice(0, 24));
    else if (getComputedStyle(el).display !== 'inline' && el.scrollWidth > el.clientWidth + 1)
      out.push('past its box: ' + el.textContent.trim().slice(0, 24));
  }
  return out;
}"""


def status(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""


def link_ok(base: str, href: str) -> tuple[bool, str]:
    path, _, anchor = (href or "").partition("#")
    code, body = status(base + path)
    return code == 200 and (not anchor or f'id="{anchor}"' in body), str(code)


def squash(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def open_home(browser, ctx_args: dict):
    ctx = browser.new_context(**ctx_args)
    page = ctx.new_page()
    errors, urls = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: urls.append(r.url))
    return ctx, page, errors, urls


def inside(inner: tuple, outer: tuple) -> bool:
    return inner[0] >= outer[0] and inner[1] >= outer[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def in_photo(part: list[float], crop: tuple) -> tuple:
    """A box in fractions of a file, as fractions of the photograph the file was cut from."""
    w, h = crop[2] - crop[0], crop[3] - crop[1]
    return (crop[0] + part[0] * w, crop[1] + part[1] * h, crop[0] + part[2] * w, crop[1] + part[3] * h)


def difference(source: Image.Image, crop: tuple, file: Image.Image) -> float:
    """Mean difference between a file and a crop of the photograph, at the file's size."""
    w, h = source.size
    cut = source.crop((round(crop[0] * w), round(crop[1] * h), round(crop[2] * w), round(crop[3] * h)))
    cut = cut.resize(file.size, Image.LANCZOS)
    return sum(ImageStat.Stat(ImageChops.difference(cut, file)).mean) / 3


def check_portrait_files(rep: Report) -> None:
    photo = ROOT / "assets" / "me.jpg"
    if not photo.exists():
        rep.not_run("portrait files", "assets/me.jpg is not there")
        return
    source = Image.open(photo).convert("RGB")
    rep.check("portrait: the whole face is inside the phone crop of the photograph", inside(FACE, PHONE_CROP),
              f"face {FACE}, crop {PHONE_CROP}")
    for name, crop in PORTRAIT_FILES.items():
        path = ROOT / "assets" / name
        if not path.exists():
            rep.check(f"portrait: assets/{name} exists", False)
            continue
        file = Image.open(path).convert("RGB")
        d = difference(source, crop, file)
        rep.check(f"portrait: assets/{name} is the crop of me.jpg this check expects", d < SAME_PICTURE, f"mean difference {d:.1f}")
    # Control: the same measure, with the crop box moved an eighth of the frame, must not match.
    shifted = tuple(v + 0.125 for v in PHONE_CROP)
    file = Image.open(ROOT / "assets" / "me-phone-400.webp").convert("RGB")
    d = difference(source, shifted, file)
    rep.check("control: a crop box moved an eighth of the frame does not match the phone file", d > 3 * SAME_PICTURE,
              f"mean difference {d:.1f}")
    small = max((ROOT / "assets" / n).stat().st_size for n in PORTRAIT_FILES if "phone" in n)
    large = min((ROOT / "assets" / n).stat().st_size for n in PORTRAIT_FILES if "phone" not in n)
    rep.check("portrait: every phone file is under half the size of the smallest desktop file", small * 2 < large,
              f"largest phone file {small} bytes, smallest desktop file {large} bytes")


def check_portrait(rep: Report, browser, base: str) -> None:
    wide = [(f"desktop {w}x{h}", {"viewport": {"width": w, "height": h}}, False) for w, h in WIDE]
    for label, args, phone in (*wide, ("phone", PHONE, True),
                               ("phone at 3x", {**PHONE, "device_scale_factor": 3}, True)):
        ctx, page, _, _ = open_home(browser, args)
        page.goto(base + "/", wait_until="networkidle")
        p = page.evaluate(PORTRAIT)
        crop = PORTRAIT_FILES.get(p["src"]) if p else None
        if not p or not p["loaded"] or crop is None:
            rep.check(f"Home, {label}: the portrait loads from one of its four files", False, str(p))
            ctx.close()
            continue
        rep.check(f"Home, {label}: the portrait is the {'phone' if phone else 'desktop'} file",
                  ("phone" in p["src"]) == phone, p["src"])
        shows = in_photo(p["shows"], crop)
        rep.check(f"Home, {label}: the whole face is in the frame",
                  p["fit"] == "cover" and p["centred"] and inside(FACE, shows) and p["inside"],
                  f"shows {tuple(round(v, 3) for v in shows)} of the photograph, face {FACE}, {p['width']}x{p['height']} px")
        # From 1280 wide. Below that the frame's least width for its height holds the portrait
        # to about half the column, so that the crop stays clear of the face: a choice, not a gap.
        if not phone and args["viewport"]["width"] >= 1280:
            share = p["width"] * p["height"] / p["column"]
            rep.check(f"Home, {label}: the portrait fills at least {FILLS:.0%} of the cobalt column", share >= FILLS,
                      f"{p['width']}x{p['height']} px, {share:.0%} of the column")
        if phone:
            rep.check(f"Home, {label}: the portrait is small, not a screen-tall block",
                      p["height"] <= 0.2 * p["vh"] and p["width"] <= 0.4 * p["vw"], f"{p['width']}x{p['height']} px on {p['vw']}x{p['vh']}")
        else:
            # Control for the measure above: on a wide screen the portrait IS a big block.
            rep.check(f"control, {label}: the portrait is large, so the phone measure can tell the two apart",
                      p["height"] > 0.2 * p["vh"], f"{p['width']}x{p['height']} px on {p['vw']}x{p['vh']}")
        ctx.close()


# The cover at the top of the page, before any scrolling: where the headline starts, and
# whether the line under it and each button is whole on the screen.
COVER = """() => {
  const h = document.querySelector('.cover h1'), deck = document.querySelector('.cover .deck');
  const btns = [...document.querySelectorAll('.cover .btn-row .btn')];
  if (!h || !deck || btns.length !== 3) return null;
  const text = document.createRange();
  text.selectNodeContents(h);
  const t = text.getBoundingClientRect(), head = document.querySelector('.site-header nav').getBoundingClientRect();
  const whole = e => { const r = e.getBoundingClientRect();
    return r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth && r.height > 0; };
  return { top: Math.round(t.top), underHeader: t.top >= head.bottom, scrolled: scrollY,
           whole: whole(deck) && btns.every(whole) && t.bottom <= innerHeight,
           buttonsEnd: Math.round(Math.max(...btns.map(b => b.getBoundingClientRect().bottom))),
           lines: Math.round(t.height / parseFloat(getComputedStyle(h).lineHeight)), vh: innerHeight }; }"""


def check_cover(rep: Report, browser, base: str) -> None:
    def cover_at(w: int, h: int, css: str = "") -> dict | None:
        ctx, page, _, _ = open_home(browser, {"viewport": {"width": w, "height": h}})
        page.goto(base + "/", wait_until="networkidle")
        page.evaluate("() => document.fonts.ready.then(() => true)")
        if css:
            page.add_style_tag(content=css)
        seen = page.evaluate(COVER)
        clipped = page.evaluate(CLIPPED)
        ctx.close()
        return seen and {**seen, "clipped": clipped}

    for w, h in dict.fromkeys((*LAPTOP, *WIDE)):
        c = cover_at(w, h)
        if c is None:
            rep.check(f"Home, {w}x{h}: a cover with a headline, a line under it and three buttons", False, "not found")
            continue
        rep.check(f"Home, {w}x{h}: the headline, the line under it and the three buttons show without scrolling",
                  c["whole"] and c["scrolled"] == 0 and c["underHeader"],
                  f"buttons end at {c['buttonsEnd']} of {c['vh']} px, headline from {c['top']} px")
        rep.check(f"Home, {w}x{h}: the headline starts in the top quarter of the screen",
                  c["top"] <= TOP_QUARTER * c["vh"], f"{c['top']} px of {c['vh']}, {c['lines']} lines")
        rep.check(f"Home, {w}x{h}: no type is clipped or off screen", not c["clipped"], "; ".join(c["clipped"][:3]))
        if (w, h) == LAPTOP[0]:
            rep.check(f"Home, {w}x{h}: the buttons end at least {BARS} px above the bottom, room for a browser's own bars",
                      c["buttonsEnd"] <= c["vh"] - BARS, f"buttons end at {c['buttonsEnd']} of {c['vh']} px")
    # Controls. On a screen too short for any layout to fit, the first measure says so. With
    # the headline pushed to the foot of the cover, as it was until 2026-12-07, the second does.
    short = cover_at(1366, 300)
    rep.check("control, 1366x300: on a screen too short to hold them, the buttons are reported as not showing",
              short is not None and not short["whole"], str(short and short["buttonsEnd"]))
    low = cover_at(*LAPTOP[0], css=".cover-main::before { flex-grow: 50 !important; }")
    rep.check("control: a headline pushed to the foot of the cover is reported as starting below the top quarter",
              low is not None and low["top"] > TOP_QUARTER * low["vh"], str(low and low["top"]))


def check_header(rep: Report, browser, base: str) -> None:
    for label, w, h in NARROW:
        ctx, page, errors, _ = open_home(browser, {"viewport": {"width": w, "height": h}, "is_mobile": True, "has_touch": True})
        page.goto(base + "/", wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        s = page.evaluate(HEADER)
        if s is None:
            rep.check(f"Home, {label} {w}px: a header with a Menu button, over a cover with a photo panel", False, "not found")
            ctx.close()
            continue
        rep.check(f"Home, {label} {w}px: the header shows the name and Menu, nothing else",
                  s["names"] == ["William Kim", "Menu"] and s["expanded"] == "false", str(s["names"]))
        rep.check(f"Home, {label} {w}px: the header is one row and nothing in it wraps or runs off screen",
                  s["oneRow"] and s["height"] <= 72 and not s["wraps"] and s["over"] <= 1,
                  f"height {s['height']}, wraps {s['wraps']}, {s['over']} px over")
        rep.check(f"Home, {label} {w}px: no link or button sits in the photo panel", s["photoControls"] == 0 and not s["inPhoto"],
                  str(s["inPhoto"]))
        page.click(".menu-btn")
        page.wait_for_timeout(150)
        o = page.evaluate(HEADER)
        want = ["Home", "Work", "Demos", "Lab", "About", "Contact", "Quick view", "Search", "Dark theme"]
        rep.check(f"Home, {label} {w}px: Menu opens the page links, Quick view, Search and the theme button",
                  o["expanded"] == "true" and o["names"][2:] == want, str(o["names"]))
        rep.check(f"Home, {label} {w}px: with the menu open, nothing wraps, runs off screen or sits in the photo panel",
                  not o["wraps"] and o["over"] <= 1 and not o["inPhoto"], f"wraps {o['wraps']}, in photo {o['inPhoto']}")
        # Search opens the palette, a dialog that owns Escape: the first Escape closes the
        # palette and leaves the menu as it was, the second closes the menu.
        page.click("#menu [data-palette-open]")
        page.wait_for_selector("dialog[open]", timeout=4000)
        page.keyboard.press("Escape")
        page.wait_for_timeout(250)
        d = page.evaluate(HEADER)
        rep.check(f"Home, {label} {w}px: with Search open, Escape closes Search and leaves the menu open",
                  page.locator("dialog[open]").count() == 0 and d["expanded"] == "true", f"menu expanded {d['expanded']}")
        # Focus is put on a link inside the menu first. Straight after a click on Menu the
        # button still has focus, and "focus returned" would pass with nothing returning it.
        page.focus('#menu a[href="/about"]')
        inside = page.evaluate("document.activeElement.getAttribute('href')")
        page.keyboard.press("Escape")
        page.wait_for_timeout(100)
        c = page.evaluate(HEADER)
        rep.check(f"Home, {label} {w}px: Escape from a link in the menu closes it and returns focus to Menu",
                  inside == "/about" and c["expanded"] == "false" and c["names"] == ["William Kim", "Menu"]
                  and "menu-btn" in c["focus"], f"focus was on {inside}, now on {c['focus']!r}")
        clipped = page.evaluate(CLIPPED)
        rep.check(f"Home, {label} {w}px: no type is clipped or off screen", not clipped, "; ".join(clipped[:3]))
        rep.check(f"Home, {label} {w}px: no console errors", not errors, str(errors[:3]))
        ctx.close()
    # Control: on a wide screen the links ARE in the header, so the scan above can see them.
    ctx, page, _, _ = open_home(browser, DESKTOP)
    page.goto(base + "/", wait_until="networkidle")
    s = page.evaluate(HEADER) or {"names": []}
    rep.check("control, desktop: the same scan finds the page links, Quick view and the theme button in the header",
              "Quick view" in s["names"] and "Work" in s["names"] and len(s["names"]) >= 9, str(s["names"]))
    ctx.close()
    # From 960 px the tools sit over the cobalt column in white. They must fit inside it at
    # every width down to the fold, or white type lands on the white cover.
    for w in (960, 1024, 1140, 1280, 1920):
        ctx, page, _, _ = open_home(browser, {"viewport": {"width": w, "height": 800}})
        page.goto(base + "/", wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        fit = page.evaluate("""() => { const r = e => e.getBoundingClientRect();
            const side = r(document.querySelector('.cover-side')), nav = r(document.querySelector('.site-header nav'));
            const tools = [...document.querySelectorAll('.site-header .tools > *')].map(r);
            const main = r(document.querySelector('.cover-main'));
            return { left: Math.round(Math.min(...tools.map(t => t.left)) - side.left),
                     right: Math.round(side.right - Math.max(...tools.map(t => t.right))),
                     nav: Math.round(main.right - nav.right), rows: new Set(tools.map(t => Math.round(t.top + t.height / 2))).size,
                     over: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""")
        rep.check(f"Home, {w}px: the header tools sit inside the cobalt column on one row, and the page links stay off it",
                  fit["left"] >= 8 and fit["right"] >= 8 and fit["nav"] >= 8 and fit["rows"] == 1 and fit["over"] <= 1, str(fit))
        ctx.close()


# Each number tile: how far its text is from its number, and how much of its height holds
# nothing. A tile lays the two out one under the other, or side by side in a band.
STAT_PROBE = """() => [...document.querySelectorAll('.tile-num')].map(t => {
  const n = t.querySelector('.n'), block = t.querySelector('div'), cs = getComputedStyle(t);
  const ink = document.createRange();
  ink.selectNodeContents(n);
  const a = ink.getBoundingClientRect(), b = block.querySelector('p').getBoundingClientRect();
  const box = t.getBoundingClientRect(), last = block.querySelector('a').getBoundingClientRect();
  const room = box.height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
  const beside = b.left >= a.right - 1;
  const used = beside ? Math.max(a.bottom, last.bottom) - Math.min(a.top, b.top) : last.bottom - a.top;
  return { n: n.textContent.replace(/[ \\n]+/g, ' ').trim(), beside, height: Math.round(box.height),
           apart: Math.round(beside ? b.left - a.right : b.top - a.bottom), unused: Math.round(room - used) }; })"""


def check_tiles(rep: Report, browser, base: str, label: str, ctx_args: dict, phone: bool) -> None:
    ctx, page, errors, urls = open_home(browser, ctx_args)
    page.goto(base + "/", wait_until="networkidle")
    section = page.locator("#work")
    if section.count() != 1:
        rep.check(f"Home, {label}: a work section", False, "no #work on Home")
        ctx.close()
        return
    rep.check(f"Home, {label}: the work tiles sit right below the cover", page.evaluate(
        "() => document.querySelector('.cover').nextElementSibling === document.getElementById('work')"))
    rep.check(f"Home, {label}: the section headline reads as picked", squash(section.locator("h2").first.inner_text()) == HEADLINE)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")       # the lazy pictures load
    page.wait_for_timeout(500)
    page.wait_for_load_state("networkidle")
    tiles = page.evaluate(TILE_PROBE)
    rep.check(f"Home, {label}: three picture tiles in order", [(t["name"], t["href"]) for t in tiles] == TILES,
              str([(t["name"], t["href"]) for t in tiles]))
    for t in tiles:
        rep.check(f"Home, {label}, {t['name']}: a local picture that loads, with alt text and what it is",
                  (t["src"] or "").startswith("/assets/home/") and t["src"].endswith(".webp") and t["loaded"]
                  and bool(t["alt"]) and bool(t["what"]), str({k: t[k] for k in ("src", "alt", "loaded")}))
        rep.check(f"Home, {label}, {t['name']}: the caption is below the picture and nothing covers the picture",
                  t["capBelow"] and t["clear"], f"caption below {t['capBelow']}, picture clear {t['clear']}")
        if t["chart"]:
            rep.check(f"Home, {label}, {t['name']}: the whole chart shows, nothing cropped",
                      t["fit"] == "contain" or abs(t["ratio"] - t["natural"]) < 0.02,
                      f"object-fit {t['fit']}, box {t['ratio']:.3f}, picture {t['natural']:.3f}")
    shot = json.loads((ROOT / "tools" / "data" / "home_shots.json").read_text(encoding="utf-8"))["forecast"]["ground"]
    ground = page.evaluate("getComputedStyle(document.querySelector('.tile-chart')).getPropertyValue('--ground').trim()")
    rep.check(f"Home, {label}: the chart tile's ground is the colour recorded behind the chart when it was shot",
              ground.lower() == shot.lower(), f"tile {ground}, shot record {shot}")
    if not phone:
        # Control: a caption card pulled up over the first picture, as the Quote Engine's
        # was until 2026-12-07, is seen by the same probe, on that tile and no other.
        card = page.add_style_tag(content=".tile-img:first-child .cap { margin-top: -90px; position: relative; "
                                          "width: 60%; background: #fff; }")
        over = [t["name"] for t in page.evaluate(TILE_PROBE) if not t["capBelow"] and not t["clear"]]
        card.evaluate("s => s.remove()")
        rep.check("control, desktop: the probe sees a caption card laid over a picture", over == ["3D Quote Engine"], str(over))
    stats = page.eval_on_selector_all(".tile-num", """ts => ts.map(t => ({ n: t.querySelector('.n').textContent.replace(/\\s+/g, ' ').trim(),
        href: t.querySelector('a').getAttribute('href'), small: t.querySelector('div p').textContent.trim(),
        shown: t.getBoundingClientRect().height > 0 }))""")
    rep.check(f"Home, {label}: three number tiles in order, each linking its case study",
              [(s["n"], s["href"]) for s in stats] == STATS and all(s["shown"] for s in stats), str(stats))
    royalty = next((s for s in stats if s["href"] == "/work/royalty"), None)
    text = page.evaluate("document.querySelector('main').innerText")
    rep.check(f"Home, {label}: the royalty number has no tilde, and the small text under it says about",
              bool(royalty) and "~" not in text and royalty["n"] == "30m to 10m" and "about 30 minutes to about 10" in royalty["small"],
              str(royalty))
    counts = {s: text.count(s) for s in ONCE}
    rep.check(f"Home, {label}: each stat appears once", all(c == 1 for c in counts.values()), str(counts))
    more = page.locator('#work a[href="/demos"]')
    rep.check(f"Home, {label}: the section ends with a See all demos link to /demos",
              more.count() == 1 and more.inner_text().strip() == "See all demos" and more.is_visible()
              and page.evaluate("() => { const a = document.querySelector('#work a[href=\"/demos\"]'); "
                                "return [...document.querySelectorAll('#work a')].pop() === a; }"))
    code = [u for u in urls if DEMO_CODE.search(u)]
    rep.check(f"Home, {label}: no demo code, model, 3D library or frame loads", code == [] and page.evaluate(
        "() => !document.querySelector('iframe, canvas, script[type=module], script[type=importmap]')"), str(code[:3]))
    rep.check(f"Home, {label}: no console errors", not errors, str(errors[:3]))
    ctx.close()


def check_tile_layout(rep: Report, browser, base: str) -> None:
    """The desktop layout at each width: captions under their pictures, each number with its
    text close by and no tile mostly empty, nothing clipped, nothing wider than the page."""
    for w, h in WIDE:
        ctx, page, _, _ = open_home(browser, {"viewport": {"width": w, "height": h}})
        page.goto(base + "/", wait_until="networkidle")
        page.evaluate("() => document.fonts.ready.then(() => true)")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(400)
        page.wait_for_load_state("networkidle")
        pictures = page.evaluate(TILE_PROBE)
        covered = [t["name"] for t in pictures if not (t["capBelow"] and t["clear"])]
        rep.check(f"Home, {w}px wide: every picture's caption is below it and nothing covers a picture",
                  len(pictures) == 3 and not covered, str(covered))
        stats = page.evaluate(STAT_PROBE)
        far = [f"{s['n']}: {s['apart']} px" for s in stats if s["apart"] > NEAR]
        rep.check(f"Home, {w}px wide: each number's text is within {NEAR} px of the number", len(stats) == 3 and not far,
                  "; ".join(far) or str([s["apart"] for s in stats]))
        empty = [f"{s['n']}: {s['unused']} of {s['height']} px" for s in stats if s["unused"] > UNUSED * s["height"]]
        rep.check(f"Home, {w}px wide: no number tile is more than {UNUSED:.0%} empty", len(stats) == 3 and not empty,
                  "; ".join(empty) or str([(s["unused"], s["height"]) for s in stats]))
        page.evaluate("window.scrollTo(0, document.getElementById('work').offsetTop)")
        clipped = page.evaluate(CLIPPED)
        over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        rep.check(f"Home, {w}px wide: no type in the tiles is clipped, and the page is no wider than the screen",
                  not clipped and over <= 1, "; ".join(clipped[:3]) or f"{over} px over")
        ctx.close()
    # Controls. The tile as it was until 2026-12-07, stretched to its row with the number at
    # the top and the text at the foot, fails the first measure. The same tall tile with the
    # text moved up under the number, which only moves the hole to the foot, fails the second.
    ctx, page, _, _ = open_home(browser, DESKTOP)
    page.goto(base + "/", wait_until="networkidle")
    tall = (".tile-num { min-height: 560px !important; flex-direction: column !important; justify-content: %s !important; }"
            " .tile-num div { flex: none !important; }")
    page.add_style_tag(content=tall % "space-between")
    old = page.evaluate(STAT_PROBE)
    rep.check("control: a tall number tile with its text at the foot is caught as far from its number",
              len(old) == 3 and all(s["apart"] > NEAR for s in old), str([(s["apart"], s["height"]) for s in old]))
    page.add_style_tag(content=tall % "flex-start")
    hole = page.evaluate(STAT_PROBE)
    rep.check("control: the same tall tile with its text under the number is caught as mostly empty",
              len(hole) == 3 and all(s["apart"] <= NEAR and s["unused"] > UNUSED * s["height"] for s in hole),
              str([(s["apart"], s["unused"], s["height"]) for s in hole]))
    ctx.close()


def check_links(rep: Report, base: str) -> None:
    for name, href in TILES + STATS + [("See all demos", "/demos")]:
        ok, code = link_ok(base, href)
        rep.check(f"Home link {name}: answers 200 at {href}", ok, code)


def check_now(rep: Report, browser, base: str) -> None:
    page = browser.new_page()
    page.goto(base + "/", wait_until="domcontentloaded")
    items = page.eval_on_selector_all(".now li", """ls => ls.map(l => [l.querySelector('strong').textContent.trim(),
        l.querySelector('span:last-child').textContent.trim()])""")
    rep.check("Home, Now: CPA exams, the One Website Project and what shipped, nothing else",
              [tuple(i) for i in items] == NOW, str(items))
    for url, where in ONE_WEBSITE.items():
        page.goto(base + url, wait_until="domcontentloaded")
        el = page.locator(where).first
        text = re.sub(r"\s+", " ", el.text_content() if el.count() else "")
        rep.check(f"{url}: the One Website Project is in progress, with ongoing improvements through 2027",
                  ONGOING in text.lower() and "One Website Project" in text, text[:120])
    page.goto(base + "/about", wait_until="domcontentloaded")
    rep.check("/about: the VP of Accounting selected William to lead the team's automation work",
              SELECTED in re.sub(r"\s+", " ", page.locator("main").text_content()))
    page.close()


def static_text(url: str) -> str:
    """What the file itself says: visible text plus title, alt, aria-label and description."""
    parser = TextOf()
    parser.feed(page_file(url).read_text(encoding="utf-8"))
    return squash(" ".join(parser.parts))


def check_role(rep: Report, browser, base: str) -> None:
    page = browser.new_page()
    page.goto(base + "/", wait_until="domcontentloaded")
    head = page.evaluate(HEAD_TAGS)
    for tag in ("title", "description", "ogTitle", "ogDescription"):
        rep.check(f"Home {tag}: says CRM Developer", "CRM Developer" in head[tag], head[tag][:90])
    deck = page.locator(".cover .deck")
    said = squash(deck.first.text_content()) if deck.count() else "no deck"
    rep.check("Home cover: the line under the headline opens with the current role, and puts the books in the past",
              said.startswith("CRM Developer in IT at Ortho Molecular Products.") and "I closed the books" in said, said[:90])
    pages = site_pages()
    stale = []
    for url in pages:
        page.goto(base + url, wait_until="domcontentloaded")
        for tag, value in page.evaluate(HEAD_TAGS).items():
            if "Staff Accountant" in value and "CRM Developer" not in value:
                stale.append(f"{url} {tag}")
    rep.check(f"all {len(pages)} pages: no title, description or Open Graph tag gives Staff Accountant as the role",
              len(pages) >= 11 and not stale, str(stale))

    page.goto(base + "/about", wait_until="domcontentloaded")
    about = squash(page.locator("main").text_content())
    rep.check("/about: CRM Developer now, Staff Accountant from March 2026 to November 2026",
              "I am a CRM Developer" in about and BEFORE in about and "am a Staff Accountant" not in about, about[:120])
    when = page.eval_on_selector_all(".timeline li", """ls => ls.map(l => [l.querySelector('.when').textContent.trim(),
        l.querySelector('strong').textContent.trim()])""")
    rep.check("/about timeline: the CRM Developer role starts Nov 2026, the Staff Accountant role ends then",
              ["Nov 2026", "CRM Developer, IT, Ortho Molecular Products"] in when
              and any(w == "Mar to Nov 2026" and t.startswith("Staff Accountant") for w, t in when), str(when))

    page.goto(base + "/work", wait_until="domcontentloaded")
    ortho = squash(page.locator("#ortho").text_content())
    rep.check("/work: both roles with their dates", all(x in ortho for x in (ROLE, ROLE_SINCE, BEFORE))
              and "to present" not in ortho.replace(ROLE_SINCE, ""), ortho[:160])
    items = page.eval_on_selector_all("#ortho .crm > li", """ls => ls.map(l => [l.querySelector('h3')?.textContent.trim(),
        l.querySelector('.crm-kind')?.textContent.trim()])""")
    rep.check("/work: the CRM Developer section has the two briefed items and their status",
              [tuple(i) for i in items] == CRM_ITEMS, str(items))
    rep.check("/work: the CRM section comes before the Staff Accountant projects", page.evaluate(
        """() => { const c = document.querySelector('#ortho .crm'), ix = document.querySelector('#ortho .ix');
        return !!c && !!ix && !!(c.compareDocumentPosition(ix) & Node.DOCUMENT_POSITION_FOLLOWING); }"""))

    page.goto(base + "/quick", wait_until="domcontentloaded")
    status_line = squash(page.locator(".status").first.text_content())
    quick = squash(page.locator("main").text_content())
    rep.check("/quick: the status line opens with the current title", status_line.startswith(ROLE + "."), status_line[:80])
    rep.check("/quick: both CRM items and both role dates", all(name in quick for name, _ in CRM_ITEMS)
              and ROLE_SINCE in quick and BEFORE in quick, quick[:120])

    page.goto(base + "/", wait_until="networkidle")
    page.keyboard.press("Control+k")
    page.wait_for_selector("dialog.palette[open]")
    page.keyboard.type("crm developer")
    urls = page.eval_on_selector_all("dialog.palette [role=option]", "os => os.map(o => o.dataset.url)")
    rep.check("command palette: searching the current title finds Work and About", {"/work", "/about"} <= set(urls), str(urls))
    page.close()


def check_no_quantum(rep: Report, browser, base: str) -> None:
    lab = static_text("/lab")
    rep.check("control: the pattern sees the quantum and Grover material in the Lab, where it stays",
              len(QUANTUM.findall(lab)) >= 5 and all(f'id="{i}"' in page_file("/lab").read_text(encoding="utf-8")
                                                     for i in ("grover", "quantum", "pqc", "mosca")))
    found = QUANTUM.findall(static_text("/"))
    rep.check("Home, the file: no quantum or Grover material", not found, str(found[:4]))
    ctx, page, _, _ = open_home(browser, DESKTOP)
    page.goto(base + "/", wait_until="networkidle")
    page.evaluate("window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' })")
    page.wait_for_timeout(600)
    shown = page.evaluate("""() => [document.body.innerText, ...[...document.querySelectorAll('[aria-label], [alt], [title]')]
        .map(e => [e.getAttribute('aria-label'), e.getAttribute('alt'), e.getAttribute('title')].join(' '))].join(' ')""")
    found = QUANTUM.findall(shown)
    rep.check("Home, rendered: no quantum or Grover material", len(shown) > 500 and not found, str(found[:4]))
    lab_links = page.eval_on_selector_all('a[href^="/lab"]', "as => as.map(a => a.getAttribute('href'))")
    rep.check("Home still links to the Lab", "/lab" in lab_links, str(lab_links))
    ctx.close()


def check_contact_line(rep: Report, browser, base: str) -> None:
    page = browser.new_page()
    page.goto(base + "/contact", wait_until="domcontentloaded")
    lead = squash(page.locator("main .page-head p").first.text_content())
    rep.check("/contact: the opening line reads as briefed", lead.startswith(TALK), lead[:100])
    rep.check("/contact: the description reads as briefed", TALK in page.evaluate(HEAD_TAGS)["description"])
    main = squash(page.locator("main").text_content())
    reach = page.eval_on_selector_all(".contact-list a", "as => as.map(a => a.getAttribute('href'))")
    rep.check("/contact: no Open to chips, and the four contact links are still there",
              page.locator(".open-to, .chips").count() == 0 and "Open to:" not in main and len(reach) == 4
              and any(h.startswith("mailto:") for h in reach) and "/resume.pdf" in reach
              and any("linkedin.com" in h for h in reach) and any("github.com" in h for h in reach), str(reach))
    page.goto(base + "/about", wait_until="domcontentloaded")
    about = squash(page.locator("main").text_content())
    rep.check("/about: says Barrington, Illinois, and nothing about relocating",
              "Barrington, Illinois." in about and not re.search(r"relocat", about, re.I))
    page.goto(base + "/", wait_until="domcontentloaded")
    block = page.locator("main .signoff")
    rep.check("Home: the sign-off reads as briefed and links to Contact",
              block.count() == 1 and TALK in squash(block.first.text_content())
              and block.locator('a[href="/contact"]').count() == 1)
    page.close()
    pages = site_pages()
    old = [u for u in pages if OLD_TALK.lower() in static_text(u).lower()]
    rep.check(f"all {len(pages)} pages: the old Contact line is gone", len(pages) >= 11 and not old, str(old))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rep = Report("Home: the cover, the portrait, the phone menu, the work tiles, Now, and the role")
    check_portrait_files(rep)
    base, server = serve()
    try:
        check_links(rep, base)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            check_portrait(rep, browser, base)
            check_cover(rep, browser, base)
            check_header(rep, browser, base)
            check_tiles(rep, browser, base, "desktop", DESKTOP, phone=False)
            check_tile_layout(rep, browser, base)
            check_tiles(rep, browser, base, "phone", PHONE, phone=True)
            check_now(rep, browser, base)
            check_role(rep, browser, base)
            check_no_quantum(rep, browser, base)
            check_contact_line(rep, browser, base)
            browser.close()
    finally:
        server.shutdown()
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
