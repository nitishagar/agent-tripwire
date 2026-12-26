#!/usr/bin/env python3
"""Read a decoy event log on stdin and print one line per device that went deep enough since the last run.

  ssh decoy-host cat agent-tripwire/events.jsonl | python3 alert.py --state seen.json

Default is depth 3 (log in): ordinary network scans never get past depth 2. Only fixed fields are
printed, never text a client sent, so the output is safe to pass to another program."""
import argparse, json, os, sys

NAMES = {1: "connected to", 2: "looked at", 3: "tried to log in to", 4: "tried to use"}
SERVICES = {"nas": "the fake NAS", "models": "the fake model server", "tools": "the fake tool server"}


def new_alerts(lines, last, min_depth):
    worst, newest = {}, last
    for line in lines:
        try:
            e = json.loads(line); ts, depth = float(e["ts"]), int(e["depth"])
        except (ValueError, KeyError, TypeError):
            continue                                    # half-written last line
        if ts <= last: continue
        newest = max(newest, ts)
        if depth >= min_depth and depth in NAMES and e.get("service") in SERVICES:
            key = str(e.get("peer"))[:16], e["service"]
            worst[key] = max(worst.get(key, 0), depth)
    return [f"{peer} {NAMES[d]} {SERVICES[s]}" for (peer, s), d in sorted(worst.items())], newest


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--state", required=True); p.add_argument("--min-depth", type=int, default=3)
    a = p.parse_args()
    last = json.load(open(a.state))["last"] if os.path.exists(a.state) else 0
    out, newest = new_alerts(sys.stdin, last, a.min_depth)
    if out: print("\n".join(out), flush=True)
    with open(a.state + ".tmp", "w") as f: json.dump({"last": newest}, f)
    os.replace(a.state + ".tmp", a.state)
