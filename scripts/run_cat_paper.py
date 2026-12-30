#!/usr/bin/env python3
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dat3m
from common import FAMILIES, ROOT, block, figure_sort_key, output

TEST_DIR = ROOT / "cat" / "tests"
EXPECTED = ROOT / "cat" / "paper.expected"

# Dartagnan's verdicts in the paper's wording.
BEHAVIOUR = {"PASS": "ALLOWED", "FAIL": "FORBIDDEN"}
RACES = {"PASS": "SAFE", "FAIL": "RACE"}
GROUPS = (("race", "cat_spec", RACES, 1), ("assertion", "program_spec", BEHAVIOUR, 0))


def load_expected(path):
    expected = {}
    for line in path.read_text().split("\n"):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        fields = line.split()
        if len(fields) != 5 or fields[1] not in FAMILIES \
                or fields[2] not in dat3m.CHAINS.values() \
                or fields[3] not in BEHAVIOUR.values() or fields[4] not in RACES.values():
            sys.exit(f"{path}: expected <figure> <{'|'.join(FAMILIES)}> "
                     f"<{'|'.join(dat3m.CHAINS.values())}> <{'|'.join(BEHAVIOUR.values())}> "
                     f"<{'|'.join(RACES.values())}>: {line}")
        figure, family, chains, outcome, race = fields
        expected[(figure, family, chains == "chains")] = (outcome, race)
    return expected


def verdict(status, vocabulary):
    if status is None or status not in vocabulary:
        return status or "no verdict"
    return vocabulary[status]


def render_test(index, total, test, results, expected):
    want, counts = {}, {model: 0 for model in dat3m.REPORT_MODELS}
    for model in dat3m.REPORT_MODELS:
        spec = dat3m.MODELS[model]
        key = (test.stem, spec.family, spec.chains)
        if key not in expected:
            sys.exit(f"{EXPECTED}: nothing stated for {test.stem} {spec.family} "
                     f"{dat3m.CHAINS[spec.chains]}")
        want[model] = expected[key]

    sections = [(None, test.read_text().strip("\n"))]
    for label, prop, vocabulary, position in GROUPS:
        lines, width = [], max(len(want[model][position]) for model in dat3m.REPORT_MODELS)
        for model in dat3m.REPORT_MODELS:
            spec = dat3m.MODELS[model]
            stated = want[model][position]
            got = verdict(results.get((model, prop)), vocabulary)
            counts[model] += stated == got
            answer = "Pass" if stated == got else f"Fail ({got})"
            lines.append(f"{spec.family.upper():<8} {dat3m.CHAINS[spec.chains].upper():<8} "
                         f"{stated:<{width}} // {answer}")
        sections.append((label, "\n".join(lines)))
    sections = [(label, body + "\n" if number < len(sections) else body)
                for number, (label, body) in enumerate(sections, 1)]
    return block(index, total, test.stem, sections), counts


def main():
    ap = argparse.ArgumentParser(
        description="Report both models' verdicts on the paper's figures")
    dat3m.add_common_arguments(ap)
    args = ap.parse_args()

    jar = dat3m.find_jar(dat3m.home())
    expected = load_expected(EXPECTED)
    tests = sorted(TEST_DIR.glob("figure_*.litmus"), key=figure_sort_key)
    if not tests:
        sys.exit(f"no figures in {TEST_DIR}")
    unknown = sorted({figure for figure, _, _ in expected} - {test.stem for test in tests})
    if unknown:
        sys.exit(f"{EXPECTED}: {unknown[0]} is not a figure in {TEST_DIR}")

    with output(Path(__file__).stem) as out:
        print(f"Paper CAT suite: {len(tests)} tests", flush=True)

        passed = 0
        mismatches, failures = 0, []
        with ThreadPoolExecutor(max_workers=dat3m.JOBS) as pool:
            for n, test in enumerate(tests, 1):
                running = {(model, prop): pool.submit(dat3m.run, jar, dat3m.MODELS[model].cat,
                                                      test, prop, args.timeout)
                           for model in dat3m.MODELS for prop in dat3m.PROPERTIES}
                verdicts = {}
                for model in dat3m.MODELS:
                    for prop in dat3m.PROPERTIES:
                        status, printed = running[(model, prop)].result()
                        verdicts[(model, prop)] = status
                        out.record(f"===== {test.stem} / {dat3m.MODELS[model].label} / "
                                   f"{prop} -> {status}\n{printed}\n")
                        if status in ("ERROR", "TIMEOUT"):
                            failures.append((test.stem, model, prop, status))
                report, matched = render_test(n, len(tests), test, verdicts, expected)
                wrong = sum(len(dat3m.PROPERTIES) - correct for correct in matched.values())
                mismatches += wrong
                passed += not wrong
                print("\n" + report, flush=True)

        print()
        for test, model, prop, status in failures:
            print(f"{status}: {test} / {model} / {prop}", file=sys.stderr)
        return out.finished(1 if failures or mismatches else 0, passed, len(tests))


if __name__ == "__main__":
    sys.exit(main())
