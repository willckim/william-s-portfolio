"""The motion layer, and the promises that keep it safe for a recruiter.

1. /quick: no script in the file, and it reads in full with JavaScript switched off.
2. Every page with the site header links to /quick.
3. Reduced motion: no Lenis and no motion layer. With motion allowed, both are on
   (the control, so the reduced-motion case cannot pass by the layer never loading).
4. The CDN down: every page still renders its content with no page errors.
5. Home: the headline is real text and the largest paint, shown at once, with no
   intro over it and nothing animating it.
6. Work: hover and keyboard previews on desktop, drawn thumbnails on touch, none under
   reduced motion. Case studies: diagrams draw in with every label readable throughout,
   and leave no inline style behind. Titles reveal with their text intact.
7. Keyboard: every link and button on Home reachable in page order, focus rings
   everywhere, the cursor hidden while tabbing (with a control that it shows for the
   mouse). Focus reaching an About section before its reveal finishes the reveal.
8. Polish: the view transition runs (none under reduced motion), the fallback overlay
   wipes and never leaves a page covered, magnetic buttons, About and Lab reveals.
9. Teardown: reduced motion switched on mid-session reverts everything cleanly, and a
   touch on a hybrid laptop hides the custom cursor.

Home's preloader, particle hero and scroll story were retired on 2026-12-06 (direction
C). The rows that graded them (intro once per session, particle shapes, chapter
scrubbing, rendering paused off screen) went with them, since their subject is gone.

Every guard is run on a case where it must pass as well as where it must fail.

    py tests/check_motion.py
"""

from __future__ import annotations

import re
import sys

from playwright.sync_api import sync_playwright

from sitekit import ROOT, Report, serve, site_pages

HEADERLESS = {"/quick", "/copilot-guardrail-card"}   # /quick has its own; the card is a printable sheet


def page_file(url: str):
    if url == "/":
        return ROOT / "index.html"
    p = ROOT / (url.lstrip("/") + ".html")
    return p if p.exists() else ROOT / url.lstrip("/") / "index.html"


def quick(rep: Report, browser, base: str) -> None:
    html = page_file("/quick").read_text(encoding="utf-8")
    rep.check("/quick: no <script> anywhere in the file", "<script" not in html.lower())
    ctx = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 800})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(base + "/quick", wait_until="load")
    heads = page.eval_on_selector_all("main h2", "e => e.map(x => x.textContent.trim())")
    rep.check("/quick, JavaScript off: summary, Ortho, projects, credentials, contact",
              heads == ["At Ortho", "Projects", "Credentials", "Contact"], f"{heads}")
    cases = page.eval_on_selector_all("main .items h3 a", "e => e.map(x => x.getAttribute('href'))")
    rep.check("/quick, JavaScript off: all five Staff Accountant items link their case studies",
              sorted(cases) == sorted({"/work/concur", "/work/royalty", "/work/fast-close",
                                            "/work/time-tracker", "/work/consolidation"}), f"{cases}")
    rep.check("/quick, JavaScript off: the résumé link is there", page.locator("a[href='/resume.pdf']").count() > 0)
    nums = page.eval_on_selector_all(".proof .num", "e => e.map(x => x.textContent)")
    # The brief of 2026-12-06: "30m to 10m", no tilde. Copied from the brief, not from Home.
    rep.check("/quick: the three numbers, as on Home's tiles", nums == ["12h to 10m", "95–97%", "30m to 10m"],
              f"{nums}")
    rep.check("/quick: no console errors", not errors, "; ".join(errors[:3]))
    ctx.close()


def without_quick(pages: dict[str, str]) -> list[str]:
    """Pages whose header has no link to /quick."""
    out = []
    for url, html in pages.items():
        head = re.search(r"<header\b.*?</header>", html, re.S)
        if not head or 'href="/quick"' not in head.group(0):
            out.append(url)
    return out


def header_links(rep: Report) -> None:
    pages = {u: page_file(u).read_text(encoding="utf-8") for u in site_pages() if u not in HEADERLESS}
    missing = without_quick(pages)
    rep.check(f"all {len(pages)} pages with the site header link to Quick view", len(pages) >= 11 and not missing,
              f"missing on {missing}")
    # Control: the same scan, on a copy of Home with the link removed, must report it.
    stripped = pages["/"].replace('href="/quick"', 'href="/"')
    rep.check("control: the scan reports a header without the link", without_quick({"/": stripped}) == ["/"])


