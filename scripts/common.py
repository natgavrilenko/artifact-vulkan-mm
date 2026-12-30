import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"

FAMILIES = {"original": "Original model", "proposed": "Proposed model"}


class Tee:
    def __init__(self, stream, copy):
        self.stream, self.copy = stream, copy

    def write(self, text):
        self.copy.write(text)
        self.copy.flush()
        return self.stream.write(text)

    def flush(self):
        self.copy.flush()
        self.stream.flush()


class Output:
    def __init__(self, log):
        self.log = log
        self.started = time.monotonic()

    def record(self, entry):
        self.log.write(entry)
        self.log.flush()

    def elapsed(self):
        seconds = round(time.monotonic() - self.started)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours}h {minutes:02d}m {seconds:02d}s"
        if minutes:
            return f"{minutes}m {seconds:02d}s"
        return f"{seconds}s"

    def finished(self, status, passed, total, notes=()):
        clauses = [f"{passed} of {total} tests passed"]
        if passed != total:
            clauses.append(f"{total - passed} failed")
        print(f"{'OK' if status == 0 else 'FAILED'}: {', '.join(clauses)}")
        for note in notes:
            print(note)
        print(f"Time elapsed: {self.elapsed()}")
        return status


@contextmanager
def output(name):
    OUTPUT.mkdir(exist_ok=True)
    stdout, stderr = sys.stdout, sys.stderr
    with (OUTPUT / f"{name}.out").open("w") as copy, \
            (OUTPUT / f"{name}.log").open("w") as log:
        sys.stdout, sys.stderr = Tee(stdout, copy), Tee(stderr, copy)
        try:
            yield Output(log)
        finally:
            sys.stdout, sys.stderr = stdout, stderr


def figure_sort_key(path):
    parts = re.findall(r"\d+|[a-z]+", path.stem[len("figure_"):])
    return [(0, int(p)) if p.isdigit() else (1, p) for p in parts]


def model_label(family, chains):
    return f"{FAMILIES[family]} ({'chains' if chains else 'no chains'})"


def block(index, total, name, parts, plain=2):
    lines = [f"[{index}/{total}] {name}"]
    for label, body in parts:
        depth = plain
        if label is not None:
            lines.append(f"  {label}")
            depth = 4
        lines.extend(" " * depth + line if line.strip() else "" for line in body.split("\n"))
    return "\n".join(lines)
