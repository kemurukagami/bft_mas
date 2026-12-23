#!/bin/bash
# One archive with what a member's or the orchestrator's machine needs (no keys, no E1 logs):  ./pack.sh [OUT.tgz]
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"
OUT="$(realpath -m "${1:-$HERE/distributed_bft.tgz}")"
cd "$ROOT"
tar -czf "$OUT" --exclude=__pycache__ --transform 's,^prototypes/,,;s,^,distributed/,' src pyproject.toml README.md \
    prototypes/distributed_bft/{common,node,orchestrate,register,make_deployment,report}.py prototypes/distributed_bft/problems.json
ls -la "$OUT"
