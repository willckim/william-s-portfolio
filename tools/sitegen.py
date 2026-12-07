"""Generate the shared site header on every page, the five Ortho case studies and the two products.

    py tools/sitegen.py            rewrite the header everywhere, regenerate work/*.html
    py tools/sitegen.py --check    exit 1 if any page differs from what this would write

The site has no build step on Vercel: the output of this script is committed, and
the pages are plain HTML. This file is the one place the header and the case study
template live, so the five case studies cannot drift apart.

CONTENT RULE: every fact in CASES comes from the September 2026 résumé, carried over
when the role changed in November 2026. Ortho
confidentiality: no internal code, screenshots, vendor contract details, data or
names. "What I'd do next" is a proposal, phrased as one.
"""

from __future__ import annotations

import json
import re
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from casemodel import Case, Result  # noqa: E402
from diagram import Diagram, Group, Stage, render  # noqa: E402
import constructiongen  # noqa: E402
import productgen  # noqa: E402
import labgen  # noqa: E402
import quickgen  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- header -----
NAV = (
    ("home", "/", "ledger", "Home"),
    ("work", "/work", "blueprint", "Work"),
    ("demos", "/demos", "teal", "Demos"),
    ("lab", "/lab", "amber", "Lab"),
    ("about", "/about", "violet", "About"),
    ("contact", "/contact", "coral", "Contact"),
)

PAGES = {  # file -> the nav tab it sits under
    "index.html": "home",
    "work.html": "work",
    "demos.html": "demos",
    "lab.html": "lab",
    "about.html": "about",
    "contact.html": "contact",
}


def header(current: str) -> str:
    items = "\n".join(
        f'          <li><a href="{href}" data-accent="{accent}"'
        f'{" aria-current=" + chr(34) + "page" + chr(34) if key == current else ""}>{label}</a></li>'
        for key, href, accent, label in NAV)
    return f'''<header class="site-header">
    <div class="wrap">
      <a class="brand" href="/"><span class="mark" aria-hidden="true">WK</span><span class="brand-name">William Kim</span><span class="sub">Finance × Engineering</span></a>
      <button class="menu-btn" aria-expanded="false" aria-controls="nav">{BARS}<span class="menu-label">Menu</span></button>
      <nav aria-label="Primary">
        <ul class="tabs" id="nav">
{items}
        </ul>
      </nav>
      <div class="tools">
        <a class="quick-link" href="/quick">Quick view</a>
        <button class="search-btn" type="button" data-palette-open aria-keyshortcuts="Control+K Meta+K">{GLASS}<span class="search-label">Search</span><kbd>Ctrl K</kbd></button>
        <button class="theme-btn" type="button" data-theme-toggle aria-pressed="false"><span class="sr-only">Dark theme</span>{SUN}{MOON}</button>
      </div>
    </div>
  </header>'''


# Runs before first paint, so a stored dark choice never flashes light. It only
# reads: site.js owns the toggle. data-theme is set only for an explicit choice, so
# the CSS media query still decides for everyone who has not chosen.
THEME_SCRIPT = ('<script>(function(){var d=document.documentElement,t=null;try{t=localStorage.getItem("theme")}'
                'catch(e){}if(t==="dark"||t==="light")d.setAttribute("data-theme",t);'
                'd.setAttribute("data-theme-resolved",t||(matchMedia("(prefers-color-scheme: dark)").matches'
                '?"dark":"light"))})();</script>')
VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1">'
PRELOAD = ('<link rel="preload" href="/assets/fonts/ibm-plex-sans-latin.woff2" as="font" type="font/woff2" '
           'crossorigin>')
SCRIPT_RX = re.compile(r'<script src="(/assets/[^"]+)"></script>')   # every site script is deferred
SUN = ('<svg class="sun" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" '
       'stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 '
       '17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>')
GLASS = ('<svg class="search-ico" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
         'stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/></svg>')
BARS = ('<svg class="bars" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')
MOON = ('<svg class="moon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>')

