#!/usr/bin/env python3
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dat3m
from common import ROOT, block, output

OVERRIDES = ROOT / "cat" / "suite.overrides"
PROPERTY_KEYS = {name: prop for prop, name in dat3m.PROPERTY_NAMES.items()}
RESOURCES = "dartagnan/src/test/resources"

EXPECTED_CSV = {
    ("program_spec", False): "VULKAN-Assertions-expected.csv",
    ("program_spec", True): "VULKAN-Assertions-Chains-expected.csv",
    ("cat_spec", False): "VULKAN-Races-expected.csv",
    ("cat_spec", True): "VULKAN-Races-Chains-expected.csv",
}


def test_resource(path, name):
    resource = path / RESOURCES / name
    if not resource.is_file():
        return None
    return [line for line in resource.read_text().splitlines()
            if line.strip() and not line.startswith("//")]


def load_expected(path):
    expected = {}
    for (prop, chains), name in EXPECTED_CSV.items():
        for line in test_resource(path, name) or []:
            fields = [field.strip() for field in line.split(",")]
            if len(fields) != 2 or fields[1] not in ("0", "1"):
                sys.exit(f"{path / RESOURCES / name}: expected <test>,<0 or 1>: {line}")
            expected[(fields[0], prop, chains)] = "PASS" if fields[1] == "1" else "FAIL"
    return expected


def load_skip(path):
    return {line.split(",")[0].strip()
            for line in test_resource(path, "dartagnan-skip.csv") or []}


def parse_overrides(path):
    overrides = {}
    if not path.is_file():
        return overrides
    for line in path.read_text().split("\n"):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        fields = line.split()
        if len(fields) != 6 or fields[4] != "->":
            sys.exit(f"{path}: expected <test> <property> <chains> <verdict> -> "
                     f"<verdict>: {line}")
        test, name, chains, was, _, becomes = fields
        if name not in PROPERTY_KEYS or chains not in dat3m.CHAINS.values() \
                or {was, becomes} - {"PASS", "FAIL"} or was == becomes:
            sys.exit(f"{path}: cannot read this line: {line}")
        overrides[(test, PROPERTY_KEYS[name], chains == "chains")] = (was, becomes)
    return overrides




def collect(home, skip, stated):
    base = home / "litmus" / "VULKAN"
    if not base.is_dir():
        sys.exit(f"{base} not found; is the Dat3M checkout complete?")
    tests = sorted(p for p in base.rglob("*.litmus")
                   if str(p.relative_to(home)) not in skip)
    return [t for t in tests if combinations(home, t, stated)]


def combinations(home, test, stated):
    return [(prop, chains) for prop in dat3m.PROPERTIES for chains in dat3m.CHAINS
            if (str(test.relative_to(home)), prop, chains) in stated]


def models_for(chains):
    return tuple(m for m in dat3m.REPORT_MODELS if dat3m.MODELS[m].chains == chains)


def check_overrides(home, base, tests, stated, overrides):
    planned = {(str(test.relative_to(base)), prop, chains):
               stated[(str(test.relative_to(home)), prop, chains)]
               for test in tests for prop, chains in combinations(home, test, stated)}
    for (name, prop, chains), (was, _) in sorted(overrides.items()):
        where = f"{name} {dat3m.PROPERTY_NAMES[prop]} {dat3m.CHAINS[chains]}"
        if (name, prop, chains) not in planned:
            sys.exit(f"{OVERRIDES}: {where} has no stated result to replace")
        if planned[(name, prop, chains)] != was:
            sys.exit(f"{OVERRIDES}: {where} replaces {was}, but Dat3M now states "
                     f"{planned[(name, prop, chains)]}")


def main():
    ap = argparse.ArgumentParser(description="Check both models against the Dat3M litmus suite")
    dat3m.add_common_arguments(ap)
    args = ap.parse_args()

    home = dat3m.home()
    jar = dat3m.find_jar(home)
    base = home / "litmus" / "VULKAN"
    stated = load_expected(home)
    overrides = parse_overrides(OVERRIDES)
    tests = collect(home, load_skip(home), stated)
    if not tests:
        sys.exit("no tests selected")
    check_overrides(home, base, tests, stated, overrides)

    with output(Path(__file__).stem) as out:
        print(f"Dat3M Vulkan litmus suite: {len(tests)} tests")

        passed = 0
        mismatches, failures = 0, []
        with ThreadPoolExecutor(max_workers=dat3m.JOBS) as pool:
            for n, test in enumerate(tests, 1):
                name = str(test.relative_to(base))
                wanted = combinations(home, test, stated)
                test_passed, sections = True, []
                running = {(prop, chains, model): pool.submit(
                               dat3m.run, jar, dat3m.MODELS[model].cat, test, prop, args.timeout)
                           for prop, chains in wanted for model in models_for(chains)}
                for prop in dat3m.PROPERTIES:
                    answered = []
                    for model in dat3m.REPORT_MODELS:
                        chains = dat3m.MODELS[model].chains
                        if (prop, chains) not in wanted:
                            continue
                        status, printed = running[(prop, chains, model)].result()
                        out.record(f"===== {name} / {dat3m.PROPERTY_NAMES[prop]} / "
                                   f"{dat3m.MODELS[model].label} -> {status}\n{printed}\n")
                        expected = stated[(str(test.relative_to(home)), prop, chains)]
                        override = overrides.get((name, prop, chains)) \
                            if dat3m.MODELS[model].family == "proposed" else None
                        if override:
                            expected = override[1]
                        mismatches += expected != status
                        test_passed = test_passed and expected == status
                        if status in ("ERROR", "TIMEOUT"):
                            failures.append((name, prop, model, status))
                            test_passed = False
                        answered.append((model, dat3m.verdict(prop, expected),
                                         dat3m.verdict(prop, status), bool(override)))
                    if answered:
                        width = max(len(stated_word) for _, stated_word, _, _ in answered)
                        sections.append((dat3m.PROPERTY_LABELS[prop], "\n".join(
                            dat3m.result_line(model, stated_word, answer, width, overridden)
                            for model, stated_word, answer, overridden in answered)))
                sections = [(label, body + "\n" if number < len(sections) else body)
                            for number, (label, body) in enumerate(sections, 1)]
                print("\n" + block(n, len(tests), name, sections), flush=True)
                passed += test_passed

        print()
        notes = []
        if overrides:
            notes.append(f"For {len({name for name, _, _ in overrides})} tests, expectations "
                         f"are overridden in {OVERRIDES.relative_to(ROOT)}")

        if failures:
            print("\nVerifications that produced no verdict:", file=sys.stderr)
            for name, prop, model, status in failures:
                print(f"  {status}: {name} / {prop} / {model}", file=sys.stderr)
        return out.finished(1 if failures or mismatches else 0, passed, len(tests), notes)


if __name__ == "__main__":
    sys.exit(main())
