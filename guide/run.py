"""Sim every variant on a WoWSims Forever version and write docs/results.json + docs/index.html.
    python3 -m guide.run                 # latest WoWSims release; does nothing if the page is already on it
    python3 -m guide.run --force         # re-sim anyway
    python3 -m guide.run --version v1.0.95 --only raid,preraid
"""
import argparse, json, os, re, sys, time
from .data import Data, cli, latest_version, ROOT, ORDER, RACE_NAME
from .sim import Sim, BASE
from .search import Search, FULL
from . import render

OUT = os.path.join(ROOT, "docs", "results.json")

# key, label, what it is, Search options, start from (another key, or "start"/"preraid")
VARIANTS = [
    ("raid", "Raid BiS", "Every item that's in the game, Hyjal Summit fight, Undead.", dict(), "start"),
    ("tier2", "Raid BiS, 2pc tier", "Best 2 Raiments of Conviction pieces (+1% hit), every other slot re-searched.", dict(tier=2), "raid"),
    ("tier4", "Raid BiS, 4pc tier", "Best 4 Raiments of Conviction pieces (+14 spell power), every other slot re-searched.", dict(tier=4), "raid"),
    ("nobiome", "Raid BiS, no area bonus", "For fights outside Hyjal Summit: items' forest and mountain bonuses don't count.", dict(hyjal=False), "raid"),
    ("preraid", "Pre-raid BiS", "No raid drops or tier: dungeons, crafted, reputation, quests, world drops.", dict(preraid=True), "preraid"),
] + [(f"race_{r}", f"Raid BiS, {n}", f"The raid BiS search for a {n} priest (racials, and faction-only items).", dict(race=r), "raid")
     for r, n in RACE_NAME.items() if r != "undead"]

def preraid_start():
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^  (\w+)\s+(.+)$", BASE.split("\ngear:\n")[1].split("\n\n")[0], re.M)}

def detail(D, v, res):
    """The page's rows: per slot the item, its source and enchant, and the next best options."""
    ench_name = {e["effectId"]: e["name"] for e in D.db["enchants"]}
    rows = []
    for sl in ORDER:
        if sl not in res["gear"]:
            continue
        item, _, ench = res["gear"][sl].partition(" + ")
        i = D.names["items"].get(item)
        kind, src = D.source(i)
        e = D.names["enchants"].get(ench, {}).get("effectId") if ench else None
        rows.append({"slot": sl, "id": i, "name": D.item[i]["name"], "q": D.item[i].get("quality", 4), "icon": D.icon(i),
                     "kind": kind, "src": src, **({"ench": ench_name.get(e, ench)} if ench else {}),
                     "next": [{"id": x["id"], "name": D.item[x["id"]]["name"], "q": D.item[x["id"]].get("quality", 4),
                               "icon": D.icon(x["id"]), "src": D.source(x["id"])[1], "delta": x["delta"],
                               **({"oh": D.item[x["oh"]]["name"]} if x.get("oh") else {})}
                              for x in res["next"].get(sl, [])]})
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version"); ap.add_argument("--force", action="store_true"); ap.add_argument("--only")
    a = ap.parse_args()
    ver = a.version or latest_version()
    old = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if old.get("version") == ver and not a.force and not a.only:
        print(f"already on {ver}"); return
    D, S = Data(ver), Sim(cli(ver))
    done = {k: v for k, v in ((x["key"], x) for x in old.get("variants", []))} if a.only else {}
    keep = set(a.only.split(",")) if a.only else None
    results = {}
    for key, label, why, opts, start in VARIANTS:
        if keep and key not in keep:
            if key in done:
                results[key] = done[key]
            continue
        t = time.time()
        print(f"== {key}: {label}", flush=True)
        base = (json.load(open(os.path.join(ROOT, "guide", "start.json"))) if start == "start" else preraid_start()
                if start == "preraid" else results[start]["raw"])
        res = Search(D, S, log=lambda m: print(m, flush=True), **opts).run(base)
        results[key] = {"key": key, "label": label, "why": why, "dps": res["dps"], "pieces": res["pieces"],
                        "race": opts.get("race", "undead"), "hyjal": opts.get("hyjal", True), "preraid": opts.get("preraid", False),
                        "rows": detail(D, key, res), "raw": res["gear"]}
        print(f"   {res['dps']:.1f} in {time.time() - t:.0f}s", flush=True)
    out = {"version": ver, "generated": int(time.time()), "iterations": FULL,
           "variants": [results[k] for k, *_ in VARIANTS if k in results]}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), indent=1)
    render.write(out)
    print("wrote docs/results.json and docs/index.html")

if __name__ == "__main__":
    main()