# Motion: GSAP with ScrollTrigger and SplitText, and Lenis, pinned and integrity-checked
# from jsDelivr. Deferred, so they never block the first paint, and motion.js does
# nothing with them under prefers-reduced-motion. Every page reads in full without them.
CDN = "https://cdn.jsdelivr.net/npm/"
MOTION_LIBS = (
    ("gsap@3.15.0/dist/gsap.min.js",
     "sha384-XmJ9SoHtVOHoQUcKvFAzVXwdkKo1Ie3bhmSoIAkcdsHGaIrVJIkmozyq0FJeb/Ly"),
    ("gsap@3.15.0/dist/ScrollTrigger.min.js",
     "sha384-wl5TeDVvOWt30Pbf8aSo2ZrzsOjddu3avOBvHe+p+OhJt9gP6w9YXmDkN5DK2/dF"),
    ("gsap@3.15.0/dist/SplitText.min.js",
     "sha384-SWJ0lLVRoipvHh59xj0pL7uC7Ih51F+5smaFtrG+2nr+TlDZU5SYJHmxfolbeNTr"),
    ("lenis@1.3.26/dist/lenis.min.js",
     "sha384-jqpi9VmOdhyLoLURgjCn7EpnG9BbnHW57ibIZoeaIU+erWDH3k8fQQg0xH2ySjnw"),
)
PRECONNECT = '<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>'
MOTION_SCRIPTS = "\n  ".join(
    [f'<script src="{CDN}{path}" integrity="{sri}" crossorigin="anonymous" defer></script>'
     for path, sri in MOTION_LIBS] + ['<script src="/assets/motion.js" defer></script>'])
SITE_JS = '<script src="/assets/site.js" defer></script>'

# three.js for the Home hero, as ES modules through an import map. three.module.min.js
# imports the unminified ./three.core.js, so that URL is remapped to the minified core.
# Every file the hero can load carries its hash under "integrity".
THREE_BASE = CDN + "three@0.186.1/"
THREE_FILES = (
    ("build/three.module.min.js", "sha384-EU5UWigB3OuXjAXooUegndJSqYber3YSJHDoMZs6rV96yY/ol/B4W8logw4CKWkA"),
    ("build/three.core.min.js", "sha384-ktZslgpl0L71WZcQ5wKV96Z04i9QSjtmiU/kYpjDQSfJ5NJ8B79qDF63oNTbQySl"),
    ("examples/jsm/postprocessing/EffectComposer.js",
     "sha384-9Rdp95mYHRj8gGxPz4TqkDaCUh8rd67b7V5slkjz7GA9uNXtykhptQdEPPOocbUn"),
    ("examples/jsm/postprocessing/RenderPass.js",
     "sha384-uXlYrFHzQTAiW5xsJFs0kB/Pym7jA0qunZ+aS1V25CJ1MjaKbgNQv5SjoEzNoa4F"),
    ("examples/jsm/postprocessing/UnrealBloomPass.js",
     "sha384-J699EvlO1FVuoaUhw+StnAgeSEEK6d2YjxWcmFt5WIQznsMXDgyfAY5Q4F7fhSgn"),
    ("examples/jsm/postprocessing/OutputPass.js",
     "sha384-3IFYrRLOw90S3gt5Xi3JVTJrETpklthjLSmnmeyqxQmh1knUIaGPwbRsk35kgNoW"),
    ("examples/jsm/postprocessing/Pass.js", "sha384-927X5fcqlqKPsXZV1w3tv5BZx797OXX3D/TDJk0FHwJd12z58B5aqS77g5LZoprI"),
    ("examples/jsm/postprocessing/MaskPass.js",
     "sha384-5MFlCMNYgjI2KQDXH12DjwyKtWiXRsrFMMGKIP3pCQemWtt1INLwPKwZDF0TEKG9"),
    ("examples/jsm/postprocessing/ShaderPass.js",
     "sha384-0DjIyth2/18aCmCo4x7GEOqSJTu3uNx5ptRg+rlkZ7zs9MlNfUXVEhbUuzVzglaG"),
    ("examples/jsm/shaders/CopyShader.js", "sha384-Hxod3deUgRexb42wOr+7J8ySu/QNr1oXlCfY9bivrSKBseng+R34eirHq/Rvvxee"),
    ("examples/jsm/shaders/LuminosityHighPassShader.js",
     "sha384-pJrfb1+CmauCtIjocA5YIJaosvBlTpTYBJLn6km9pktlMGoyTXhviuXjgzV2jcns"),
    ("examples/jsm/shaders/OutputShader.js", "sha384-7B5u2okAR4bArb4emcYnTiZPFpV3wPNvV3ZY9xre0xp3cNKs2TeaYiOyMDa/bDAi"),
)
IMPORT_MAP = ('<script type="importmap">' + json.dumps({
    "imports": {
        "three": THREE_BASE + "build/three.module.min.js",
        "three/addons/": THREE_BASE + "examples/jsm/",
        THREE_BASE + "build/three.core.js": THREE_BASE + "build/three.core.min.js",
    },
    "integrity": {THREE_BASE + path: sri for path, sri in THREE_FILES},
}, separators=(",", ":")) + "</script>")

