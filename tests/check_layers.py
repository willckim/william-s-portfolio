"""No fixed or sticky layer covers page content once a visitor has scrolled to the end.

Every page, both themes, at phone and desktop width, with motion allowed: scroll to
the bottom, then hit-test a grid of points across the viewport. A point fails when
the topmost thing painted there belongs to a fixed or sticky element other than the
page's own header, and a piece of content (text, a link, a control, an image) lies
underneath it. Hit testing follows real paint order, so a layer behind the content
passes, and one on top of it does not.

Pointer events are forced on for the probe only: an overlay with pointer-events: none
still covers what is under it, and would otherwise be invisible to the hit test.

Control, so a pass means the probe could see: an injected fixed band over the content
must be caught. Home is also probed just past its cover, with the phone menu open
where there is one: the open menu is part of the header and must be the only overlap.

Home's sticky stage and scroll story were retired on 2026-12-06 (direction C), and the
control that put the old stage's rule back went with them: there is no stage to break.

    py tests/check_layers.py
"""

from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

from sitekit import Report, serve, site_pages

SIZES = {"phone": {"width": 390, "height": 844}, "desktop": {"width": 1336, "height": 768}}
STEP = 16   # px between probe points

PROBE = """(step) => {
  const desc = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') +
    (typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\\s+/).join('.') : '');
  const pos = e => getComputedStyle(e).position;
  const isHeader = e => e.tagName === 'HEADER' && !e.parentElement.closest('main, article, section, aside');
  const layerOf = e => {
    for (let n = e; n && n !== document.body; n = n.parentElement)
      if (/^(fixed|sticky)$/.test(pos(n))) return isHeader(n) ? null : n;
    return null;
  };
  const opaque = (e, stop) => {
    for (let n = e; n; n = n.parentElement) {
      if (parseFloat(getComputedStyle(n).opacity) === 0) return false;
      if (n === stop) break;
    }
    return true;
  };
  const CONTENT = 'a, button, input, select, textarea, img, svg, canvas, video, h1, h2, h3, h4, h5, h6, ' +
                  'p, li, dt, dd, td, th, label, figcaption, blockquote, pre';
  const force = document.createElement('style');
  force.textContent = '*, *::before, *::after { pointer-events: auto !important; }';
  document.head.appendChild(force);
  const hits = {}, seen = new Set();
  let points = 0, onContent = 0;
  try {
    for (let y = step / 2; y < innerHeight; y += step) {
      for (let x = step / 2; x < innerWidth; x += step) {
        const stack = document.elementsFromPoint(x, y);
        if (!stack.length) continue;
        points++;
        const top = stack[0], layer = layerOf(top);
        if (stack.some(e => e.matches(CONTENT) && !layerOf(e))) onContent++;
        if (!layer || !opaque(top, layer)) continue;
        const under = stack.find(e => !layer.contains(e) && !e.contains(layer) && e.matches(CONTENT));
        if (!under) continue;
        const key = desc(layer);
        hits[key] = hits[key] || { points: 0, covers: [] };
        hits[key].points++;
        const c = desc(under);
        if (!seen.has(key + c) && hits[key].covers.length < 4) { seen.add(key + c); hits[key].covers.push(c); }
      }
    }
  } finally {
    force.remove();
  }
  return { points, onContent, hits };
}"""

BAND = """() => {
  const b = document.createElement('div');
  b.id = 'probe-band';
  b.style.cssText = 'position:fixed;left:0;right:0;top:0;height:45vh;z-index:10;pointer-events:none;' +
                    'background:linear-gradient(90deg,#1b4d3a,#1a2640)';
  document.body.appendChild(b);
}"""

BOTTOM = "document.documentElement.scrollHeight - innerHeight"
# Home, just past the cover: the cover's bottom edge at the top of the screen, where the
# work tiles begin.
PAST_COVER = "Math.min(document.querySelector('.cover').getBoundingClientRect().bottom + scrollY, " + BOTTOM + ")"


def to_bottom(page, target: str = BOTTOM) -> tuple[int, int]:
    """Scroll to the target and wait until it stays there (Lenis and late layout settle)."""
    last = -1
    for _ in range(30):
        page.evaluate(f"window.scrollTo(0, {target})")
        page.wait_for_timeout(250)
        y = page.evaluate("Math.round(scrollY)")
        if y == last:
            break
        last = y
    page.wait_for_timeout(400)
    return page.evaluate(f"[Math.round(scrollY), Math.round({target})]")


def settle(page, url: str) -> None:
    page.wait_for_load_state("networkidle")
    page.evaluate("() => document.fonts.ready")


def grade(rep: Report, name: str, page, expect_clear: bool, want: str = "", target: str = BOTTOM) -> None:
    y, end = to_bottom(page, target)
    if abs(y - end) > 1:
        rep.check(f"{name}: reached the scroll position", False, f"scrollY {y} of {end}")
        return
    r = page.evaluate(PROBE, STEP)
    if not r["onContent"]:
        rep.not_run(name, f"no content under any of {r['points']} probe points")
        return
    detail = "; ".join(f"{k} covers {', '.join(v['covers'])} at {v['points']} points" for k, v in r["hits"].items())
    if expect_clear:
        rep.check(name, not r["hits"], detail or f"{r['onContent']} of {r['points']} points on content, none covered")
    else:
        rep.check(name, any(want in k for k in r["hits"]), detail or "nothing caught")


def main() -> int:
    rep = Report("Layers at the bottom of every page")
    base, server = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for size, vp in SIZES.items():
                for scheme in ("light", "dark"):
                    ctx = browser.new_context(viewport=vp, color_scheme=scheme, reduced_motion="no-preference",
                                              is_mobile=size == "phone", has_touch=size == "phone")
                    for url in site_pages():
                        page = ctx.new_page()
                        page.goto(base + url, wait_until="load")
                        settle(page, url)
                        # /quick, /copilot and the card theme by media query alone, with no attribute.
                        resolved = page.evaluate("document.documentElement.getAttribute('data-theme-resolved')")
                        if resolved not in (None, scheme):
                            rep.check(f"{size} {scheme} {url}: theme applied", False, f"resolved {resolved}")
                        else:
                            grade(rep, f"{size} {scheme} {url}: only the header overlaps content", page, True)
                            if url == "/":
                                grade(rep, f"{size} {scheme} /, just past the cover: only the header overlaps content",
                                      page, True, target=PAST_COVER)
                                if size == "phone":
                                    page.click(".menu-btn")
                                    grade(rep, f"{size} {scheme} /, just past the cover, menu open: only the header "
                                          "overlaps content", page, True, target=PAST_COVER)
                        page.close()
                    ctx.close()

            # Controls: the probe must catch a layer over the content, pointer-events or not.
            for size, vp in SIZES.items():
                ctx = browser.new_context(viewport=vp, color_scheme="dark", reduced_motion="no-preference",
                                          is_mobile=size == "phone", has_touch=size == "phone")
                page = ctx.new_page()
                page.goto(base + "/about", wait_until="load")
                settle(page, "/about")
                page.evaluate(BAND)
                grade(rep, f"control, {size} /about: an injected fixed band (pointer-events: none) is caught",
                      page, False, "div#probe-band")
                page.goto(base + "/", wait_until="load")
                settle(page, "/")
                page.evaluate(BAND)
                grade(rep, f"control, {size} /, just past the cover: an injected fixed band is caught",
                      page, False, "div#probe-band", target=PAST_COVER)
                ctx.close()
            browser.close()
    finally:
        server.shutdown()
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
