# Race Result Reconciler

A race secretary gets one result from an independent timer and judge. The synthetic replay completes matching pairs, emits a partial result at the deadline, and ignores a late part for an already released race.

[Run and verify the demo](#run-and-verify-the-demo).

## Run and verify the demo

Use CPython 3.12.x and a POSIX shell with `mktemp` and `diff`. Verified on Linux with CPython 3.12.3. In a Bash shell, start in the repository root.
The zipapp is installed as an executable in a temporary directory, and the
demo calls it from that directory.

```bash
set -euo pipefail
project=$(pwd)
demo_dir=$(mktemp -d)
trap 'rm -rf -- "$demo_dir"' EXIT
tool="$demo_dir/race-result-reconciler"
python3.12 -B -m zipapp src -p '/usr/bin/env python3.12' -o "$tool"
cd "$demo_dir"
"$tool" "$project/examples/events.csv" --wait 4 | diff -u "$project/examples/expected.json" -
cd "$project"
python3.12 -B -m unittest discover -s tests -v
```

The comparison prints nothing. R1 and R2 have complete results. R3 expires at second 7 without a judge and remains a single result after its late judge mark.

## Why each race has its own deadline

Matching by arrival order can combine parts from different races. The [reconciler](src/__main__.py) gives each race its own deadline and stores at most one part per source. A race closes at the deadline, and a later arrival for that ID leaves the result intact. In a finite replay, EOF advances pending deadlines. The [tests](tests/test_cli.py) reverse event arrival and exercise the exact deadline boundary.
