#!/usr/bin/env bash
# Two-slot limiter for memory-heavy Godot stages across map workers.
set -u
root="$(cd "$(dirname "$0")/.." && pwd)"
locks=("$root/.path_audit/.heavy1.lock" "$root/.path_audit/.heavy2.lock")
while true; do
  for i in 0 1; do
    lock="${locks[$i]}"
    exec {fd}>"$lock"
    if flock -n "$fd"; then
      "$@"
      rc=$?
      flock -u "$fd"
      exec {fd}>&-
      exit $rc
    fi
    exec {fd}>&-
  done
  sleep 2
done
