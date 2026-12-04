#!/usr/bin/env python3
"""Apply each Capy suggestion to its PR branch and run the tests and the typecheck on the result.
Run from a clean main checkout with dependencies installed: python3 scripts/check_suggestions.py"""
import glob, json, os, subprocess

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)

res = {}
for p in sorted(glob.glob("runs/b[0-9][0-9]-medium.json")):
    cid = os.path.basename(p).split("-")[0]
    f = [x for x in json.load(open(p))["findings"] if x["kind"] == "issue"][0]
    if not (f.get("suggestion") or "").strip():
        res[cid] = None
        continue
    sh("git", "checkout", "-q", "-f", "pr/" + cid)
    lines = open(f["file"]).read().split("\n")
    start, end = (f.get("startLine") or f["line"]) - 1, f["line"]
    lines[start:end] = f["suggestion"].rstrip("\n").split("\n")
    open(f["file"], "w").write("\n".join(lines))
    t, c = sh("npx", "vitest", "run"), sh("npx", "tsc", "-p", ".")
    res[cid] = {"tests": t.returncode == 0, "typecheck": c.returncode == 0}
    sh("git", "checkout", "-q", "-f", "--", ".")
    sh("git", "checkout", "-q", "-f", "main")
json.dump(res, open("runs/suggestion-check.json", "w"), indent=1)
with_s = [k for k, v in res.items() if v]
print("findings with a suggestion:", len(with_s), "| tests and typecheck pass after applying it:", sum(1 for k in with_s if res[k]["tests"] and res[k]["typecheck"]))
print({k: v for k, v in res.items()})
