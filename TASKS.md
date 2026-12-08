# williamckim.com: tasks

Upgrade from a portfolio people read to one they use. Static HTML, no build step,
deployed on Vercel with clean URLs. Not deployed: this file, `tools/`, `tests/`,
`TOUR_ENGINE.md`.

## Sources of truth
- `resume.pdf` (November 2026 master, in the repo since 2026-12-06): every claim on the site.
  The CRM Developer facts on Work, About and /quick are worded from the brief of 2026-12-06,
  which is narrower than the résumé on purpose: no problems inside the company's systems.
- `willckim/quantum-finance` at 4fd2323: QAOA, Monte Carlo, forecaster, Grover values
  (`tools/extract_qf.py` runs the seeded scripts and parses their output)
- `quantum-finance/04_security/pqc_readiness` at 5345b40: Mosca inputs
  (`tools/extract_pqc.py`) and published results (graded by `tests/check_mosca.py`)
- `forecasting-engine` (private, never pushed) at the commit in `tools/data/construction.json`:
  Construction Forecast data, scenario model and Excel workbook (`tools/extract_construction.py`,
  refuses a dirty tree, FORECAST_DIR overrides ~/OneDrive/forecasting-engine). The page shows the
  commit hash and "Source is private for now", never a repo link.
- `willckim/tour-engine` at 7eefca5: vendored with the recorder disabled
  (cloned at ~/OneDrive/tour-engine for check_tour's recorder control; TOUR_ENGINE_SRC overrides)

## Regenerate
- `py tools/sitegen.py` rewrites the header on every page, the five case studies,
  the Lab's quantum and construction regions, `assets/lab/pqc-data.js`,
  `assets/lab/construction-data.js` and `sitemap.xml`
- `--check` fails if any committed page differs from what it would write

## Commits, in order
- [x] 1. Content and date corrections
- [x] 2. Case study pages
- [x] 3. Lab page and Mosca calculator
- [x] 4. Tour Engine integration
- [x] 5. Grover visualizer
- [x] 6. Command palette
- [x] 7. Dark mode
- [x] 8. Polish and performance
- [x] 9. Construction Forecast panel (Lab, between Tour Engine and Post-Quantum Readiness)
  - [x] extractor, generator, scenario engine port, panel, palette entry, /quick via Products row
  - [x] tests/check_construction.py: browser vs engine Python for every preset and two custom mixes,
        five mutants, keyboard, text alternatives, reduced motion, no network, download, dirty-tree refusal
  - [x] check_copy: "Prairie Ridge Builders" always followed by "(fictional)"
  - [x] full check suite and Lighthouse /lab 95+ (99/100/100/100 on 2026-10-04)
  - [x] check_mosca preset selector scoped to #m-presets (it matched the new panel's presets)
  - [x] check_pages fetches FRED with a script user agent (FRED drops cookieless browser agents)
- [x] 10. Forecast your own data (second tab in the same panel)
  - [x] assets/lab/autocast.js: parser and a port of the engine's src/autoforecast.py, nothing uploaded
  - [x] tests/check_autocast.py: three FRED samples and five synthetic fixtures against the engine's Python,
        parser formats, one bad file per error message, drop and choose with no network request, CSV download,
        keyboard tabs, live regions, deterministic race test, seven mutants
  - [x] check_tour: a card counts as shown only when visible (Firefox 15/20 false failures before), runs guarded
- [ ] 11. Final gates, then push the site (the forecasting engine stays private, no remote)

## Checks (all in tests/, Python Playwright; `npm --prefix tests install` for axe and Lighthouse)
- [x] check_copy: no em dashes, semicolons or stale CPA date in visible copy
- [x] check_case_studies: template, word counts, accessible theme-aware diagrams
- [x] check_mosca: presets match the published report, three mutants caught
- [x] check_tour: tour completes at desktop and phone width, recorder off (with control)
- [x] check_grover: optimal iteration within 1% of theory, two mutants caught
- [x] check_palette: opens, filters, navigates, traps focus, covers every page
- [x] check_themes: axe WCAG 2.1 AA on every page in both themes, token contrast, toggle
- [x] check_pages: zero console errors on every page
- [x] check_layers: at the bottom of every page, both themes, phone and desktop, no fixed or
      sticky layer but the header covers content (control: an injected band), and on phones
      the same with the header menu open
- [x] lighthouse: 95+ in all four categories, mobile, on Home, Work, a case study, Lab
- [x] check_pages links: tour-engine link removed (repo stays private). linkedin.com
      excluded, as it answers 999 to every signed-out request.
- [x] check_history_scan: tools/scan_history.py opens xlsx, docx, zip, pdf and gzip before
      searching history (the old byte search missed every one), with its own controls.
      Needles live in a local file outside the repo, `.history-scan-allow` lists what is intended.

## 3D demos (2026-10-19)
- [x] tools/build_demos.py: rebuilds Quote Engine (/demos/quote-engine/) and Apartment Studio
      (/demos/lakeview/) from their private repos, refuses a dirty repo or a failing test, scans the
      build (personal info, secrets, local paths, webhook URLs, source maps), pins tools/data/demos.json
- [x] check_demos: pin matches demos/ and the clean source HEAD, build-script guards both ways, both
      demos load at their clean URLs on desktop and phone, Credits and licenses panel works
- [x] /work/quote-engine and /work/apartment-studio from the case template (tools/productgen.py), with a
      poster and "Launch the demo": nothing from demos/ loads before the click (assets/demo-launch.js).
      Quote Engine via its 2-line snippet in demo mode, studio in a frame at low quality on phones
- [x] Products rows, palette, /quick, sitemap. No GitHub link or private repo name for either
- [x] Lighthouse 95+ mobile on /work, /work/quote-engine, /work/apartment-studio
- [x] Demos tab (teal) between Work and Lab, /demos "Try it yourself": six static cards, no demo code on
      the page (tools/demo_cards.py renders the Lab previews). In the palette, /quick and the tour (step 7)
- [x] Work: Products tab shows without JavaScript, /work#products and same-page links open it
- [x] check_demos_page: cards, links, no demo code, menu on every page (desktop and phone), Work tabs, paths

## Home and One Website Project (2026-10-20)
- [x] One Website Project: "in progress, with ongoing improvements through 2027" on Home, About, Work,
      /work/consolidation and /quick. check_copy bans "Dec 31, 2026" and "December 31, 2026"
- [x] Home: "Try it yourself" below the proof strip (Construction Forecast, Quote Engine, Apartment Studio,
      static images, See all demos). Now block: CPA January 2027, One Website, Recently shipped
- [x] About: the VP of Accounting selected William to lead the team's automation work (restored)
- [x] check_home: the section, its links, no demo code on Home (mutant with a demo frame caught), Now,
      the One Website wording. Lighthouse gate for Home raised to 95 Performance
- [x] apartment-walkthrough-studio: private GitHub repo. Its 6 unpublished commits that carried a personal
      or work email were re-authored to noreply before the first push (trees unchanged). Pin moved to 3b2b8dd

## Role change and redesign (2026-12-06)
- [x] Step 1, facts, on main by itself. CRM Developer, IT, November 2026 to present. Staff Accountant ·
      Technical Solutions & Financial Systems, March 2026 to November 2026. Updated: Home title, description,
      Open Graph, hero and story, About (profile, timeline, skills), Work (CRM Developer section with the
      Trade Show Lead Import Tool and the Rep Offboarding Flow, then the Staff Accountant projects), /quick
      (quickgen reads both roles from Work), the palette keywords, the tour's first card, both Copilot guide
      bylines. The footer and the palette carried no title.
- [x] Contact line: "Happy to talk about CRM, financial systems, and applied AI work." on Contact and Home
- [x] Quantum and Grover material off Home: the Lab chapter and the hero scene's Grover bars are gone
      (six story cards, six stages), the Lab entry on Home names the forecast and the Tour Engine. All of
      it stays in the Lab, on Demos and in the palette.
- [x] resume.pdf replaced with the November 2026 version
- [x] check_home: the role where the brief names it, no quantum on Home (the Lab is the control), the
      Contact line. check_copy: two rules for the retired wordings. Both seen failing on the old pages first.
- [x] Quote Engine demo re-pinned at 312ad0b (was b9b1fb4, the source had moved on 2026-10-25 and check_demos
      had one failing row). The source's default config now turns a lead gate on, which would have put a
      contact form in front of the price here. tools/build_demos.py removes that one key for this site
      (Demo.unset, recorded in the pin as host_settings), so the demo still prices and downloads its PDF at
      once and sends nothing. The build's delete step now clears OneDrive's read-only folder attribute, which
      had left demos/quote-engine.old and .new behind. check_demos: the gate, the install and a narrower
      "sends nothing" row (the demo may load its own PDF writer), each seen failing first. Posters not re-shot.
- [x] Step 2, branch `redesign`: three homepage prototypes at /_proto/a, /_proto/b, /_proto/c (noindex, not in
      the sitemap, nav or palette, left out of the site-wide checks by sitekit). Each file opens with its
      design plan. A Showreel: magenta, Big Shoulders Display and Geist. B What's broken?: hazard yellow,
      Bricolage Grotesque and Instrument Sans, a CSS 3D build per problem. C Bold editorial: cobalt, Fraunces
      and Hanken Grotesk, photo slot (no assets/me.jpg yet). Fonts are OFL subsets in assets/fonts/proto/.
  - [x] tools/reel.py: three loops in assets/reel/ (WebM, MP4, stills), each 1.5 MB or less, from the pinned
        demos and the Lab. The forecast cut is shot in dark so white type reads over it.
  - [x] tests/check_proto.py (seen failing before the files existed) and tests/shoot_proto.py: twelve shots
        plus index.html in tests/shots/proto/ (git-ignored)
  - [x] Owner picked C (2026-12-06), with nine fixes. The three prototypes, the reel loops, the prototype
        fonts and their two scripts are removed from the tree (all still in history).
- [x] Step 3, branch `redesign`: C across the site. Cobalt #1D3CFF as solid blocks, Fraunces 900 for display,
      Hanken Grotesk for text, no gradients, shadows or rounded cards. Token names kept, so the data colours
      still drive charts, pills and diagrams.
  - [x] Home: the cover (headline, deck, three buttons, portrait on cobalt), six work tiles (three stills,
        three numbers, each number once), the sign-off with Now. No intro, no three.js, no scroll story.
        Home's words are about half of what they were.
  - [x] 1. Portrait from assets/me.jpg: 4 by 5 at 640 and 960 for the cobalt column, and a square head and
        shoulders crop at 240 and 400 for phones, where it sits small beside its caption. check_home grades
        the crops against the source pixels and the face box on screen.
  - [x] 2. Phones (below 960 px): the nav, Quick view, Search and the theme button sit behind a Menu button.
        The header is the name and Menu on one row, and nothing of it is inside the photo panel.
  - [x] 3. Phone tiles: caption below the picture, so each picture shows whole.
        On wide screens the apartment and the forecast also keep the caption below (the panel cut into
        the building). Only the Quote Engine tile carries its caption over the picture.
  - [x] 4. Stills re-shot by tools/home_shots.py into assets/home/: the apartment without the editing panel,
        the forecast as the chart alone with no cut text (its ground colour is in tools/data/home_shots.json
        and check_home compares the tile's ground to it). The two 3D cards on /demos use the same stills.
  - [x] 5. "30m to 10m", with "about" in the small text under it. No tilde anywhere on Home.
  - [x] 6. Contact: the "Open to" chips are gone and the four contact links stay. About: "Barrington, Illinois."
        The cut left a stray closing tag that pushed Contact's sections off the page column: check_pages now
        counts container tags on every page and grades each section's left edge (both seen failing first).
  - [x] 7. Quote Engine lead gate stays off (Demo.unset, as before).
  - [x] 8. The demo's invented contractor is in "Exampleville, IL 00000", not Barrington. tools/build_demos.py
        sets that one value at build time (Demo.put, recorded in the pin as host_settings) and refuses if
        anything else in the file changes. The private source repo keeps its own sample address and was not
        touched. check_demos: the published address, no built file naming Barrington (with a control), and
        the build setting's three cases, all seen failing first.
  - [x] 9. Work, Demos, Lab, About and Contact in C's palette and type, facts unchanged. The Lab card
        pictures were re-shot (tools/demo_cards.py). The Copilot guide and its card keep their own layout and
        fonts but take the new colours and favicon, since their tokens say they mirror the main site.
  - [x] Tour: step 1 points at the cover headline, step 2 at the "12h to 10m" tile and quotes it exactly.
        Still eight steps across five pages. On phones the tour opens Menu to reach a hidden link.
  - Check rows removed because their subject is gone: check_motion's intro, preloader, particle-shape and
    chapter-scrub rows and "hero started", check_layers' old sticky-stage control, check_tour's preloader
    rows, check_pages' import map and hero3d scans, and all of check_proto. Replaced by: check_home (cover,
    portrait, phone menu, tiles, stats), check_motion home() (the headline or portrait is the largest paint
    within 1.5 s with the CDN stalled, Tab reaches all 13 stops in order).
  - [x] Owner looked at the four Home screenshots (2026-12-07): "Looks good", with four fixes on Home, below.
  - [x] Fix 1, number tiles: the text sits right under the number and no tile is stretched. On wide screens
        the Quote Engine tile stands beside "12h to 10m" and "95 to 97%" stacked to its height, the apartment
        and the forecast sit side by side, and "30m to 10m" is a band with its text beside it. Page order is
        unchanged, so phones and the keyboard meet the tiles in the same order as before.
  - [x] Fix 2, Quote Engine picture: re-shot with the pergola set 20 ft by 16 ft and the camera wheeled in
        nine notches from the demo's Isometric view (tools/home_shots.py). It fills about 61% of the width,
        up from about 45%, whole. Every picture now has its caption under it at every width, so nothing is
        laid over a picture anywhere (this replaces the caption card noted under item 3 above).
  - [x] Fix 3, desktop cover: the headline starts in the top quarter of the screen and the buttons end at
        about 625 px on a 1366 by 768 screen. The cover is at most 820 px tall and the headline gives way
        to a short screen. Graded at 1366 by 768, 633 and 600 (what a browser leaves of that screen).
  - [x] Fix 4, portrait: it runs the height of the cobalt column, about two thirds of the column's area
        (was about 40%). The frame is never narrower than about half its height, so the crop from the
        middle of the 4 by 5 file cannot reach the face. Graded at four desktop sizes.
  - [x] The demo town stays "Exampleville, IL 00000" (owner, 2026-12-07).
  - [x] The buffer errors in back-to-back runs came from the checks: tests/sitekit.py answered in HTTP/1.0,
        one TCP connection per request (572 for check_tour), and Windows holds each closed connection for a
        while. The server now keeps connections alive (60 requests on 6 connections) and shutdown() closes
        the listening socket and every open connection. tests/check_harness.py grades it (four rows seen
        failing first). `py tests/run_all.py` runs the whole suite in one go and logs to tests/shots/.
  - [x] Merged to main and pushed (f31f5d8, 2026-12-07). Live: 23 of 23 rows on www.williamckim.com (the
        cover and portrait at three sizes, tiles, the phone menu, the demo address, the tour's first two
        steps, all 16 pages answering 200). Lighthouse on the live site, mobile, median of three: Home
        100/100/100/100, Work 100/100/100/100, Demos 99/100/100/100, every gated page 99 or 100.

## Decided (2026-10-05)
- No more history rewrites. History keeps the old Prairie Ridge workbook (name, OneDrive id)
  in both repos and the phone in old versions of the contact, home and quick pages and the
  archived single-page sites. None of it is on the live pages. `py tools/scan_history.py`
  still lists them as findings, on purpose, so anything new stands out against that list.

## Decided (2026-09-23)
- Tour Engine repo stays private: no links, "Source is private for now" line instead.
- LinkedIn is checked by hand, not by the automated link check.
- Mutation figure is the engine's own suites only: 111 of 111 across 143 checks
  (record 38/28, CSP 11/42, host 62/73), run against 7eefca5 on 2026-09-27.
  Was 109 of 109 across 140 at de22e29 until the click-step resume fix.
- Three production systems (Concur, Royalty, Time Tracker). Fast Close is a fix.
- Mosca inputs come from a clean checkout of the pushed toolkit (5345b40). Set
  PQC_DIR to it for tools/extract_pqc.py and tests/check_mosca.py.

## Flaky checks, investigated (2026-09-28)
Both were test problems, not site bugs. After the fixes: 30 of 30 each.
- check_motion view transition (11 of 30 failed): Playwright's bundled Chromium 145
  drops a cross-document view transition when the new page reveals within about 80 ms.
  Chrome 153 dropped 0 of 70, headed and headless, and bare two-page HTML never dropped
  it in 145. The row is now graded in installed Chrome, as check_tour already was.
- check_tour spotlight alignment (9 of 30 failed, 105 to 908 px): the browser at times
  delivers no frames for 150 to 450 ms while the page's threads sit idle. The spotlight's
  0.2 s glide and Lenis only advance on frames, so nothing moved, and two samples 100 ms
  apart passed for settled. Once frames resumed the spotlight landed exactly. The check
  now waits for Lenis idle, the glide finished and two rendered frames. Mutants caught:
  a spotlight that never follows a scroll (260 px) and one drawn 20 px off.

## Cinematic upgrade (started 2026-09-27)
Retired in part on 2026-12-06: the preloader, the particle hero and the scroll story (items 2 and 3 below)
left with the redesign, and three.js is no longer loaded anywhere outside the two 3D demos. GSAP, Lenis,
the cursor, magnetic buttons, page transitions and the reveals remain.
Motion is enhancement only: every page reads in full without JavaScript, and under
prefers-reduced-motion it behaves like the calm version. /quick is the recruiter escape
hatch: text only, no script. Push only after all five phases pass the gates.
- [x] 1. Foundation and quick view (GSAP 3.15.0, Lenis 1.3.26, three 0.186.1 import map, /quick)
- [x] 2. Preloader and hero (intro once per session, 1.5 s cap, particle hero with bloom, split headline)
- [x] 3. Scroll story (sticky stage, 7 chapter sections, particle numbers graded against the proof strip)
- [x] 4. Work index previews (large-type list, 5 canvas loops, thumbnails on touch, diagrams draw in)
- [x] 5. Polish (ledger-line view transition with overlay fallback, cursor, magnetic buttons, display type, Lab and About reveals)
- Checks added: check_motion (quick, header link, reduced motion, CDN down, keyboard,
  transitions, mid-session reduced-motion teardown, hybrid touch cursor). Lighthouse
  gates are per page now (tests/lighthouse.py GATES).

## Open
- Closed 2026-12-06: the "Open to" chips on Contact and "Open to relocating" on About are removed, by the
  owner's decision. "What I am looking for" stays.
- The Copilot guide (/copilot) and its printable card still use their own layout, Geist, Instrument Serif
  and JetBrains Mono from Google Fonts. Only their colours and favicon follow the redesign. Owner to decide
  whether they get C's type as well.
- The Quote Engine source repo still says Barrington in its sample config. Only this site's build changes it.
- Closed 2026-12-06: the résumé PDF no longer says "145 of 145" (the November version has no Tour Engine line).
