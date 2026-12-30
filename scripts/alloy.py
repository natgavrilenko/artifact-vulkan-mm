import os
import re
import shutil
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

from common import ROOT

ALLOY = ROOT / "alloy"
LITMUS = ALLOY / "build" / "litmus.exe"
RUNNER = ALLOY / "build" / "RunCommandLine.class"

TESTS = {
    "paper": ALLOY / "tests",
    "suite": ROOT / "third-party" / "Vulkan-MemoryModel" / "alloy" / "tests",
}

MODELS = ("original", "proposed")
MODEL_WORDS = {"ORIGINAL": "original", "PROPOSED": "proposed"}
VERDICT_RE = re.compile(r"^(SATISFIABLE|NOSOLUTION)\b")

Assertion = namedtuple("Assertion", "index verdict models text")


def build_dir(suite):
    return ALLOY / "build" / suite


def find_jar():
    jar = Path(os.environ.get("ALLOY_JAR")
               or ROOT / "third-party" / "alloy" / "org.alloytools.alloy.dist.jar")
    if not jar.is_file():
        sys.exit(f"Alloy jar not found at {jar}; set ALLOY_JAR to the Alloy 5.1.0 jar, "
                 f"or run scripts/fetch_third_party.py")
    return jar.resolve()


def find_tests(suite):
    directory = TESTS[suite]
    if not directory.is_dir():
        sys.exit(f"{directory} not found; run scripts/fetch_third_party.py first")
    tests = sorted(directory.glob("*.test"))
    if not tests:
        sys.exit(f"no tests in {directory}")
    return tests


def prepare(suite):
    for program in (LITMUS, RUNNER):
        if not program.is_file():
            sys.exit(f"{program} not found; build it with: make -C {ALLOY}")
    directory = build_dir(suite)
    directory.mkdir(parents=True, exist_ok=True)
    for model in MODELS:
        shutil.copy(ALLOY / "models" / f"vulkan_{model}.als", directory)
    return directory


def read_test(path):
    assertions = []
    for line in path.read_text().replace("\r\n", "\n").split("\n"):
        verdict = VERDICT_RE.match(line)
        if not verdict:
            continue
        words = line.split()
        named = tuple(MODEL_WORDS[word] for word in words if word in MODEL_WORDS)
        assertions.append(Assertion(
            index=len(assertions),
            verdict=verdict.group(1),
            models=named or MODELS,
            text=line.strip(),
        ))
    return assertions


def applicable(assertions, model):
    return [a for a in assertions if model in a.models]


def generate(suite, test, model):
    command = [str(LITMUS), test.name, str(TESTS[suite]), str(build_dir(suite)), model]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f"litmus.exe failed on {test.name} [{model}]:\n{done.stdout}{done.stderr}")
    return build_dir(suite) / f"{test.name}.{model}.gen", done.stdout + done.stderr


def verdicts_for(suite, test, model, jar):
    generated, translated = generate(suite, test, model)
    command = ["java", "-cp", f"{jar}{os.pathsep}{RUNNER.parent}", "RunCommandLine",
               str(generated)]
    verdicts, printed = [], [translated]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, cwd=ALLOY) as alloy:
        for line in alloy.stdout:
            printed.append(line)
            if VERDICT_RE.match(line):
                verdicts.append(line.strip())
    if alloy.returncode != 0:
        sys.exit(f"Alloy failed on {generated.name}:\n" + "".join(printed[-20:]))
    return verdicts, "".join(printed)