HEADER_RX = re.compile(r'<header class="site-header">.*?</header>', re.S)
QUANTUM_RX = re.compile(r"<!-- gen:quantum -->.*?<!-- /gen:quantum -->", re.S)
CONSTRUCTION_RX = re.compile(r"<!-- gen:construction -->.*?<!-- /gen:construction -->", re.S)

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='7' fill='%23f5f1ea'/%3E%3Cpath d='M6 9l5 15 5-10 5 10 "
           "5-15' fill='none' stroke='%23b6451a' stroke-width='3' stroke-linecap='round' "
           "stroke-linejoin='round'/%3E%3C/svg%3E")

# ----------------------------------------------------------- case studies -----


CASES = (
    Case(
        slug="concur",
        name="Concur Automation",
        kind="Production · LLM system",
        dek="An LLM-assisted classifier for corporate card transactions, built so the model can suggest "
            "but never decide.",
        description="Case study: an LLM-assisted classifier for about 1,900 corporate card transactions "
                    "per cycle, inside deterministic rule guardrails. 12 hours to about 10 minutes.",
        problem=(
            "Every cycle, about 1,900 corporate card transactions had to be reviewed and classified before "
            "the close could move. The monthly review took 12 hours, inside a five-day close across two "
            "legal entities.",
        ),
        did=(
            "I gathered requirements from accounting, IT, and BI, then built the classifier in C#/.NET on "
            "Azure Functions. The OpenAI API proposes a classification for each transaction, and "
            "deterministic rules sit around every call.",
            "Then I benchmarked it against the human reviewers, transaction by transaction. Humans still "
            "post, and every run writes an audit log.",
        ),
        how="The model's answer is an input to the rules, not an output of the system. Nothing reaches "
            "posting without passing the rules and a person.",
        diagram=Diagram(
            title="Concur Automation: guardrail design",
            desc="Corporate card transactions from SAP Concur, about 1,900 per cycle, go to an Azure "
                 "Function written in C#/.NET. Inside deterministic rule guardrails, the OpenAI API "
                 "proposes a classification and deterministic rules check every proposal. An accountant "
                 "then reviews the classified transactions, and a person posts them. The model never "
                 "posts, and every step writes to the audit log.",
            flow=(
                Stage("source", "SAP Concur corporate card transactions, about 1,900 per cycle"),
                Stage("processing", "Azure Function in C#/.NET prepares each transaction"),
                Group("Deterministic rule guardrails", (
                    Stage("model", "OpenAI API proposes a classification"),
                    Stage("guardrail", "Deterministic rules check every proposal", strong=True),
                )),
                Stage("review", "An accountant reviews the classified transactions"),
                Stage("output", "A person posts. The model never posts."),
            ),
            footnote="Every step writes to the audit log.",
        ),
        results=(
            Result("12 h → 10 min", "Monthly review time"),
            Result("95–97%", "Exact match to human reviewers"),
            Result("0", "Misclassifications in the benchmark"),
            Result("~1,900", "Transactions per cycle"),
        ),
        nxt="Re-run the human benchmark on a fresh cycle each quarter, so the match rate stays a measured "
            "number rather than a launch-day one. Then test the same guardrail pattern, one phase at a "
            "time, on the next manual review in the close.",
        stack=("C#/.NET", "Azure Functions", "OpenAI API", "SAP Concur", "Deterministic rules",
               "Audit log"),
    ),
    Case(
        slug="royalty",
        name="Royalty Calculation Pipeline",
        kind="Production",
        dek="A rule-based pipeline that replaced a manual Excel and pivot table workflow for a monthly "
            "royalty report.",
        description="Case study: a rule-based C#/.NET pipeline on Azure Functions with per-family rate "
                    "logic and validation checks. Monthly royalty check from about 30 to 10 minutes.",
        problem=(
            "A month-end royalty report was built by hand in Excel and pivot tables. The rate logic "
            "differs by family, and checking the result each month took about 30 minutes.",
        ),
        did=(
            "I designed and shipped a rule-based system in C#/.NET on Azure Functions. It applies the "
            "per-family rate logic to the month's activity data, then runs automated validation checks "
            "before anyone reads the numbers.",
            "There is no model in it. The rules are the whole system, and they are written down.",
        ),
        how="Validation sits between the calculation and the person, so the review starts from numbers "
            "that have already passed their checks.",
        diagram=Diagram(
            title="Royalty Calculation Pipeline: architecture",
            desc="Monthly activity data goes to an Azure Function written in C#/.NET, which applies the "
                 "per-family rate logic. Automated validation checks run on every result. An accountant "
                 "then checks the royalty report, and the output is the monthly royalty report that "
                 "replaced the Excel and pivot table workflow.",
            flow=(
                Stage("source", "Monthly activity data"),
                Stage("processing", "Azure Function in C#/.NET applies the per-family rate logic"),
                Stage("guardrail", "Automated validation checks run on every result", strong=True),
                Stage("review", "An accountant checks the royalty report"),
                Stage("output", "Monthly royalty report, replacing the Excel and pivot table workflow"),
            ),
        ),
        results=(
            Result("~30 → ~10 min", "Monthly royalty check"),
        ),
        nxt="Compare each month's output with the prior verified month before the report goes out, so a "
            "shift in the input data is caught by a check rather than by a reader.",
        stack=("C#/.NET", "Azure Functions", "Rule-based rate logic", "Validation checks"),
    ),
    Case(
        slug="fast-close",
        name="Royalty Report Fix",
        kind="Financial systems · a fix, not an automation",
        dek="The SQL-based royalty report used in the Fast Close produced wrong data for months. I traced "
            "it to its defect and followed it until it ran clean.",
        description="Case study: isolating a defect in the SQL-based royalty report used in the Fast Close, "
                    "giving the BI team the exact fix, and following through four months until the August "
                    "close ran clean.",
        problem=(
            "The royalty report used in the Fast Close is SQL-based, and it had produced wrong data for "
            "months. Wrong numbers in a close report are worse than none, because people act on them.",
        ),
        did=(
            "I wrote and ran the SQL myself to isolate the defect, then gave the BI team the exact fix.",
            "Then I followed through for four months, close by close, until the August close ran clean. It "
            "is a fix, not an automation.",
        ),
        how="The diagnosis was mine and the change went through the BI team, so the fix was applied by the "
            "people who maintain the report.",
        diagram=Diagram(
            title="Royalty Report Fix: how the defect was closed",
            desc="The SQL-based royalty report used in the Fast Close had produced wrong data for months. "
                 "Diagnostic SQL isolated the defect. The exact fix was handed to the BI team to apply. Four "
                 "months of follow-through, close by close, confirmed it, and the August close ran clean.",
            flow=(
                Stage("source", "Royalty report used in the Fast Close, SQL-based, wrong data for months"),
                Stage("processing", "Diagnostic SQL isolates the defect"),
                Stage("guardrail", "The exact fix, applied by the BI team", strong=True),
                Stage("review", "Four months of follow-through, close by close"),
                Stage("output", "The August close ran clean"),
            ),
        ),
        results=(
            Result("4 months", "Of follow-through, close by close"),
            Result("Clean", "August close", numeric=False),
        ),
        nxt="Turn the diagnostic SQL into a standing check that runs before each close, so a regression "
            "shows up in hours instead of months.",
        stack=("T-SQL", "Diagnostic queries", "BI partnership"),
    ),
    Case(
        slug="time-tracker",
        name="Accounting Time Tracker",
        kind="Production",
        dek="A timekeeping tool for the accounting building, with an approval workflow and an audit "
            "trail, rebuilt after IT review.",
        description="Case study: an Azure Function timekeeping tool with approval workflow and audit "
                    "trail. Piloted, rebuilt after IT review, now in production.",
        problem=(
            "The accounting building needed a timekeeping tool with an approval step and an audit trail "
            "behind every entry.",
        ),
        did=(
            "I designed and built it as an Azure Function, with an approval workflow and a full audit "
            "trail.",
            "It was piloted first, then rebuilt after IT review, and the rebuilt version is the one in "
            "production. A tool the accounting team depends on should meet the same bar as any system IT "
            "supports.",
        ),
        how="Every entry is logged before it can be approved, so the approval is always of something with "
            "a trail behind it.",
        diagram=Diagram(
            title="Accounting Time Tracker: architecture",
            desc="Time entries from the accounting building go to an Azure Function timekeeping tool. "
                 "Every entry is written to the audit trail. The approval workflow is the human review "
                 "step, and the output is approved time, in production after a pilot and a rebuild for "
                 "IT review.",
            flow=(
                Stage("source", "Time entries from the accounting building"),
                Stage("processing", "Azure Function timekeeping tool"),
                Stage("guardrail", "Audit trail on every entry", strong=True),
                Stage("review", "Approval workflow"),
                Stage("output", "Approved time, in production after IT review"),
            ),
        ),
        results=(
            Result("In production", "After a pilot and a rebuild for IT review", numeric=False),
        ),
        nxt="Use the approved hours to rank which close tasks to automate next, so the automation queue "
            "is ordered by measured time rather than by guesswork.",
        stack=("Azure Functions", "C#/.NET", "Approval workflow", "Audit trail"),
    ),
    Case(
        slug="consolidation",
        name="One Website Project",
        kind="Cross-functional · in progress, with ongoing improvements through 2027",
        dek="Three practitioner platforms becoming one, with me as the bridge between Accounting, IT, and "
            "Marketing.",
        description="Case study: the bridge between Accounting, IT, and Marketing on consolidating three "
                    "practitioner platforms into one, and a tax requirement no project document had.",
        problem=(
            "Three practitioner platforms are being consolidated into one. The project spans IT, "
            "Accounting, and Marketing, and it needed a precise written account of what the consolidated "
            "platform must do, in terms both Marketing and IT could build from.",
        ),
        did=(
            "I was brought on as the bridge between Accounting, IT, and Marketing. I wrote the workflows "
            "document, the decisions sheet, and a clickable HTML prototype.",
            "Along the way I caught a W-9/TIN and verified banking requirement missing from all project "
            "documents, and got it into the ERP design.",
        ),
        how="The specification is where a requirement either gets written down or gets missed, so the tax "
            "requirement sits there as a gate on the design.",
        diagram=Diagram(
            title="One Website Project: specification flow",
            desc="Three practitioner platforms feed a specification layer made of a workflows document, a "
                 "decisions sheet, and a clickable HTML prototype. A tax compliance requirement, W-9/TIN "
                 "and verified banking before proceeds accrue, acts as the guardrail. Marketing and IT "
                 "work from one specification, and the output is one platform, in progress with ongoing "
                 "improvements through 2027, with the requirement in the ERP design.",
            flow=(
                Stage("source", "Three practitioner platforms"),
                Stage("processing", "Specification layer: workflows document, decisions sheet, clickable "
                                    "HTML prototype"),
                Stage("guardrail", "Tax compliance requirement: W-9/TIN and verified banking before "
                                   "proceeds accrue", strong=True),
                Stage("review", "Marketing and IT work from one specification"),
                Stage("output", "One platform, in progress with ongoing improvements through 2027, with the "
                                "requirement in the ERP design"),
            ),
        ),
        results=(
            Result("3 → 1", "Practitioner platforms"),
            Result("In progress", "With ongoing improvements through 2027", numeric=False),
            Result("1", "W-9/TIN and verified banking requirement caught that no project document had"),
        ),
        nxt="Turn the tax compliance requirement into test cases, so each improvement is checked against it, "
            "not only designed for it.",
        stack=("Specification writing", "Workflows document", "Decisions sheet", "HTML prototype",
               "ERP design"),
    ),
)


