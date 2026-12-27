#!/usr/bin/env python3
"""Run the paper's examples on both CAT models with Dat3M (Dartagnan).

Every litmus/figure-*.litmus test is run against all four model files:

    cat/vulkan.cat               original model, no availability-visibility chains
    cat/vulkan-chains.cat        original model, with chains
    cat/vulkan-fixed.cat         proposed model, no chains
    cat/vulkan-fixed-chains.cat  proposed model, with chains

and under both verification properties, because the paper's claims are of two
kinds -- whether a weak behaviour is allowed, and whether the program is racy:

  --property=program_spec   The test's `exists` clause makes this a reachability
                            spec, so Dartagnan reports PASS when that state is
                            reachable (the weak behaviour is ALLOWED) and FAIL
                            when it is not (FORBIDDEN).
  --property=cat_spec       Checks the flagged axiom `racy` in the CAT model.
                            FAIL means a data race exists, PASS means race-free.

Writes results/dat3m.csv and prints a summary table.

    DAT3M_HOME=/opt/Dat3M python3 scripts/run-dat3m.py
"""

import argparse
import csv
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = {
    "original": "vulkan.cat",
    "original+chains": "vulkan-chains.cat",
    "proposed": "vulkan-fixed.cat",
    "proposed+chains": "vulkan-fixed-chains.cat",
}
PROPERTIES = ("program_spec", "cat_spec")
RESULT_RE = re.compile(r"^Result:\s*(PASS|FAIL|UNKNOWN)\s*$", re.MULTILINE)


def figure_sort_key(path):
    """Order figure-2-1 before figure-10, i.e. numerically rather than lexically."""
    parts = re.findall(r"\d+|[a-z]+", path.stem[len("figure-"):])
    return [(0, int(p)) if p.isdigit() else (1, p) for p in parts]


def run(jar, model, test, prop, timeout):
    cmd = [
        "java", "-jar", jar,
        str(test), str(model),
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
        return match.group(1), out.stdout
    return "ERROR", (out.stdout + out.stderr)[-2000:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dat3m-home", default=os.environ.get("DAT3M_HOME", "/opt/Dat3M"))
    ap.add_argument("--timeout", type=int, default=600, help="per-invocation timeout in seconds")
    ap.add_argument("--tests", nargs="*", help="restrict to these test names, e.g. figure-5-a")
    args = ap.parse_args()

    jar = Path(args.dat3m_home) / "dartagnan" / "target" / "dartagnan.jar"
    if not jar.is_file():
        sys.exit(f"dartagnan.jar not found at {jar}; set --dat3m-home or DAT3M_HOME")

    tests = sorted((ROOT / "litmus").glob("figure-*.litmus"), key=figure_sort_key)
    if args.tests:
        wanted = set(args.tests)
        tests = [t for t in tests if t.stem in wanted]
    if not tests:
        sys.exit("no tests selected")

    (ROOT / "results").mkdir(exist_ok=True)
    rows = []
    failures = []
    for test in tests:
        for model_name, model_file in MODELS.items():
            for prop in PROPERTIES:
                status, output = run(jar, ROOT / "cat" / model_file, test, prop, args.timeout)
                print(f"{test.stem:16} {model_name:16} {prop:13} {status}", flush=True)
                rows.append({
                    "test": test.stem,
                    "model": model_name,
                    "property": prop,
                    "result": status,
                })
                if status in ("ERROR", "TIMEOUT"):
                    failures.append((test.stem, model_name, prop, status, output))

    with (ROOT / "results" / "dat3m.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["test", "model", "property", "result"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nwrote {ROOT / 'results' / 'dat3m.csv'} ({len(rows)} rows)")

    for test, model, prop, status, output in failures:
        print(f"\n--- {status}: {test} / {model} / {prop} ---\n{output}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
