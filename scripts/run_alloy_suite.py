#!/usr/bin/env python3
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import alloy
from common import ROOT, output

SUITE = "suite"
OVERRIDES = alloy.ALLOY / "suite.overrides"


def parse_overrides(path):
    overrides, stated = {}, None
    if not path.is_file():
        return overrides
    for line in path.read_text().split("\n"):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        if not line.startswith("->"):
            if stated:
                sys.exit(f"{path}: no replacement for: {' '.join(stated)}")
            if " " not in line:
                sys.exit(f"{path}: expected a test name and an assertion: {line}")
            stated = line.split(None, 1)
            continue
        if not stated:
            sys.exit(f"{path}: a replacement with nothing to replace: {line}")
        test, assertion = stated
        stated = None
        replacement = line[2:].strip()
        was, becomes = alloy.VERDICT_RE.match(assertion), alloy.VERDICT_RE.match(replacement)
        if not was or not becomes or was.group(1) == becomes.group(1) \
                or assertion[was.end():].strip() != replacement[becomes.end():].strip():
            sys.exit(f"{path}: a replacement states more than a verdict: {replacement}")
        overrides[(test, assertion)] = becomes.group(1)
    if stated:
        sys.exit(f"{path}: no replacement for: {' '.join(stated)}")
    return overrides


def check_overrides(tests, overrides):
    stated = {(test.name, assertion.text) for test in tests
              for assertion in alloy.applicable(alloy.read_test(test), "proposed")}
    unknown = sorted(set(overrides) - stated)
    if unknown:
        test, assertion = unknown[0]
        sys.exit(f"{OVERRIDES}: {test} states no assertion {assertion}")


def main():
    ap = argparse.ArgumentParser(
        description="Check both models against the Alloy litmus suite")
    ap.parse_args()

    jar = alloy.find_jar()
    alloy.prepare(SUITE)
    overrides = parse_overrides(OVERRIDES)
    tests = alloy.find_tests(SUITE)
    if not tests:
        sys.exit("no tests selected")
    check_overrides(tests, overrides)

    with output(Path(__file__).stem) as out:
        print(f"Khronos Alloy suite: {len(tests)} tests", flush=True)

        passed, failures = 0, 0
        with ThreadPoolExecutor(max_workers=len(alloy.MODELS)) as pool:
            for n, test in enumerate(tests, 1):
                print(f"\n[{n}/{len(tests)}] {test.name}", flush=True)
                running = {model: pool.submit(alloy.verdicts_for, SUITE, test, model, jar)
                           for model in alloy.MODELS}
                assertions = alloy.read_test(test)
                answers, test_passed = {}, True
                for model, future in running.items():
                    answers[model], printed = future.result()
                    out.record(f"===== {test.name} [{model}]\n{printed}\n")
                for model in alloy.MODELS:
                    verdicts = answers[model]
                    problems, overridden = [], False
                    applicable = alloy.applicable(assertions, model)
                    for position, assertion in enumerate(applicable):
                        override = overrides.get((test.name, assertion.text)) \
                            if model == "proposed" else None
                        if override:
                            overridden = True
                        expected = override or assertion.verdict
                        answer = verdicts[position] if position < len(verdicts) else None
                        if answer != expected:
                            problems.append(f"{assertion.text}: "
                                            f"{answer or 'no verdict'}, expected {expected}")
                    test_passed = test_passed and not problems
                    failures += len(problems)
                    status = "Pass" if not problems else f"Fail ({'; '.join(problems)})"
                    if overridden:
                        status += "  (overridden)"
                    print(f"  {model:<8} // {status}", flush=True)
                passed += test_passed

        print()
        notes = []
        if overrides:
            notes.append(f"For {len({test for test, _ in overrides})} tests, expectations are "
                         f"overridden in {OVERRIDES.relative_to(ROOT)}")
        return out.finished(1 if failures else 0, passed, len(tests), notes)


if __name__ == "__main__":
    sys.exit(main())