def _paras(ps: tuple[str, ...]) -> str:
    return "\n".join(f"          <p>{escape(p)}</p>" for p in ps)


def case_page(i: int, cases: tuple[Case, ...] = CASES, demo: str = "",
              results_note: str = "As stated on the résumé.") -> str:
    """One case study. Products pass their live demo block, which loads only its launcher script."""
    c = cases[i]
    prev_c, next_c = cases[i - 1], cases[(i + 1) % len(cases)]
    demo_html = f"\n\n      {demo}" if demo else ""
    demo_js = '\n  <script src="/assets/demo-launch.js" defer></script>' if demo else ""
    results = "\n".join(
        f'          <div><dt>{escape(r.label)}</dt>'
        f'<dd class="{"num" if r.numeric else "word"}">{escape(r.value)}</dd></div>' for r in c.results)
    chips = "\n".join(f"          <li>{escape(s)}</li>" for s in c.stack)
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  {VIEWPORT}
  {THEME_SCRIPT}
  {PRELOAD}
  {PRECONNECT}
  <title>{escape(c.name)} · Case study · William Kim</title>
  <meta name="description" content="{escape(c.description)}">
  <link rel="canonical" href="https://www.williamckim.com/work/{c.slug}">
  <meta name="theme-color" content="#f2f3f0">
  <!-- Generated by tools/sitegen.py. Edit the content there, then run it. -->
  <link rel="icon" href="{FAVICON}" />
  <link rel="stylesheet" href="/assets/style.css">
