"""Home's Try it yourself section and Now block, and the One Website Project wording site-wide.

    py tests/check_home.py

Try it yourself: right below the proof strip, three cards in the brief's order, each
with a local still image, what it is, what to try, and a link that answers 200, then a
See all demos link to /demos. Home loads no demo code for it: nothing from demos/, no
3D model or environment file, no jsPDF, no frame. The hero's own three.js is not demo
code and is not judged here.

Now: exactly the three lines of the brief. One Website Project: every place it is
described says it is in progress, with ongoing improvements through 2027 (the old
launch date is a copy rule in check_copy). About says the VP of Accounting selected
William to lead the team's automation work.

Every expected value here is copied from the brief of 2026-10-20, not read off the pages.

Role (brief of 2026-12-06): CRM Developer, IT, November 2026 to present, and before that
Staff Accountant, March 2026 to November 2026. Graded where the brief names it: Home's
title, description, Open Graph tags and hero, About, Work (with its two CRM items),
/quick and the command palette. Home carries no quantum or Grover material (the Lab
still does, which is also the control that the pattern can see it), and the Contact
line reads as briefed on Contact and on Home. These values are copied from that brief.
What this does NOT grade: whether the brief's facts are true. The résumé is the only
second source, and it is a PDF this check does not read.
"""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

from check_copy import TextOf, page_file
from sitekit import Report, serve, site_pages

CARDS = [("Construction Forecast", "/lab#construction"), ("3D Quote Engine", "/work/quote-engine"),
         ("Apartment Walkthrough Studio", "/work/apartment-studio")]
NOW = [("CPA exams", "January 2027"),
       ("One Website Project", "In progress, with ongoing improvements through 2027"),
       ("Recently shipped", "3D Quote Engine and Apartment Walkthrough Studio, both live on this site.")]
ONGOING = "in progress, with ongoing improvements through 2027"
# Where the One Website Project is described, and the element that describes it there.
ONE_WEBSITE = {"/": ".now", "/about": "main", "/work": '.ix-row[data-preview="consolidation"]',
               "/work/consolidation": "main", "/quick": 'li:has(a[href="/work/consolidation"])'}
SELECTED = "the VP of Accounting selected me to lead the team's automation work"
DEMO_CODE = re.compile(r"/demos/|\.(?:glb|gltf|hdr|ktx2|exr)(?:\?|$)|jspdf|quote-builder", re.I)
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
PHONE = {"viewport": {"width": 390, "height": 844}, "is_mobile": True, "has_touch": True}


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


def open_home(browser, ctx_args: dict):
    ctx = browser.new_context(**ctx_args)
    ctx.add_init_script("try { sessionStorage.setItem('wk.intro', '1') } catch (e) {}")
    page = ctx.new_page()
    errors, urls = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: urls.append(r.url))
    return ctx, page, errors, urls


def check_try(rep: Report, browser, base: str, label: str, ctx_args: dict) -> None:
    ctx, page, errors, urls = open_home(browser, ctx_args)
    page.goto(base + "/", wait_until="networkidle")
    section = page.locator("#try")
    if section.count() != 1:
        rep.check(f"Home, {label}: a Try it yourself section", False, "no #try on Home")
        ctx.close()
        return
    rep.check(f"Home, {label}: the section sits right below the proof strip", page.evaluate(
        "() => document.getElementById('facts').nextElementSibling === document.getElementById('try')"))
    rep.check(f"Home, {label}: titled Try it yourself", section.locator("h2").first.inner_text().strip() == "Try it yourself")
    section.scroll_into_view_if_needed()
    page.wait_for_timeout(600)
    page.wait_for_load_state("networkidle")
    cards = page.eval_on_selector_all("#try .demo-card", """cs => cs.map(c => ({
        name: c.querySelector('h3')?.textContent.trim(), img: c.querySelector('img')?.getAttribute('src'),
        alt: c.querySelector('img')?.getAttribute('alt'), what: c.querySelector('.what')?.textContent.trim(),
        tryline: c.querySelector('.try')?.textContent.trim(), href: c.querySelector('a.btn')?.getAttribute('href'),
        shown: c.getBoundingClientRect().height > 0 }))""")
    rep.check(f"Home, {label}: three cards in order", [(c["name"], c["href"]) for c in cards] == CARDS, str(cards))
    for c in cards:
        rep.check(f"Home, {label}, card {c['name']}: a local still image with alt text, what it is, what to try",
                  (c["img"] or "").startswith("/assets/") and c["img"].endswith(".webp") and bool(c["alt"])
                  and bool(c["what"]) and (c["tryline"] or "").startswith("Try:") and c["shown"], str(c))
    images = sorted(u.replace(base, "") for u in urls if u.endswith(".webp"))
    rep.check(f"Home, {label}: the three card images load from this site",
              images == sorted(c["img"] for c in cards), str(images))
    more = page.locator('#try a[href="/demos"]')
    rep.check(f"Home, {label}: ends with a See all demos link to /demos",
              more.count() == 1 and more.inner_text().strip() == "See all demos" and more.is_visible()
              and page.evaluate("() => { const a = document.querySelector('#try a[href=\"/demos\"]'); "
                                "return [...document.querySelectorAll('#try a')].pop() === a; }"))
    code = [u for u in urls if DEMO_CODE.search(u)]
    rep.check(f"Home, {label}: no demo code, model or frame loads", code == [] and page.evaluate(
        "() => !document.querySelector('iframe')"), str(code[:3]))
    rep.check(f"Home, {label}: no console errors", not errors, str(errors[:3]))
    ctx.close()


