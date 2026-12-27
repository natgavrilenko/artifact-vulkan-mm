#!/usr/bin/env python3
"""Run litmus tests on the original and the proposed Vulkan memory model with Dat3M.

Each test is run against all four model files

    cat/vulkan.cat               original model, no availability-visibility chains
    cat/vulkan-chains.cat        original model, with chains
    cat/vulkan-fixed.cat         proposed model, no chains
    cat/vulkan-fixed-chains.cat  proposed model, with chains

under both verification properties, because the paper makes claims of two kinds
-- whether a weak behaviour is allowed, and whether a program is racy:

  --property=program_spec   The test's `exists` clause makes this a reachability
                            spec, so Dartagnan reports PASS when that state is
                            reachable (the weak behaviour is ALLOWED) and FAIL
                            when it is not (FORBIDDEN).
  --property=cat_spec       Checks the flagged axiom `racy` in the CAT model, so
                            FAIL means a data race exists and PASS race-free.

Two reports come out of a run:

  * the original model against Dat3M's own expected results, where it has them,
    which checks this artifact's setup rather than the paper's claims;
  * the original model against the proposed one, which is the paper's claim:
    the revision changes the verdict on the reported anomalies and leaves the
    rest of the suite alone.

    DAT3M_HOME=/opt/Dat3M python3 scripts/run-dat3m.py --tier paper
"""

import argparse
import csv
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# model name -> (cat file, chains variant, "original" or "proposed")
MODELS = {
    "original": ("vulkan.cat", False, "original"),
    "original+chains": ("vulkan-chains.cat", True, "original"),
    "proposed": ("vulkan-fixed.cat", False, "proposed"),
    "proposed+chains": ("vulkan-fixed-chains.cat", True, "proposed"),
}
# the pairs the paper compares: same chains setting, different model
COMPARISONS = (("original", "proposed"), ("original+chains", "proposed+chains"))
PROPERTIES = ("program_spec", "cat_spec")
# Dat3M keeps its expected results for the original model in these, one per
# property and chains setting; the test classes read the same files.
EXPECTED_CSV = {
    ("program_spec", False): "VULKAN-Assertions-expected.csv",
    ("program_spec", True): "VULKAN-Assertions-Chains-expected.csv",
    ("cat_spec", False): "VULKAN-Races-expected.csv",
    ("cat_spec", True): "VULKAN-Races-Chains-expected.csv",
}
RESULT_RE = re.compile(r"^Result:\s*(PASS|FAIL|UNKNOWN)\s*$", re.MULTILINE)

TIERS = {
    "paper": "the paper's examples (this repository's litmus/)",
    "khronos": "the official Khronos suite in Dat3M (litmus/VULKAN/KhronosGroup)",
    "full": "every Vulkan litmus test in Dat3M (litmus/VULKAN)",
}


def figure_sort_key(path):
    """Order figure-2-1 before figure-10, i.e. numerically rather than lexically."""
    stem = path.stem
    parts = re.findall(r"\d+|\D+", stem)
    return [(0, int(p)) if p.isdigit() else (1, p) for p in parts]


def read_test_resource(dat3m_home, name):
    path = Path(dat3m_home) / "dartagnan" / "src" / "test" / "resources" / name
    if not path.is_file():
        return None
    return [line for line in path.read_text().splitlines()
            if line.strip() and not line.startswith("//")]


def load_expected(dat3m_home):
    """Dat3M's expected results for the original model, keyed by
    (test path relative to DAT3M_HOME, property, chains)."""
    expected = {}
    for (prop, chains), name in EXPECTED_CSV.items():
        for line in read_test_resource(dat3m_home, name) or []:
            fields = line.split(",")
            if len(fields) == 2:
                expected[(fields[0].strip(), prop, chains)] = "PASS" if fields[1].strip() == "1" else "FAIL"
    return expected


def load_skip(dat3m_home):
    return {line.split(",")[0].strip() for line in read_test_resource(dat3m_home, "dartagnan-skip.csv") or []}


def collect_tests(tier, dat3m_home, skip):
    if tier == "paper":
        return sorted((ROOT / "litmus").glob("figure-*.litmus"), key=figure_sort_key)
    base = Path(dat3m_home) / "litmus" / "VULKAN"
    if tier == "khronos":
        base = base / "KhronosGroup"
    if not base.is_dir():
        sys.exit(f"{base} not found; is DAT3M_HOME correct?")
    tests = sorted(p for p in base.rglob("*.litmus")
                   if str(p.relative_to(dat3m_home)) not in skip)
    return tests