</head>
<body data-accent="blueprint" data-page="case-{c.slug}">
  <a class="skip" href="#main">Skip to content</a>

  {header("work")}

  <main id="main">
    <div class="wrap case">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="/work">Work</a><span aria-hidden="true"> / </span><span aria-current="page">{escape(c.name)}</span></nav>
      <div class="page-head">
        <p class="kind">{escape(c.kind)}</p>
        <h1>{escape(c.name)}</h1>
        <p>{escape(c.dek)}</p>
      </div>{demo_html}

      <section class="ledger" aria-labelledby="problem-h">
        <aside><h2 id="problem-h">Problem</h2></aside>
        <div class="prose">
{_paras(c.problem)}
        </div>
      </section>

      <section class="ledger" aria-labelledby="did-h">
        <aside><h2 id="did-h">What I did</h2></aside>
        <div class="prose">
{_paras(c.did)}
        </div>
      </section>

      <section class="ledger" aria-labelledby="how-h">
        <aside><h2 id="how-h">How it works</h2><p>{escape(c.how)}</p></aside>
        <figure class="diagram-wrap">
          {render(c.diagram, "dg")}
        </figure>
      </section>

      <section class="ledger" aria-labelledby="results-h">
        <aside><h2 id="results-h">Results</h2><p>{escape(results_note)}</p></aside>
        <dl class="results">
{results}
        </dl>
      </section>

      <section class="ledger" aria-labelledby="next-h">
        <aside><h2 id="next-h">What I'd do next</h2></aside>
        <div class="prose">
          <p>{escape(c.nxt)}</p>
        </div>
      </section>

      <section class="ledger" aria-labelledby="stack-h">
        <aside><h2 id="stack-h">Stack</h2></aside>
        <ul class="chips">
{chips}
        </ul>
      </section>

      <nav class="case-nav" aria-label="Case studies">
        <a href="/work/{prev_c.slug}"><span>Previous</span>{escape(prev_c.name)}</a>
        <a href="/work/{next_c.slug}"><span>Next</span>{escape(next_c.name)}</a>
      </nav>
    </div>
  </main>

  <footer class="site-footer">
    <div class="wrap">
      <span>© 2026 William Kim</span>
      <span><a href="/work">All work</a></span>
    </div>
  </footer>

  {MOTION_SCRIPTS}
  {SITE_JS}{demo_js}
