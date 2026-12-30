#!/usr/bin/env python3
import hashlib
import shutil
import subprocess
import sys

from common import ROOT

THIRD_PARTY = ROOT / "third-party"

REPOSITORIES = {
    "Vulkan-MemoryModel": (
        "https://github.com/KhronosGroup/Vulkan-MemoryModel.git",
        "894ae9027ce8f66e40d5f79c3eb727e77955aef4",
    ),
    "Dat3M": (
        "https://github.com/hernanponcedeleon/Dat3M.git",
        "7e30c3887323b8afec59ae4f19960901f86fce2d",
    ),
}

ALLOY_JAR = (
    "https://github.com/AlloyTools/org.alloytools.alloy/releases/download/v5.1.0/"
    "org.alloytools.alloy.dist.jar",
    "a3b43e8ec9967947aea2d5101bd96b3c4eb0d81eb3dc9bba41cc9649349c690a",
)


def run(command, **kwargs):
    result = subprocess.run(command, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        sys.exit(f"{' '.join(command)} failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def head_of(path):
    if not (path / ".git").is_dir():
        return None
    try:
        return run(["git", "-C", str(path), "rev-parse", "HEAD"])
    except SystemExit:
        return None


def fetch_repository(name, url, commit):
    path = THIRD_PARTY / name
    if head_of(path) == commit:
        print(f"{name}: already at {commit[:10]}")
        return
    if path.exists():
        print(f"{name}: removing {path}, which is not at {commit[:10]}")
        shutil.rmtree(path)
    print(f"{name}: cloning {url}")
    run(["git", "clone", "--quiet", "--no-checkout", url, str(path)])
    run(["git", "-C", str(path), "checkout", "--quiet", "--detach", commit])
    if head_of(path) != commit:
        sys.exit(f"{name} is not at {commit} after checkout")
    print(f"{name}: at {commit[:10]}")


def fetch_jar():
    url, digest = ALLOY_JAR
    path = THIRD_PARTY / "alloy" / "org.alloytools.alloy.dist.jar"
    if path.is_file() and digest == hashlib.sha256(path.read_bytes()).hexdigest():
        print("Alloy: already present, sha256 verified")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Alloy: downloading {url.rsplit('/', 1)[-1]}")
    run(["curl", "--fail", "--silent", "--show-error", "--location", "-o", str(path), url])
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != digest:
        path.unlink()
        sys.exit(f"Alloy jar sha256 is {got}, expected {digest}")
    print("Alloy: sha256 verified")


def main():
    THIRD_PARTY.mkdir(exist_ok=True)
    print(f"Fetching third-party libraries to {THIRD_PARTY}")
    for name, (url, commit) in REPOSITORIES.items():
        fetch_repository(name, url, commit)
    fetch_jar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
