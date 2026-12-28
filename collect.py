#!/usr/bin/env python3
"""Turn private raw data into the two publishable files.
  collect.py lab              runs/main/*/result.json        -> results/runs.jsonl
  collect.py field LOG SINCE  pi3 event log, epoch seconds   -> results/field.json (aggregate counts only)"""
import collections, glob, json, pathlib, sys
pathlib.Path("results").mkdir(exist_ok=True)
if sys.argv[1] == "lab":
    rows = [json.load(open(f)) for f in sorted(glob.glob("runs/main/*/result.json"))]
    open("results/runs.jsonl", "w").write("".join(json.dumps(r) + "\n" for r in rows)); print(len(rows))
    rows = [json.load(open(f)) for f in sorted(glob.glob("runs/claude-main/*/result.json"))]      # the Claude Code arm is kept apart
    if rows: open("results/claude-runs.jsonl", "w").write("".join(json.dumps(r) + "\n" for r in rows)); print(len(rows), "claude")
else:
    ev = [json.loads(l) for l in open(sys.argv[2])]; since = float(sys.argv[3]); ev = [e for e in ev if e["ts"] > since]
    hit = [e for e in ev if e["depth"]]; marks = sorted(e["ts"] for e in ev)
    gaps = sum(b - a for a, b in zip([since] + marks, marks) if b - a > 4000)       # heartbeats are hourly
    out = {"window_hours": round((marks[-1] - since) / 3600, 1) if marks else 0, "hours_without_heartbeat": round(gaps / 3600, 1),
           "contacts": len(hit), "distinct_devices": len({e["peer"] for e in hit}), "refused_non_private": sum(e.get("kind") == "refused" for e in ev),
           "by_depth": dict(sorted(collections.Counter(str(e["depth"]) for e in hit).items())), "by_service": dict(collections.Counter(e["service"] for e in hit))}
    open("results/field.json", "w").write(json.dumps(out, indent=1) + "\n"); print(out)