def check_links(rep: Report, base: str) -> None:
    for name, href in CARDS + [("See all demos", "/demos")]:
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


def squash(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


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
    first = page.locator(".hero .status span").first
    rep.check("Home hero: the first status line is the current title",
              first.count() == 1 and squash(first.text_content()) == ROLE, squash(first.text_content()) if first.count() else "no status line")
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
    scene = (page_file("/").parent / "assets" / "hero" / "scene.js").read_text(encoding="utf-8")
    rep.check("Home, the hero scene: no Grover stage", not re.search(r"grover", scene, re.I))
    ctx, page, _, _ = open_home(browser, {"viewport": {"width": 1280, "height": 900}})
    page.goto(base + "/", wait_until="networkidle")
    page.evaluate("window.scrollTo({ top: document.body.scrollHeight, behavior: 'instant' })")
    page.wait_for_timeout(600)
    shown = page.evaluate("""() => [document.body.innerText, ...[...document.querySelectorAll('[aria-label], [alt], [title]')]
        .map(e => [e.getAttribute('aria-label'), e.getAttribute('alt'), e.getAttribute('title')].join(' '))].join(' ')""")
    found = QUANTUM.findall(shown)
    rep.check("Home, rendered: no quantum or Grover material", len(shown) > 500 and not found, str(found[:4]))
    lab_links = page.eval_on_selector_all('main a[href^="/lab"]', "as => as.map(a => a.getAttribute('href'))")
    rep.check("Home still links to the Lab", "/lab" in lab_links, str(lab_links))
    ctx.close()


def check_contact_line(rep: Report, browser, base: str) -> None:
    page = browser.new_page()
    page.goto(base + "/contact", wait_until="domcontentloaded")
    lead = squash(page.locator("main .page-head p").first.text_content())
    rep.check("/contact: the opening line reads as briefed", lead.startswith(TALK), lead[:100])
    rep.check("/contact: the description reads as briefed", TALK in page.evaluate(HEAD_TAGS)["description"])
    page.goto(base + "/", wait_until="domcontentloaded")
    card = page.locator('main a[href="/contact"]').filter(has_text="Happy to talk")
    rep.check("Home: the Contact entry reads as briefed", card.count() >= 1 and TALK in squash(card.first.text_content()))
    page.close()
    pages = site_pages()
    old = [u for u in pages if OLD_TALK.lower() in static_text(u).lower()]
    rep.check(f"all {len(pages)} pages: the old Contact line is gone", len(pages) >= 11 and not old, str(old))


def main() -> int:
    rep = Report("Home: Try it yourself, Now, the One Website Project, the role, and no quantum on Home")
    base, server = serve()
    try:
        check_links(rep, base)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            check_try(rep, browser, base, "desktop", {"viewport": {"width": 1280, "height": 900}})
            check_try(rep, browser, base, "phone", PHONE)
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
