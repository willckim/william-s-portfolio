"""The whole check suite, back to back, in one run.

    py tests/run_all.py                 every check, then Lighthouse
    py tests/run_all.py --no-links      skip the external link fetches in check_pages
    py tests/run_all.py home tour       only the named checks, in suite order

Each check runs as its own process, as it does by hand. A check passes when it exits 0
within its time limit and every row it counted passed. Rows a check marked NOT RUN do
not fail it, and the summary states how many there were.

Beside each result the run prints two numbers for information, neither of which decides
a pass. One is how many closed local TCP connections the whole machine was still
holding (TIME_WAIT on 127.0.0.1) at the highest of the samples taken every 3 seconds
while that check ran: it includes what earlier checks and other programs left, and a
check shorter than 3 seconds gets one sample. The other is how many times the check's
output named a network buffer error. These are the numbers that showed, on 2026-12-07,
why rows used to fail only when the checks ran back to back.

The full output of every check is written to tests/shots/run_all-<time>.txt
(git-ignored), with the run's time and a summary.

Exits non-zero when any check fails, runs out of time, or prints no count.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SUITE = (     # name, command after the interpreter
    ("sitegen", ["tools/sitegen.py", "--check"]),
    ("harness", ["tests/check_harness.py"]),
    ("copy", ["tests/check_copy.py"]),
    ("pages", ["tests/check_pages.py"]),
    ("home", ["tests/check_home.py"]),
    ("palette", ["tests/check_palette.py"]),
    ("demos_page", ["tests/check_demos_page.py"]),
    ("case_studies", ["tests/check_case_studies.py"]),
    ("themes", ["tests/check_themes.py"]),
    ("layers", ["tests/check_layers.py"]),
    ("demos", ["tests/check_demos.py"]),
    ("mosca", ["tests/check_mosca.py"]),
    ("grover", ["tests/check_grover.py"]),
    ("autocast", ["tests/check_autocast.py"]),
    ("construction", ["tests/check_construction.py"]),
    ("history_scan", ["tests/check_history_scan.py"]),
    ("tour", ["tests/check_tour.py"]),
    ("motion", ["tests/check_motion.py"]),
    ("lighthouse", ["tests/lighthouse.py"]),
)
FLAGS = {"--no-links"}
LIMIT = 40 * 60     # seconds one check may take. The longest, Lighthouse, takes about five minutes
BUFFER_ERRORS = re.compile(r"ERR_NO_BUFFER_SPACE|ERR_CONNECTION_FAILED|ERR_CONNECTION_REFUSED|ERR_ADDRESS_IN_USE|WinError 10055")
TALLY = re.compile(r"^\s*(\d+)/(\d+) passed(?:, (\d+) NOT RUN)?", re.M)


def time_wait() -> int | None:
    """Local TCP connections the system is holding closed. None when it cannot be read."""
    try:
        out = subprocess.run(["netstat", "-an", "-p", "tcp"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return sum(1 for line in out.splitlines() if "TIME_WAIT" in line and "127.0.0.1" in line)


class Watch:
    """Samples the TIME_WAIT count while a check runs and keeps the highest."""

    def __init__(self) -> None:
        self.peak: int | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            now = time_wait()
            if now is not None:
                self.peak = now if self.peak is None else max(self.peak, now)
            self._stop.wait(3)

    def __enter__(self) -> "Watch":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join(timeout=30)


def run(name: str, command: list[str], extra: list[str]) -> dict:
    started = time.time()
    with Watch() as watch:
        try:
            done = subprocess.run([sys.executable, *command, *extra], cwd=ROOT, capture_output=True, text=True, timeout=LIMIT,
                                  encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            code, out, err = done.returncode, done.stdout, done.stderr
        except subprocess.TimeoutExpired as late:
            code, out, err = -1, late.stdout or "", f"stopped after {LIMIT} s without finishing"
    text = out + (("\n[stderr]\n" + err) if err.strip() else "")
    tallies = TALLY.findall(out)
    passed, ran, skipped = (sum(int(t[i] or 0) for t in tallies) for i in range(3))
    counted = bool(tallies) or name == "sitegen"        # sitegen --check prints no rows: its exit code is its answer
    return {"name": name, "exit": code, "seconds": round(time.time() - started), "text": text,
            "passed": passed, "ran": ran, "skipped": skipped, "ok": code == 0 and counted and passed == ran,
            "peak": watch.peak, "buffer_errors": len(BUFFER_ERRORS.findall(text))}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    wanted = [a for a in sys.argv[1:] if not a.startswith("-")]
    unknown = [w for w in wanted if w not in {n for n, _ in SUITE}] + [a for a in sys.argv[1:] if a.startswith("-") and a not in FLAGS]
    if unknown:
        raise SystemExit(f"unknown {unknown}: choose from {[n for n, _ in SUITE]} and {sorted(FLAGS)}")
    suite = [s for s in SUITE if not wanted or s[0] in wanted]
    stamp = datetime.now().astimezone()
    (HERE / "shots").mkdir(exist_ok=True)
    log = HERE / "shots" / f"run_all-{stamp:%Y%m%d-%H%M%S}.txt"
    print(f"Suite run {stamp.isoformat(timespec='seconds')}: {len(suite)} checks, one after another")
    results = []
    for name, command in suite:
        extra = ["--no-links"] if name == "pages" and "--no-links" in sys.argv else []
        r = run(name, command, extra)
        results.append(r)
        ok = r["ok"]
        rows = f"{r['passed']}/{r['ran']}" + (f", {r['skipped']} NOT RUN" if r["skipped"] else "") if r["ran"] else "clean" if ok else "no count"
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<13} {rows:<22} {r['seconds']:>4} s   "
              f"held-closed peak {r['peak'] if r['peak'] is not None else 'unread':>5}   buffer errors {r['buffer_errors']}", flush=True)
    failed = [r["name"] for r in results if not r["ok"]]
    total = f"{sum(r['passed'] for r in results)}/{sum(r['ran'] for r in results)} rows passed"
    peaks = [r["peak"] for r in results if r["peak"] is not None]
    summary = (f"{len(results) - len(failed)}/{len(results)} checks passed, {total}, "
               f"{sum(r['skipped'] for r in results)} NOT RUN, {sum(r['buffer_errors'] for r in results)} buffer errors, "
               f"held-closed peak {max(peaks) if peaks else 'unread'}, {sum(r['seconds'] for r in results)} s"
               + (f". FAILED: {', '.join(failed)}" if failed else ""))
    print("  " + summary)
    with log.open("w", encoding="utf-8", newline="\n") as f:
        f.write(f"Suite run {stamp.isoformat(timespec='seconds')}\n{summary}\n")
        for r in results:
            f.write(f"\n{'=' * 78}\n{r['name']}: exit {r['exit']}, {r['seconds']} s, held-closed peak {r['peak']}, "
                    f"buffer errors {r['buffer_errors']}\n{'=' * 78}\n{r['text']}\n")
    print(f"  full output: {log}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