</body>
</html>
'''


# ---------------------------------------------------------------- driver -----
def expected() -> dict[Path, str]:
    out: dict[Path, str] = {}
    for name, key in PAGES.items():
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        if len(HEADER_RX.findall(text)) != 1:
            raise SystemExit(f"{name}: expected exactly one site header")
        text = HEADER_RX.sub(lambda m: header(key), text)
        if THEME_SCRIPT not in text:
            if text.count(VIEWPORT) != 1:
                raise SystemExit(f"{name}: expected one viewport meta to anchor the theme script")
            text = text.replace(VIEWPORT, VIEWPORT + "\n  " + THEME_SCRIPT)
        if PRELOAD not in text:
            text = text.replace(THEME_SCRIPT, THEME_SCRIPT + "\n  " + PRELOAD)
        text = SCRIPT_RX.sub(r'<script src="\1" defer></script>', text)
        if PRECONNECT not in text:
            text = text.replace(PRELOAD, PRELOAD + "\n  " + PRECONNECT)
        if name == "index.html" and IMPORT_MAP not in text:
            text = re.sub(r'<script type="importmap">.*?</script>\n  ', "", text, flags=re.S)
            text = text.replace(PRECONNECT, PRECONNECT + "\n  " + IMPORT_MAP)
        if MOTION_SCRIPTS not in text:
            if text.count(SITE_JS) != 1:
                raise SystemExit(f"{name}: expected one site.js tag to anchor the motion scripts")
            text = text.replace(SITE_JS, MOTION_SCRIPTS + "\n  " + SITE_JS)
        if name == "lab.html":
            if len(QUANTUM_RX.findall(text)) != 1:
                raise SystemExit("lab.html: expected exactly one gen:quantum region")
            text = QUANTUM_RX.sub(lambda m: labgen.quantum_region(), text)
            if len(CONSTRUCTION_RX.findall(text)) != 1:
                raise SystemExit("lab.html: expected exactly one gen:construction region")
            text = CONSTRUCTION_RX.sub(lambda m: constructiongen.construction_region(), text)
        out[path] = text
    out[ROOT / "assets" / "lab" / "pqc-data.js"] = labgen.pqc_js()
    out[ROOT / "assets" / "lab" / "construction-data.js"] = constructiongen.construction_js()
    out[ROOT / "quick.html"] = quickgen.page(CASES, FAVICON)
    urls = ([href for _, href, _, _ in NAV] + [f"/work/{c.slug}" for c in CASES + productgen.CASES]
            + ["/copilot", "/quick"])
    out[ROOT / "sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>https://www.williamckim.com{u if u != '/' else '/'}</loc></url>\n" for u in urls)
        + "</urlset>\n")
    for i, c in enumerate(CASES):
        out[ROOT / "work" / f"{c.slug}.html"] = case_page(i)
    for i, c in enumerate(productgen.CASES):
        out[ROOT / "work" / f"{c.slug}.html"] = case_page(i, productgen.CASES, productgen.demo_block(c.slug),
                                                          productgen.RESULTS_NOTE)
    return out


def main() -> int:
    check = "--check" in sys.argv
    stale = []
    for path, text in expected().items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == text:
            continue
        stale.append(path.relative_to(ROOT).as_posix())
        if not check:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    if check:
        print("stale: " + ", ".join(stale) if stale else "all generated pages are current")
        return 1 if stale else 0
    print("wrote: " + (", ".join(stale) or "nothing, all current"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