def reduced(rep: Report, browser, base: str) -> None:
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(reduced_motion=motion, viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.goto(base + "/about", wait_until="networkidle")
        state = page.evaluate("""() => ({ lenis: document.documentElement.classList.contains('lenis'),
            motion: !!(window.__motion && window.__motion.on), gsap: !!window.gsap })""")
        if motion == "reduce":
            rep.check("reduced motion: Lenis and the motion layer are off",
                      state["gsap"] and not state["lenis"] and not state["motion"], f"{state}")
        else:
            rep.check("control, motion allowed: Lenis and the motion layer are on",
                      state["lenis"] and state["motion"], f"{state}")
        ctx.close()


def cdn_down(rep: Report, browser, base: str) -> None:
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.route(re.compile(r"https://cdn\.jsdelivr\.net/.*"), lambda r: r.abort())
    for url in ("/", "/work", "/work/concur", "/lab", "/about"):
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + url, wait_until="load")
        page.wait_for_timeout(2600)
        visible = page.evaluate("""() => { const h = document.querySelector('main h1');
            const s = h && getComputedStyle(h); return !!h && s.visibility === 'visible' && +s.opacity === 1
            && h.getBoundingClientRect().height > 0; }""")
        rep.check(f"CDN down, {url}: the headline shows and no page errors", visible and not errors,
                  "; ".join(errors[:2]))
        page.close()
    ctx.close()


def home(rep: Report, browser, base: str) -> None:
    """Home's headline is the largest paint and is simply there: no intro covers it, no
    reveal hides it first, with motion allowed or reduced, and with the CDN stalled."""
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(reduced_motion=motion, viewport={"width": 1280, "height": 800})
        # A stalled CDN: no jsDelivr request is ever answered. The headline must not wait for it.
        held: list = []
        ctx.route(re.compile(r"https://cdn\.jsdelivr\.net/.*"), lambda r: held.append(r))
        ctx.add_init_script("""new PerformanceObserver(l => { for (const e of l.getEntries())
            window.__lcp = { tag: e.element && e.element.tagName, text: e.element && e.element.textContent.trim().slice(0, 30), at: e.startTime }; })
            .observe({ type: 'largest-contentful-paint', buffered: true });""")
        page = ctx.new_page()
        page.goto(base + "/", wait_until="commit")       # deferred scripts hold DOMContentLoaded for good
        page.wait_for_function("window.__lcp !== undefined", timeout=8000)
        page.wait_for_timeout(600)
        s = page.evaluate("""() => { const h = document.querySelector('.cover h1'); if (!h) return null;
            const c = getComputedStyle(h);
            return { lcp: window.__lcp, shown: c.visibility === 'visible' && +c.opacity === 1 && !h.getAttribute('style'),
                     split: h.children.length, covered: (() => { const r = h.getBoundingClientRect();
                       const top = document.elementFromPoint(r.left + Math.min(r.width, innerWidth) / 2, r.top + r.height / 2);
                       return top === h || h.contains(top) ? null : (top && (top.id || top.className || top.tagName)); })() }; }""")
        if s is None:
            rep.check(f"Home ({motion}): a cover with a headline", False, "no .cover h1")
            ctx.close()
            continue
        rep.check(f"Home ({motion}), CDN stalled: the largest paint is the headline or the portrait, within 1.5 s",
                  bool(s["lcp"]) and s["lcp"]["tag"] in ("H1", "IMG") and s["lcp"]["at"] < 1500, f"{s['lcp']}")
        rep.check(f"Home ({motion}), CDN stalled: the headline is plain text, shown at once, with nothing painted over it",
                  s["shown"] and s["split"] == 0 and s["covered"] is None, f"{s}")
        ctx.close()


INKED = """sel => { const c = document.querySelector(sel); if (!c || !c.width) return 0;
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0;
    for (let i = 3; i < d.length; i += 4) if (d[i] > 0) n++; return n / (d.length / 4); }"""