def run_one(jar, cat, test, prop, timeout):
    cmd = [
        "java", "-jar", str(jar),
        str(test), str(cat),
        "--target=vulkan",
        f"--property={prop}",
        "--method=assume",
        # Dartagnan resolves `include` against $DAT3M_HOME/cat by default, and only
        # warns when the included file is missing, so without this the models load
        # without their shared definitions and fail later on undefined relations.
        f"--cat.include={ROOT / 'cat'}",
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", ""
    match = RESULT_RE.search(out.stdout)
    if match:
        return match.group(1), ""
    return "ERROR", (out.stdout + out.stderr)[-2000:]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", choices=sorted(TIERS), default="paper",
                    help="; ".join(f"{k}: {v}" for k, v in TIERS.items()))
    ap.add_argument("--dat3m-home", default=os.environ.get("DAT3M_HOME", "/opt/Dat3M"))
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1,
                    help="parallel Dartagnan invocations (default: one per core)")
    ap.add_argument("--timeout", type=int, default=600, help="per-invocation timeout in seconds")
    ap.add_argument("--models", nargs="*", choices=sorted(MODELS), default=sorted(MODELS))
    ap.add_argument("--tests", nargs="*", help="restrict to these test names, e.g. figure-5-a")
    args = ap.parse_args()

    home = Path(args.dat3m_home)
    jar = home / "dartagnan" / "target" / "dartagnan.jar"
    if not jar.is_file():
        sys.exit(f"dartagnan.jar not found at {jar}; set --dat3m-home or DAT3M_HOME")

    skip = load_skip(home)
    expected = load_expected(home)
    tests = collect_tests(args.tier, home, skip)
    if args.tests:
        wanted = set(args.tests)
        tests = [t for t in tests if t.stem in wanted]
    if not tests:
        sys.exit("no tests selected")

    jobs = [(t, m, p) for t in tests for m in args.models for p in PROPERTIES]
    print(f"tier {args.tier}: {len(tests)} tests x {len(args.models)} models x "
          f"{len(PROPERTIES)} properties = {len(jobs)} runs, {args.jobs} at a time", flush=True)

    results, errors = {}, []
    done = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {
            pool.submit(run_one, jar, ROOT / "cat" / MODELS[m][0], t, p, args.timeout): (t, m, p)
            for t, m, p in jobs
        }
        for future in as_completed(futures):
            test, model, prop = futures[future]
            status, output = future.result()
            results[(test, model, prop)] = status
            done += 1
            print(f"[{done}/{len(jobs)}] {test.stem:24} {model:16} {prop:13} {status}", flush=True)
            if status in ("ERROR", "TIMEOUT"):
                errors.append((test, model, prop, status, output))

    (ROOT / "results").mkdir(exist_ok=True)
    write_raw(results, args.tier)
    report = build_report(results, tests, args.models, home, expected, errors, args.tier)
    (ROOT / "results" / f"report-{args.tier}.md").write_text(report)
    print("\n" + report)
    return 1 if errors else 0


def write_raw(results, tier):
    path = ROOT / "results" / f"dat3m-{tier}.csv"
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["test", "model", "property", "result"])
        for (test, model, prop), status in sorted(results.items(), key=lambda kv: str(kv[0][0])):
            writer.writerow([test.stem, model, prop, status])
    print(f"\nwrote {path} ({len(results)} rows)")


def build_report(results, tests, models, home, expected, errors, tier):
    lines = [f"# Dat3M results — tier `{tier}`", "",
             f"{len(tests)} tests, models: {', '.join(models)}.", ""]

    # 1. the original model against Dat3M's own expected results
    mismatches = []
    checked_n = 0
    for test in tests:
        try:
            key_path = str(test.relative_to(home))
        except ValueError:
            continue  # the paper's examples live here, not in Dat3M, so it has no expectation
        for model in models:
            _, chains, family = MODELS[model]
            if family != "original":
                continue
            for prop in PROPERTIES:
                want = expected.get((key_path, prop, chains))
                got = results.get((test, model, prop))
                if want is None or got is None:
                    continue
                checked_n += 1
                if want != got:
                    mismatches.append((test.stem, model, prop, want, got))
    lines += ["## Original model against Dat3M's expected results", ""]
    if checked_n == 0:
        lines += ["Dat3M has no expected results for these tests, so there is nothing to check"
                  " here; this tier only compares the two models.", ""]
    else:
        lines += [f"{checked_n} comparisons, {len(mismatches)} "
                  f"{'mismatch' if len(mismatches) == 1 else 'mismatches'}.", ""]
        if mismatches:
            lines += ["| test | model | property | expected | got |", "|---|---|---|---|---|"]
            lines += [f"| {t} | {m} | {p} | {w} | {g} |" for t, m, p, w, g in mismatches]
            lines += ["", "A mismatch here points at this artifact's setup or at a change in Dat3M,"
                      " not at the paper's claims.", ""]

    # 2. the paper's claim: original against proposed
    lines += ["## Original model against the proposed model", ""]
    for left, right in COMPARISONS:
        if left not in models or right not in models:
            continue
        same, diff = 0, []
        for test in tests:
            for prop in PROPERTIES:
                a = results.get((test, left, prop))
                b = results.get((test, right, prop))
                if a is None or b is None:
                    continue
                if a == b:
                    same += 1
                else:
                    diff.append((test.stem, prop, a, b))
        lines += [f"### `{left}` vs `{right}`", "",
                  f"{same} identical, {len(diff)} differing.", ""]
        if diff:
            lines += [f"| test | property | {left} | {right} |", "|---|---|---|---|"]
            lines += [f"| {t} | {p} | {a} | {b} |" for t, p, a, b in diff]
            lines += [""]

    if errors:
        lines += ["## Runs that produced no verdict", "",
                  "| test | model | property | status |", "|---|---|---|---|"]
        lines += [f"| {t.stem} | {m} | {p} | {s} |" for t, m, p, s, _ in errors]
        lines += [""]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
