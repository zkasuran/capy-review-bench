#!/usr/bin/env python3
"""Run Capy's review API on every pull request of this repository and save the findings.

  bench.py review [--tier medium] [--only 1 2 3]    start a review per PR and wait for it
  bench.py show                                      print the findings per PR

The key comes from CAPY_API_KEY and is never printed or stored. Standard library only.
runs/state.json maps each case id to its PR number and head commit.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "..", "runs")
REPO = os.environ.get("BENCH_REPO", "zkasuran/capy-review-bench")
API = "https://api.capy.ai/api/v1"


def capy(method, path, body=None):
    key = os.environ.get("CAPY_API_KEY") or sys.exit("Set CAPY_API_KEY in the environment.")
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "capy-review-bench/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"Capy {method} {path} -> HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300].replace(key, '[key]')}")


def review(tier, only):
    state = json.load(open(os.path.join(RUNS, "state.json")))
    for cid, c in state.items():
        if only and str(c["pr"]) not in only and cid not in only:
            continue
        out = os.path.join(RUNS, f"{cid}-{tier}.json")
        if os.path.exists(out) and json.load(open(out))["status"] == "completed":
            continue
        s = capy("POST", "/reviews", {"repo": REPO, "prNumber": c["pr"], "tier": tier, "headSha": c["head"],
                                      "idempotencyKey": f"bench-{cid}-{tier}"})
        rid, rnd = s["requestId"], None
        for _ in range(120):
            time.sleep(10)
            rnd = capy("GET", f"/reviews/rounds/{rid}")
            if rnd["status"] in ("completed", "failed", "stale"):
                break
        json.dump(rnd, open(out, "w"), indent=1)
        issues = [f for f in rnd["findings"] if f.get("kind") == "issue"]
        print(f"{cid} PR#{c['pr']} {c['kind']:7} {rnd['status']:9} {len(issues)} issue(s) {len(rnd['findings']) - len(issues)} note(s) {rnd.get('failureReason') or ''}", flush=True)
        if rnd["status"] == "failed" and rnd.get("failureReason") == "insufficient_credits":
            sys.exit("Out of credits; stopped.")


def show(tier):
    state = json.load(open(os.path.join(RUNS, "state.json")))
    for cid, c in state.items():
        p = os.path.join(RUNS, f"{cid}-{tier}.json")
        if not os.path.exists(p):
            continue
        rnd = json.load(open(p))
        print(f"\n== {cid} PR#{c['pr']} ({c['kind']}) {rnd['status']}: {c['title']}")
        for f in rnd["findings"]:
            print(f"  {f['kind']:5} {str(f['severity']):6} {str(f['category']):15} {f['file']}:{f['line']}  {f['summary'][:130]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["review", "show"])
    ap.add_argument("--tier", default="medium", choices=["low", "medium", "high"])
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    review(a.tier, a.only) if a.cmd == "review" else show(a.tier)