def work(rep: Report, browser, base: str) -> None:
    slugs = ["concur", "royalty", "fast-close", "time-tracker", "consolidation"]
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(reduced_motion=motion, viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/work", wait_until="networkidle")
        if motion == "no-preference":
            rows = page.eval_on_selector_all(".ix-row", """e => e.map(r => [r.dataset.preview,
                r.querySelector('.ix-link').getAttribute('href')])""")
            rep.check("/work: five Ortho names, each linking its case study, each with a preview",
                      rows == [[s, f"/work/{s}"] for s in slugs]
                      and page.evaluate("window.__previews.names").__len__() == 5, f"{rows}")
            for s in slugs:
                name = page.locator(f'.ix-row[data-preview="{s}"] .ix-name')
                name.scroll_into_view_if_needed()
                b = name.bounding_box()
                page.mouse.move(b["x"] + 40, b["y"] + b["height"] / 2)
                page.mouse.move(b["x"] + 90, b["y"] + b["height"] / 2)
                page.wait_for_timeout(500)
                on = page.evaluate("document.querySelector('.ix-preview.on') !== null")
                ink = page.evaluate(INKED, ".ix-preview canvas")
                rep.check(f"desktop hover on {s}: its live preview shows and draws", on and ink > 0.005
                          and page.evaluate("window.__previews.active()") == s, f"ink {ink:.3f}")
            page.mouse.move(5, 5)
            page.wait_for_timeout(400)
            rep.check("moving off the names hides the preview",
                      page.evaluate("document.querySelector('.ix-preview.on') === null"))
            page.focus('.ix-row[data-preview="royalty"] .ix-link')
            page.keyboard.press("Shift+Tab")
            page.keyboard.press("Tab")
            page.wait_for_timeout(300)
            rep.check("keyboard focus on a name shows its preview too",
                      page.evaluate("window.__previews.active()") == "royalty")
            rep.check("desktop: the inline thumbnails stay hidden",
                      page.evaluate("[...document.querySelectorAll('.ix-thumb')].every(c => !c.offsetParent)"))
        else:
            name = page.locator('.ix-row[data-preview="concur"] .ix-name')
            b = name.bounding_box()
            page.mouse.move(b["x"] + 40, b["y"] + 20)
            page.mouse.move(b["x"] + 90, b["y"] + 20)
            page.wait_for_timeout(400)
            rep.check("reduced motion: no preview follows the cursor",
                      page.evaluate("document.querySelector('.ix-preview.on') === null"))
        rep.check(f"/work ({motion}): no page errors", not errors, "; ".join(errors[:2]))
        ctx.close()

    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(base + "/work", wait_until="networkidle")
    thumbs = []
    for s in slugs:
        page.locator(f'.ix-row[data-preview="{s}"] .ix-thumb').scroll_into_view_if_needed()
        page.wait_for_timeout(350)
        thumbs.append(page.evaluate(INKED, f'.ix-row[data-preview="{s}"] .ix-thumb'))
    rep.check("touch: every row shows its preview inline as a drawn thumbnail",
              all(t > 0.005 for t in thumbs), " ".join(f"{t:.3f}" for t in thumbs))
    ctx.close()


def case_studies(rep: Report, browser, base: str) -> None:
    TEXT = """() => [...document.querySelectorAll('svg.diagram text')].every(t => +getComputedStyle(t).opacity === 1)"""
    STYLED = """() => [...document.querySelectorAll('svg.diagram *')].filter(e => e.getAttribute('style')).length"""
    for motion in ("no-preference", "reduce"):
        ctx = browser.new_context(reduced_motion=motion, viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.goto(base + "/work/concur", wait_until="networkidle")
        heads = page.eval_on_selector_all(".ledger > aside h2", "e => e.map(h => h.textContent)")
        if motion == "reduce":
            rep.check("reduced motion: the diagram is fully drawn from the start, nothing styled over it",
                      page.evaluate(STYLED) == 0 and page.evaluate(TEXT))
            ctx.close()
            continue
        before = page.evaluate("""() => { const b = document.querySelector('svg.diagram .dg-box');
            return getComputedStyle(b).strokeDashoffset; }""")
        page.evaluate("document.querySelector('svg.diagram').scrollIntoView({ block: 'center', behavior: 'instant' })")
        page.wait_for_timeout(350)
        mid_text = page.evaluate(TEXT)
        mid = page.evaluate("""() => [...document.querySelectorAll('svg.diagram .dg-box, svg.diagram .dg-arrow')]
            .some(e => parseFloat(getComputedStyle(e).strokeDashoffset) > 0)""")
        rep.check("the diagram draws itself in as it arrives (strokes mid-trace)", mid and before != "0px",
                  f"offset before arriving {before}")
        rep.check("mid-draw, every label in the diagram is fully readable", mid_text)
        page.wait_for_timeout(2500)
        rep.check("once drawn, the diagram is back to its stylesheet: no leftover inline styles",
                  page.evaluate(STYLED) == 0)
        page.evaluate("window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' })")
        page.wait_for_timeout(1500)
        after = page.eval_on_selector_all(".ledger > aside h2", """e => e.map(h => [h.textContent,
            getComputedStyle(h).visibility === 'visible', h.querySelectorAll('.t-line').length])""")
        rep.check("section titles revealed, with their text intact and the split undone",
                  [a[0] for a in after] == heads and all(a[1] and a[2] == 0 for a in after), f"{after}")
        ctx.close()


FOCUS = """() => { const e = document.activeElement, s = getComputedStyle(e);
    let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) o *= +getComputedStyle(n).opacity;
    return { href: e.getAttribute('href'), text: (e.textContent || '').trim().slice(0, 40), opacity: o,
             inMain: !!e.closest('main'), last: !!e.closest('.signoff') && e.matches('.reach a:last-child'),
             ring: [e, e.closest('.tile-img')].some(x => { if (!x) return false; const c = getComputedStyle(x);
               return c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) >= 2; }) }; }"""
CURSOR = """() => { const c = document.querySelector('.cursor'); return c ? +getComputedStyle(c).opacity : null; }"""


def keyboard(rep: Report, browser, base: str) -> None:
    """Tab through Home from the top: every link and button in the page is reachable, in
    page order, each stop shows a focus ring (on the tile, where a tile is the link), and
    the custom cursor gets out of the way."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(base + "/", wait_until="networkidle")
    page.mouse.move(700, 450)          # a mouse user, who then reaches for the keyboard
    page.mouse.move(720, 460)
    page.wait_for_timeout(400)
    before = page.evaluate(CURSOR)
    seen, cursor = [], []
    for _ in range(40):
        page.keyboard.press("Tab")
        page.wait_for_timeout(120)
        f = page.evaluate(FOCUS)
        seen.append(f)
        cursor.append(page.evaluate(CURSOR))
        if f["last"]:
            break
    stops = [f["href"] or f["text"] for f in seen if f["inMain"]]
    # The page's own order, top to bottom, as direction C lays it out.
    want = ["/work", "/resume.pdf", "Take the tour", "/work/quote-engine", "/work/concur", "/work/concur#results-h",
            "/work/apartment-studio", "/lab#construction", "/work/royalty", "/demos", "/contact",
            "https://www.linkedin.com/in/william-c-kim/", "https://github.com/willckim"]
    rep.check("keyboard: Tab reaches every link and button on Home, in page order",
              stops == want and seen[-1]["last"], f"{stops}")
    faint = [f["text"] or f["href"] for f in seen if f["opacity"] < 1]
    rep.check("keyboard: whatever takes focus is fully shown, not left mid-reveal", bool(seen) and not faint,
              f"faint: {faint[:4]}")
    # Focus that lands before its section has scrolled into view (no scroll at all): the
    # section must still finish revealing, not freeze at the opacity it started from.
    page.goto(base + "/about", wait_until="networkidle")     # fresh: the lower sections not revealed yet
    SECTION = "document.querySelector('.certs').closest('.ledger')"
    fresh = page.evaluate(f"+getComputedStyle({SECTION}).opacity")
    page.evaluate("document.querySelector('.certs a').focus({ preventScroll: true })")
    page.wait_for_timeout(300)
    card = page.evaluate(f"+getComputedStyle({SECTION}).opacity")
    rep.check("focus reaching a section before its reveal finishes the reveal", fresh < 1 and card == 1,
              f"opacity {fresh} before focus, {card} after")
    no_ring = [f["text"] or f["href"] for f in seen if not f["ring"]]
    rep.check(f"keyboard: all {len(seen)} stops show a 2px focus ring", bool(seen) and not no_ring,
              f"without: {no_ring[:4]}")
    rep.check("control: the custom cursor shows for the mouse", before is not None and before > 0,
              f"opacity {before}")
    rep.check("keyboard: the custom cursor hides while tabbing, so it never covers focus",
              before is not None and all(c == 0 for c in cursor), f"opacities {sorted(set(map(str, cursor)))}")
    ctx.close()


INLINE = """() => [...document.querySelectorAll('main .page-head, main .page-head *, main .ledger, main .ledger *')]
    .map((e, i) => [i, e.getAttribute('style') || '']).filter(r => /opacity|transform|visibility/.test(r[1]))"""


def teardown(rep: Report, browser, base: str) -> None:
    """Reduced motion switched on mid-session tears the motion layer down completely:
    focus arriving afterwards must not replay a reveal the switch has already undone.
    And a touch on a hybrid laptop (fine pointer present) hides the custom cursor.

    Seen failing against the code before its fix (2026-09-27), when Home had a scroll
    story: its scrub tween threw mid-revert, which aborted the teardown and left Lenis,
    the cursor and the hero copy at opacity 0. The story is gone (2026-12-06), so the
    revert is graded on About, whose sections still reveal: nothing there may be left
    styled, and focus afterwards must not bring a reveal back."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/", wait_until="networkidle")
    page.mouse.move(700, 450)
    page.mouse.move(720, 460)
    page.wait_for_timeout(300)
    shown = page.evaluate(CURSOR)
    page.evaluate("""window.dispatchEvent(new PointerEvent('pointerdown',
        { pointerType: 'touch', clientX: 300, clientY: 300, bubbles: true }))""")
    page.wait_for_timeout(100)
    touched = page.evaluate(CURSOR)
    rep.check("hybrid laptop: a touch hides the custom cursor (shown for the mouse first)",
              shown is not None and shown > 0 and touched == 0, f"opacity {shown} then {touched}")

    page.goto(base + "/about", wait_until="networkidle")     # fresh: sections still waiting to reveal
    waiting = page.evaluate(INLINE)
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_timeout(400)
    off = page.evaluate("!window.__motion.on && !document.querySelector('.cursor')")
    before = page.evaluate(INLINE)
    rep.check("control: before the switch, sections were waiting with inline motion styles, and the switch clears them",
              len(waiting) > 0 and before == [], f"{len(waiting)} styled before the switch, {len(before)} after")
    for sel in (".certs a", ".certs li:last-child a"):
        page.evaluate(f"document.querySelector('{sel}').focus({{ preventScroll: true }})")
        page.wait_for_timeout(250)
    after = page.evaluate(INLINE)
    rep.check("reduced motion switched on mid-session: the motion layer and cursor are gone", off)
    rep.check("after that switch, focus replays no reveal (no inline motion styles come back)",
              off and after == before and not errors, f"{len(before)} styled before focus, {len(after)} after, errors {errors[:2]}")
    ctx.close()


def view_transitions(rep: Report, chrome, base: str) -> None:
    """Page transitions: a native view transition where supported, none under reduced motion.

    Graded in installed Chrome, the browser visitors run, as check_tour is. Playwright's
    bundled Chromium 145 dropped this transition on 11 of 30 runs (the new page revealed
    within about 80 ms of the swap and arrived with no viewTransition), where Chrome 153
    dropped 0 of 70, headed and headless. Bare two-page HTML never dropped it in 145, so
    it is a race in that build, not something the site does wrong."""
    if chrome is None:
        rep.not_run("page change runs the ledger-line view transition", "Chrome is not installed")
        rep.not_run("reduced motion: pages change with no transition", "Chrome is not installed")
        return
    for motion in ("no-preference", "reduce"):
        ctx = chrome.new_context(reduced_motion=motion, viewport={"width": 1280, "height": 800})
        ctx.add_init_script("addEventListener('pagereveal', e => { window.__vt = !!e.viewTransition; });")
        page = ctx.new_page()
        page.goto(base + "/about", wait_until="networkidle")
        with page.expect_navigation():
            page.click('#nav a[href="/work"]')
        page.wait_for_load_state("networkidle")
        vt = page.evaluate("window.__vt")
        if motion == "reduce":
            rep.check("reduced motion: pages change with no transition", vt is False and page.url.endswith("/work"))
        else:
            rep.check("page change runs the ledger-line view transition", vt is True and page.url.endswith("/work"),
                      f"viewTransition {vt}, Chrome {chrome.version}")
        ctx.close()


def polish(rep: Report, browser, base: str) -> None:
    # The fallback overlay, for browsers without cross-document view transitions.
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    ctx.add_init_script("window.__noViewTransitions = true;")
    page = ctx.new_page()
    page.goto(base + "/about", wait_until="networkidle")
    # Every clip the overlay passes through is kept in session storage, which outlives the page.
    page.evaluate("""() => { const w = document.querySelector('.page-wipe');
        new MutationObserver(() => { const k = JSON.parse(sessionStorage.getItem('wipe') || '[]');
            k.push(w.style.clipPath); sessionStorage.setItem('wipe', JSON.stringify(k)); }).observe(w, { attributes: true }); }""")
    with page.expect_navigation():
        page.click('#nav a[href="/lab"]')
    page.wait_for_load_state("load")
    clips = page.evaluate("JSON.parse(sessionStorage.getItem('wipe') || '[]')")
    covered = [float(c.split()[1].rstrip("%")) for c in clips if c.startswith("inset(")]
    rep.check("fallback: the overlay wipes across, left to right, before the next page loads",
              page.url.endswith("/lab") and len(covered) > 3 and covered == sorted(covered, reverse=True)
              and covered[-1] < 1, f"{len(covered)} frames, right inset {covered[:1]} to {covered[-1:]}")
    page.go_back()
    page.wait_for_load_state("load")
    left = page.evaluate("(() => { const w = document.querySelector('.page-wipe'); return w ? getComputedStyle(w).visibility : 'none'; })()")
    rep.check("fallback: back to a page, it is not left covered", left in ("hidden", "none"), left)
    ctx.close()

    # In-page links glide there and take keyboard focus with them, as a native jump would.
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.goto(base + "/lab", wait_until="networkidle")
    page.focus('.jump a[href="#pqc"]')
    page.keyboard.press("Enter")
    page.wait_for_timeout(1800)
    state = page.evaluate("""() => ({ top: Math.round(document.getElementById('pqc').getBoundingClientRect().top),
        hash: location.hash, inside: document.getElementById('pqc').contains(document.activeElement),
        shown: +getComputedStyle(document.getElementById('pqc')).opacity })""")
    page.keyboard.press("Tab")
    next_in = page.evaluate("document.getElementById('pqc').contains(document.activeElement)")
    rep.check("an in-page link scrolls to its target and the next Tab continues from there",
              0 <= state["top"] <= 100 and state["hash"] == "#pqc" and state["shown"] == 1 and next_in,
              f"{state}, next Tab inside {next_in}")
    ctx.close()

    # Magnetic primary buttons, and the reveals on About and Lab.
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.goto(base + "/", wait_until="networkidle")
    b = page.locator(".cover .btn.primary").bounding_box()
    page.mouse.move(b["x"] + b["width"] - 4, b["y"] + b["height"] - 4)
    page.mouse.move(b["x"] + b["width"] - 2, b["y"] + b["height"] - 2)
    page.wait_for_timeout(500)
    pulled = page.evaluate("gsap.getProperty(document.querySelector('.cover .btn.primary'), 'x')")
    page.mouse.move(5, 5)
    page.wait_for_timeout(1200)
    back = page.evaluate("gsap.getProperty(document.querySelector('.cover .btn.primary'), 'x')")
    rep.check("the primary button leans toward the pointer and springs back", pulled > 3 and abs(back) < 0.5,
              f"x {pulled:.1f} then {back:.1f}")
    for path, sel in (("/about", "main .ledger"), ("/lab", "main .lab-panel")):
        page.goto(base + path, wait_until="networkidle")
        waiting = page.evaluate(f"[...document.querySelectorAll('{sel}')].filter(s => +getComputedStyle(s).opacity < 1).length")
        focusable = page.evaluate(f"""[...document.querySelectorAll('{sel}')].every(s => getComputedStyle(s).visibility === 'visible')""")
        page.evaluate("window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' })")
        page.wait_for_timeout(1400)
        page.evaluate("window.scrollTo({ top: 0, behavior: 'instant' })")
        page.wait_for_timeout(300)
        settled = page.evaluate(f"""[...document.querySelectorAll('{sel}')].every(s => +getComputedStyle(s).opacity === 1
            && !s.style.transform && !s.style.filter)""")
        rep.check(f"{path}: sections fade in as they arrive, stay focusable meanwhile, and settle clean",
                  waiting > 0 and focusable and settled, f"{waiting} waiting at load")
    ctx.close()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rep = Report("Motion layer")
    header_links(rep)
    base, server = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            quick(rep, browser, base)
            home(rep, browser, base)
            work(rep, browser, base)
            case_studies(rep, browser, base)
            keyboard(rep, browser, base)
            try:
                chrome = p.chromium.launch(channel="chrome")
            except Exception:  # noqa: BLE001 - reported as NOT RUN
                chrome = None
            view_transitions(rep, chrome, base)
            if chrome:
                chrome.close()
            polish(rep, browser, base)
            teardown(rep, browser, base)
            reduced(rep, browser, base)
            cdn_down(rep, browser, base)
            browser.close()
    finally:
        server.shutdown()
    return rep.finish()


if __name__ == "__main__":
    sys.exit(main())
