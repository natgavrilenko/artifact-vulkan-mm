#!/bin/sh
# Run both Alloy models over their litmus suites.
#
# Each tests/*.test file carries its own expected results (NOSOLUTION /
# SATISFIABLE, optionally under NOCHAINS for the no-chains model variant),
# so the Makefile checks itself: it generates a .ref file per test and diffs
# Alloy's answer against it.  A mismatch is printed as "Test ... failed".
#
# Usage: scripts/run-alloy.sh [make arguments]
#   ALLOY_JAR  path to org.alloytools.alloy.dist.jar (Alloy 5.1.0)

set -e
root=$(cd "$(dirname "$0")/.." && pwd)
: "${ALLOY_JAR:=$root/tools/org.alloytools.alloy.dist.jar}"

if [ ! -f "$ALLOY_JAR" ]; then
    echo "Alloy jar not found at $ALLOY_JAR; set ALLOY_JAR or run scripts/fetch-tools.sh" >&2
    exit 1
fi

status=0
for model in original proposed; do
    echo "===== $model model ====="
    log=$(mktemp)
    ( cd "$root/alloy/$model" && make ALLOY_JAR="$ALLOY_JAR" "$@" runtests ) 2>/dev/null | tee "$log"
    # make swallows the exit status of the per-test diff, so detect failures in its output
    if grep -q "failed" "$log"; then
        echo "FAILURES in the $model model:"
        grep "failed" "$log"
        status=1
    else
        echo "all $model tests matched their expected results"
    fi
    rm -f "$log"
done
exit $status
