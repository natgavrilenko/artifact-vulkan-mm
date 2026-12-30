import os
import re
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

from common import ROOT, model_label

MODEL_DIR = ROOT / "cat" / "models"

Model = namedtuple("Model", "cat chains family label")
MODELS = {
    "original": Model("vulkan_original.cat", False, "original",
                      model_label("original", False)),
    "original+chains": Model("vulkan_original_chains.cat", True, "original",
                             model_label("original", True)),
    "proposed": Model("vulkan_proposed.cat", False, "proposed",
                      model_label("proposed", False)),
    "proposed+chains": Model("vulkan_proposed_chains.cat", True, "proposed",
                             model_label("proposed", True)),
}
PROPERTIES = ("cat_spec", "program_spec")
REPORT_MODELS = ("original+chains", "original", "proposed+chains", "proposed")
CHAINS = {False: "nochains", True: "chains"}
PROPERTY_NAMES = {"cat_spec": "races", "program_spec": "assertions"}
PROPERTY_LABELS = {"cat_spec": "race", "program_spec": "assertion"}
VERDICTS = {"cat_spec": {"PASS": "SAFE", "FAIL": "RACE"},
            "program_spec": {"PASS": "HOLDS", "FAIL": "VIOLATED"}}
IGNORE_FILTER = "encoding.ignoreFilterSpecification"
JOBS = os.cpu_count() or 1
RESULT_RE = re.compile(r"^Result:\s*(PASS|FAIL|UNKNOWN)\s*$", re.MULTILINE)

def home():
    where = os.environ.get("DAT3M_HOME")
    if not where:
        sys.exit("DAT3M_HOME is not set, run export DAT3M_HOME=$(pwd)/third-party/Dat3M")
    path = Path(where)
    if not path.is_dir():
        sys.exit("DAT3M_HOME is not a directory, run scripts/fetch_third_party.py")
    return path


def find_jar(path):
    jar = path / "dartagnan" / "target" / "dartagnan.jar"
    if not jar.is_file():
        sys.exit(f"{jar} not found; build Dat3M there with: mvn --batch-mode clean install -DskipTests")
    return jar


def run(jar, model, program, prop, timeout, bound=None, filtered=True):
    command = [
        "java", "-jar", str(jar),
        str(program), str(MODEL_DIR / model),
        "--target=vulkan",
        f"--property={prop}",
        "--method=eager",
        f"--cat.include={MODEL_DIR}",
    ]
    if bound is not None:
        command.append(f"--bound={bound}")
    if not filtered:
        command.append(f"--{IGNORE_FILTER}=true")
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT", f"timed out after {timeout}s"
    output = done.stdout + done.stderr
    match = RESULT_RE.search(done.stdout)
    return (match.group(1) if match else "ERROR"), output


def verdict(prop, status):
    return VERDICTS[prop].get(status, status or "no verdict")


def result_line(model, stated, actual, width, overridden=False):
    spec = MODELS[model]
    line = (f"{spec.family.upper():<8} {CHAINS[spec.chains].upper():<8} "
            f"{stated:<{width}} // {'Pass' if stated == actual else f'Fail ({actual})'}")
    if overridden:
        line += "  (overridden)"
    return line


def add_common_arguments(parser):
    parser.add_argument("--timeout", type=int, default=600,
                        help="seconds before one verification is given up on")
