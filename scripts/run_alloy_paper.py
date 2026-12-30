#!/usr/bin/env python3
import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import alloy
from common import block, figure_sort_key, output

SUITE = "paper"
PART_RE = re.compile(r"_(assertion(_\d+)?|race)$")


def figures(tests):
    grouped = {}
    for test in tests:
        grouped.setdefault(PART_RE.sub("", test.stem), []).append(test)
    return list(grouped.items())


def annotate(test, assertions, verdicts):
    answers = {}
    for model, model_verdicts in verdicts.items():
        for position, assertion in enumerate(alloy.applicable(assertions, model)):
            answers.setdefault(assertion.index, []).append(
                model_verdicts[position] if position < len(model_verdicts) else None)

    lines = test.read_text().replace("\r\n", "\n").strip("\n").split("\n")
    first = next(n for n, line in enumerate(lines) if alloy.VERDICT_RE.match(line))
    program = lines[:first]
    while program and not program[-1].strip():
        program.pop()

    width = max(len(a.text) for a in assertions)
    answered, passed, index = [], True, 0
    for line in lines[first:]:
        if not alloy.VERDICT_RE.match(line):
            answered.append(line)
            continue
        assertion = assertions[index]
        index += 1
        got = answers.get(assertion.index, [])
        verdict = "Fail (no verdict)" if not got or None in got \
            else "Pass" if all(g == assertion.verdict for g in got) else "Fail"
        passed = passed and verdict == "Pass"
        answered.append(f"{assertion.text:<{width}} // {verdict}")
    return program, answered, passed


def pinning(base, program):
    if len(base) != len(program):
        return None
    changed = [line for was, line in zip(base, program) if was != line]
    return "; ".join(changed) if 0 < len(changed) <= 2 else None


def main():
    ap = argparse.ArgumentParser(
        description="Report both models' verdicts on the paper's figures")
    ap.parse_args()

    jar = alloy.find_jar()
    alloy.prepare(SUITE)
    tests = sorted(alloy.find_tests(SUITE), key=figure_sort_key)
    if not tests:
        sys.exit("no tests selected")
    grouped = figures(tests)

    with output(Path(__file__).stem) as out:
        print(f"Paper Alloy suite: {len(grouped)} tests", flush=True)

        passed = 0
        with ThreadPoolExecutor(max_workers=len(alloy.MODELS)) as pool:
            for n, (figure, parts) in enumerate(grouped, 1):
                base = next((t for t in parts if t.stem.endswith("_race")), parts[0])
                ordered = [base] + [t for t in parts if t is not base]
                answered, programs, figure_passed = {}, {}, True
                for test in ordered:
                    running = {model: pool.submit(alloy.verdicts_for, SUITE, test, model, jar)
                               for model in alloy.MODELS}
                    assertions = alloy.read_test(test)
                    verdicts = {}
                    for model, future in running.items():
                        verdicts[model], printed = future.result()
                        out.record(f"===== {test.name} [{model}]\n{printed}\n")
                    programs[test], answered[test], part_passed = annotate(
                        test, assertions, verdicts)
                    figure_passed = figure_passed and part_passed

                sections = [(None, "\n".join(programs[base]))]
                for test in ordered:
                    label = test.stem[len(figure) + 1:].replace("_", " ")
                    body = answered[test]
                    if test is not base:
                        pinned = pinning(programs[base], programs[test])
                        if pinned:
                            label += f" ({pinned})"
                        else:
                            body = programs[test] + [""] + body
                    sections.append((label, "\n".join(body)))
                sections = [(label, body + "\n" if number < len(sections) else body)
                            for number, (label, body) in enumerate(sections, 1)]
                print("\n" + block(n, len(grouped), figure, sections, plain=4), flush=True)
                passed += figure_passed

        print()
        return out.finished(0 if passed == len(grouped) else 1, passed, len(grouped))


if __name__ == "__main__":
    sys.exit(main())
