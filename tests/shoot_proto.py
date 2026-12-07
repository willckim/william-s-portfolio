"""Screenshot the three homepage prototypes: desktop and phone, light and dark.

    py tests/shoot_proto.py            twelve full-page PNGs in tests/shots/proto/ (git-ignored),
                                       and index.html beside them: all of them on one page

Prototype B is shot after its first problem is picked and the build has landed, plus one
desktop shot of how it looks before anything is picked.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sitekit import ROOT, serve  # noqa: E402

OUT = ROOT / "tests" / "shots" / "proto"
VIEWS = (("desktop", 1440, 900, 1), ("phone", 390, 844, 2))
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]


NAMES = {"a": "A. Showreel", "b": "B. What's broken?", "c": "C. Bold editorial"}


def sheet() -> None:
    """One local page with every shot, so the three can be compared side by side."""
    rows = []
    for key, name in NAMES.items():
        shots = "".join(f'<figure><a href="{key}-{view}-{scheme}.png"><img src="{key}-{view}-{scheme}.png" class="{view}" alt="{name}, {view}, {scheme}"></a>'
                        f"<figcaption>{view}, {scheme}</figcaption></figure>"
                        for view in ("desktop", "phone") for scheme in ("light", "dark"))
        if key == "b":
            shots += ('<figure><a href="b-desktop-light-before-pick.png"><img src="b-desktop-light-before-pick.png" class="desktop" '
                      'alt="B before a problem is picked"></a><figcaption>desktop, light, before a pick</figcaption></figure>')
        rows.append(f"<h2>{name}</h2><div class=row>{shots}</div>")
    page = ("<!doctype html><meta charset=utf-8><title>Homepage prototypes</title><style>body{font:16px system-ui;margin:24px}"
            ".row{display:flex;gap:16px;align-items:flex-start;overflow-x:auto}figure{margin:0;flex:none}img{display:block;border:1px solid #999}"
            "img.desktop{width:560px}img.phone{width:220px}figcaption{margin-top:6px}</style><h1>Homepage prototypes</h1>"
            "<p>Click a shot for full size. Live drafts: /_proto/a, /_proto/b, /_proto/c on a local server.</p>" + "".join(rows))
    (OUT / "index.html").write_text(page, encoding="utf-8", newline=chr(10))


def main() -> int:
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    base, server = serve()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=GPU)
            for key in ("a", "b", "c"):
                for view, w, h, scale in VIEWS:
                    for scheme in ("light", "dark"):
                        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale, color_scheme=scheme)
                        page.goto(f"{base}/_proto/{key}", wait_until="networkidle")
                        page.evaluate("() => document.fonts.ready")
                        if key == "b":
                            if view == "desktop" and scheme == "light":
                                page.screenshot(path=str(OUT / "b-desktop-light-before-pick.png"), full_page=True)
                            page.locator("label:has(#p-concur)").click()
                            page.wait_for_timeout(2600)
                        if key == "a":
                            page.click("[data-go=quote]")        # back to the first cut, a second in, then hold it there
                            page.wait_for_timeout(1300)
                            page.click("[data-hold]")
                        for img in page.locator("img[loading=lazy]").all():
                            img.scroll_into_view_if_needed()
                        page.evaluate("() => window.scrollTo(0, 0)")
                        page.wait_for_timeout(500)
                        path = OUT / f"{key}-{view}-{scheme}.png"
                        page.screenshot(path=str(path), full_page=True)
                        print(path.relative_to(ROOT).as_posix())
                        page.close()
            browser.close()
    finally:
        server.shutdown()
    sheet()
    print((OUT / "index.html").relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main())
