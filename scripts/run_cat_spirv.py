#!/usr/bin/env python3
import argparse
import re
import sys
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import dat3m
from common import block, output

TESTS_JAVA = "dartagnan/src/test/java/com/dat3m/dartagnan/spirv/vulkan"
RESOURCES = "dartagnan/src/test/resources"
SUPER_RE = re.compile(r'super\(\s*"([^"]+)"\s*\+\s*file\s*,\s*(\w+)\s*,\s*expected\s*\)')
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT_RE = re.compile(r"//.*$", re.M)
ENTRY_RE = re.compile(r'\{\s*"([^"]+\.spvasm)"\s*,\s*(.*?)(PASS|FAIL|UNKNOWN)\s*\}')
FILTER_RE = re.compile(r'IGNORE_FILTER_SPECIFICATION\s*,\s*("true"|"false"'
                       r'|Boolean\.toString\(!(\w+)\))')
PROPERTY_OF = {"RacesTest": "cat_spec", "AssertionsTest": "program_spec"}

Case = namedtuple("Case", "program bound expected filtered")


def collect(home):
    directory = home / TESTS_JAVA
    if not directory.is_dir():
        sys.exit(f"{directory} not found; is the Dat3M checkout complete?")
    programs = {}
    for java in sorted(directory.glob("*Test.java")):
        prop = next((p for suffix, p in PROPERTY_OF.items() if java.stem.endswith(suffix)), None)
        if prop is None or java.stem.startswith("Abstract"):
            continue
        text = LINE_COMMENT_RE.sub("", BLOCK_COMMENT_RE.sub("", java.read_text()))
        stated = SUPER_RE.search(text)
        if not stated:
            print(f"  skipping {java.stem}: no program path found", file=sys.stderr)
            continue
        prefix, stated_bound = stated.groups()
        ignored = FILTER_RE.search(text)
        if "IGNORE_FILTER_SPECIFICATION" in text and not ignored:
            sys.exit(f"{java.stem}: cannot read how it sets {dat3m.IGNORE_FILTER}")
        stated_filter = not (ignored and ignored.group(1) == '"true"')
        for program, fields, expected in ENTRY_RE.findall(text):
            bound = int(stated_bound) if stated_bound.isdigit() else None
            filtered = stated_filter
            for field in (f.strip() for f in fields.split(",") if f.strip()):
                if field.isdigit():
                    bound = int(field)
                elif field in ("true", "false") and ignored and ignored.group(2):
                    filtered = field == "true"
                else:
                    sys.exit(f"{java.stem}: cannot read what {field} states for {program}")
            if bound is None:
                sys.exit(f"{java.stem}: no bound stated for {program}")
            path = prefix + program
            name = path.removeprefix("spirv/vulkan/")
            programs.setdefault(name, {}).setdefault(prop, []).append(Case(
                home / RESOURCES / path, bound, expected, filtered))
    return dict(sorted(programs.items()))


def main():
    ap = argparse.ArgumentParser(description="Check both models against the Dat3M SPIR-V suite")
    dat3m.add_common_arguments(ap)
    args = ap.parse_args()

    home = dat3m.home()
    jar = dat3m.find_jar(home)
    programs = collect(home)
    missing = [case.program for cases in programs.values() for stated in cases.values()
               for case in stated if not case.program.is_file()]
    if missing:
        sys.exit(f"{len(missing)} programs named by the test classes are not in the "
                 f"checkout, first: {missing[0]}")
    if not programs:
        sys.exit("no programs selected")

    with output(Path(__file__).stem) as out:
        print(f"Dat3M Vulkan SPIR-V suite: {len(programs)} tests")

        passed, mismatches, failures = 0, 0, []
        with ThreadPoolExecutor(max_workers=dat3m.JOBS) as pool:
            for n, (name, cases) in enumerate(programs.items(), 1):
                running = {(prop, index, model): pool.submit(
                               dat3m.run, jar, dat3m.MODELS[model].cat, case.program, prop,
                               args.timeout, case.bound, case.filtered)
                           for prop, stated in cases.items()
                           for index, case in enumerate(stated)
                           for model in dat3m.REPORT_MODELS}
                test_passed, sections = True, []
                for prop in dat3m.PROPERTIES:
                    for index, case in enumerate(cases.get(prop, [])):
                        answered = []
                        details = f"bound {case.bound}"
                        if not case.filtered:
                            details += ", unfiltered"
                        for model in dat3m.REPORT_MODELS:
                            status, printed = running[(prop, index, model)].result()
                            out.record(f"===== {name} / {dat3m.PROPERTY_NAMES[prop]} / "
                                       f"{dat3m.MODELS[model].label} / {details} -> "
                                       f"{status}\n{printed}\n")
                            mismatches += case.expected != status
                            test_passed = test_passed and case.expected == status
                            if status in ("ERROR", "TIMEOUT"):
                                failures.append((name, prop, model, status))
                                test_passed = False
                            answered.append((model, dat3m.verdict(prop, case.expected),
                                             dat3m.verdict(prop, status)))
                        width = max(len(stated) for _, stated, _ in answered)
                        sections.append((f"{dat3m.PROPERTY_LABELS[prop]} ({details})",
                                         "\n".join(dat3m.result_line(model, stated, answer, width)
                                                   for model, stated, answer in answered)))
                sections = [(label, body + "\n" if number < len(sections) else body)
                            for number, (label, body) in enumerate(sections, 1)]
                print("\n" + block(n, len(programs), name, sections), flush=True)
                passed += test_passed

        print()
        if failures:
            print("\nVerifications that produced no verdict:", file=sys.stderr)
            for name, prop, model, status in failures:
                print(f"  {status}: {name} / {prop} / {model}", file=sys.stderr)
        return out.finished(1 if failures or mismatches else 0, passed, len(programs))


if __name__ == "__main__":
    sys.exit(main())
