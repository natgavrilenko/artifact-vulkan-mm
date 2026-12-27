#!/bin/sh
# Run the original and the proposed Alloy model over their litmus suites.
#
# Each tests/*.test file carries its own expected results (NOSOLUTION /
# SATISFIABLE, optionally under NOCHAINS for the no-chains model variant), so
# the Makefile checks itself: it derives a .ref file per test and diffs Alloy's
# answer against it.  A mismatch is printed as "Test ... failed".
#
# Usage: scripts/run-alloy.sh [--tier paper|full] [make arguments]
#
#   --tier paper   only the paper's examples (tests/_figure-*.test)
#   --tier full    the whole suite, the upstream Khronos tests included (default)
#
#   ALLOY_JAR      path to org.alloytools.alloy.dist.jar (Alloy 5.1.0)

set -e
root=$(cd "$(dirname "$0")/.." && pwd)
: "${ALLOY_JAR:=$root/tools/org.alloytools.alloy.dist.jar}"

tier=full
if [ "$1" = "--tier" ]; then
    tier=$2
    shift 2
fi
case $tier in
    paper|full) ;;
    *) echo "unknown tier '$tier'; expected paper or full" >&2; exit 2 ;;
esac

if [ ! -f "$ALLOY_JAR" ]; then
    echo "Alloy jar not found at $ALLOY_JAR; set ALLOY_JAR to the Alloy 5.1.0 jar" >&2
    exit 1
fi

status=0
for model in original proposed; do
    echo "===== $model model, tier $tier ====="
    dir=$root/alloy/$model
    if [ "$tier" = paper ]; then
        # the Makefile's own target list is every tests/*.test; name just the
        # paper's, rather than patching the Makefile away from upstream
        targets=$(cd "$dir" && for t in tests/_figure-*.test; do
            printf '%s.gen ' "$(basename "$t")"
        done)
    else
        targets=runtests
    fi
    log=$(mktemp)
    # shellcheck disable=SC2086
    ( cd "$dir" && make ALLOY_JAR="$ALLOY_JAR" "$@" $targets ) 2>/dev/null | tee "$log"
    # make swallows the exit status of the per-test diff, so detect failures in its output
    if grep -q "failed" "$log"; then
        echo "FAILURES in the $model model:"
        grep "failed" "$log"
        status=1
    else
        echo "all $model tests in tier $tier matched their expected results"
    fi
    rm -f "$log"
done
exit $status
