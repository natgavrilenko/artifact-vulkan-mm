#!/bin/sh
# Download Alloy 5.1.0 into tools/ for running outside the Docker image.
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
url=https://github.com/AlloyTools/org.alloytools.alloy/releases/download/v5.1.0/org.alloytools.alloy.dist.jar
sha=a3b43e8ec9967947aea2d5101bd96b3c4eb0d81eb3dc9bba41cc9649349c690a

mkdir -p "$root/tools"
curl -fsSL -o "$root/tools/org.alloytools.alloy.dist.jar" "$url"
echo "$sha  $root/tools/org.alloytools.alloy.dist.jar" | sha256sum -c -
