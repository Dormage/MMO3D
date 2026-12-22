#!/bin/sh
# Online clients use the Rust backend by default. The Java implementation is
# retained as the reference server and runs through server/run-java.sh.
set -eu
cd "$(dirname "$0")/.."
exec ./backend_v2/run.sh "$@"
