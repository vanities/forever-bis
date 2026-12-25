"""Sim every variant of every build on a WoWSims Forever version: <site>/<build>/results.json, then the pages.
    python3 -m guide.run                       # latest WoWSims release; skips builds already on it
    python3 -m guide.run --force               # re-sim anyway
    python3 -m guide.run --spec mage-fire,warrior-fury --only raid,preraid --version v1.0.128
    python3 -m guide.run --list                # the builds, as JSON (the workflow's matrix)
"""
import argparse, json, os, re, shutil, sys, time
from .data import Data, cli, latest_version, excluded, ROOT, SITE, DATA, OLD, ORDER
from .specs import SPECS, BY_KEY, CLASSES, FACTION, RACE_NAME
from .sim import Sim, base_gear, CACHE
from . import search
from .search import Search
from . import render

REV = 4      # bump when what gets searched changes (the drop list, the rules): every build is re-simmed

def out_path(key):
    return os.path.join(SITE, key, "results.json")

def variants(sp, D):
    """key, label, what it is, Search options, start from (another key; "base": the preset's gear; "best": the
    highest-simming of the no-tier and forced-tier sets). In page order; RUN_FIRST is the order they're simmed in."""
    race, tier = sp["race"], sp["tier"]
    vs = [("raid", "Best in slot", f"The highest-simming set of every item that's in the game, Hyjal Summit fight, {RACE_NAME[race]}.", dict(), "best"),
          ("notier", "No raid tier", "For when you have no tier tokens. The crafted pieces of the set are allowed.", dict(tokens=False), "base")]
    for n in (2, 4):
        if len(D.tier) >= n:
            vs.append((f"tier{n}", f"{n}pc raid tier", f"Exactly {n} raid pieces of {tier}, every other slot re-searched.", dict(tier=n), "notier"))
    vs += [("nobiome", "Best in slot, no area bonus", "For fights outside Hyjal Summit: items' forest and mountain bonuses don't count.", dict(hyjal=False), "raid"),
           ("preraid", "Pre-raid BiS", "No raid drops or tier: dungeons, crafted, reputation, quests, world drops.", dict(preraid=True), "base")]
    for r in CLASSES[sp["cls"]]["races"]:
        if r != race:
            vs.append((f"race_{r}", f"Best in slot, {RACE_NAME[r]}", f"The best-in-slot search for a {RACE_NAME[r]} (racials, and faction-only items).", dict(race=r), "raid"))
    return vs

RUN_FIRST = ("notier", "tier2", "tier4", "raid")      # the best-in-slot search starts from the best of the three before it

def detail(D, res):
    """The page's rows: per slot the item, its source and enchant, and the next best options."""
    ench_name = {e["effectId"]: e["name"] for e in D.db["enchants"]}
    def one(i):
        return {"id": i, "name": D.item[i]["name"], "q": D.item[i].get("quality", 4), "icon": D.icon(i)}
    rows = []
    for sl in ORDER:
        if sl not in res["gear"]:
            continue
        item, _, ench = res["gear"][sl].partition(" + ")
        i = D.names["items"].get(item.split(" ")[0])
        if i not in D.item:
            continue
        kind, src = D.source(i)
        e = D.names["enchants"].get(ench, {}).get("effectId") if ench else None
        rows.append({"slot": sl, **one(i), "kind": kind, "src": src, **({"ench": ench_name.get(e, ench)} if ench else {}),
                     "next": [{**one(x["id"]), "src": D.source(x["id"])[1], "delta": x["delta"],
                               **({"oh": D.item[x["oh"]]["name"]} if x.get("oh") else {})}
                              for x in res["next"].get(sl, [])]})
    return rows

def cores():
    """The CPU cores this process may use (fewer than the machine's under taskset)."""
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:
        return os.cpu_count() or 4

def calibrate(S, sp, log):
    """Pick the iteration count for this build: 20,000, or fewer when its sim is slow (a warlock sim costs 25x a priest's),
    so a whole build fits one CI job. SIM_BUDGET is the CPU seconds one full sim may cost; SIM_FULL overrides."""
    if os.environ.get("SIM_FULL"):
        return search.FULL
    took = []
    for n in (500, 2500):                          # two lengths: the difference leaves out the start-up cost
        t = time.time()
        S.run(base_gear(S.text), race=sp["race"], iters=n, bonus={"stamina": 1})  # bonus: never cached by a real sim
        took.append(time.time() - t)
    per = max(took[1] - took[0], took[1] / 10) * cores() / 2000
    full = int(min(20000, max(3000, float(os.environ.get("SIM_BUDGET", "8")) / per)) // 1000 * 1000)
    search.set_iters(full)
    log(f"   {per * 1000:.2f} CPU ms per iteration -> {full:,} iterations per sim")
    return full

def run_spec(sp, ver, only=None, log=print):
    D, S = Data(ver, sp), Sim(cli(ver), sp["key"])
    t0, deadline, iters = time.time(), float(os.environ.get("SIM_DEADLINE_MIN", "0")) * 60, calibrate(S, sp, log)
    path = out_path(sp["key"])
    old = json.load(open(path)) if os.path.exists(path) else {}
    done = {x["key"]: x for x in old.get("variants", [])} if only and old.get("version") == ver else {}
    start, results, cands = base_gear(S.text), {}, {}
    vs = variants(sp, D)
    for key, label, why, opts, frm in sorted(vs, key=lambda v: RUN_FIRST.index(v[0]) if v[0] in RUN_FIRST else len(RUN_FIRST)):
        if only and key not in only:
            if key in done:
                results[key] = done[key]
            continue
        t = time.time()
        took = [x["secs"] for x in results.values() if x.get("secs")]
        if deadline and took and t - t0 + max(took) > deadline and key != "raid":
            log(f"== {sp['key']} {key}: skipped, out of time"); continue
        log(f"== {sp['key']} {key}: {label}")
        race = opts.pop("race", sp["race"])
        seed = max((results[k] for k in RUN_FIRST[:3] if k in results), key=lambda x: x["dps"], default=None) if frm == "best" else None
        g0 = seed["raw"] if seed else start if frm not in results else results[frm]["raw"]
        # a race search reuses the candidates screened for its faction (the items are the same; racials move the weights)
        reuse = cands.get(FACTION[race]) if key.startswith("race_") else None
        res = Search(D, S, race, log=log, **opts).run(g0, reuse)
        if key == "raid" or (key.startswith("race_") and not reuse):
            cands[FACTION[race]] = res["cands"]
        results[key] = {"key": key, "label": label, "why": why, "dps": res["dps"], "pieces": res["pieces"], "race": race,
                        "hyjal": opts.get("hyjal", True), "preraid": opts.get("preraid", False), "weights": res["weights"],
                        "rows": detail(D, res), "raw": res["gear"], "secs": round(time.time() - t)}
        if seed and seed["dps"] > res["dps"]:            # the search from the best set didn't beat it: that set is the best
            log(f"   keeps {seed['key']}'s set ({seed['dps']:.1f} > {res['dps']:.1f})")
            results[key].update(dps=seed["dps"], rows=seed["rows"], raw=seed["raw"])
        if key == "raid":
            n = sum(r["id"] in D.tier_ids for r in results[key]["rows"])
            results[key]["why"] = why + (f" It has {n} raid tier piece{'s' * (n != 1)}." if n else " No raid tier pieces: they sim lower.")
        log(f"   {res['dps']:.1f} in {time.time() - t:.0f}s")
        out = {"version": ver, "generated": int(time.time()), "iterations": iters, "spec": sp["key"], "excluded": excluded(sp["key"]), "rev": REV,
               "variants": [results[k] for k, *_ in vs if k in results]}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(out, open(path + ".tmp", "w"), indent=1)      # after every set: a job that runs out of time keeps what it has
        os.replace(path + ".tmp", path)
    return out

def stale(key, ver, ours=False):
    """Does this build need a re-sim: a new WoWSims version, or guide/exclude.txt changed in a way that touches it.
    A version the build was checked against and found unaffected by (guide/changes.py) counts as its own.
    ours: leave the version out, so only our own reasons count (never simmed, new rules, the exclude list)."""
    path = out_path(key)
    if not os.path.exists(path):
        return True
    text = open(path).read()
    R = json.loads(text)
    if (not ours and R.get("checked", R.get("version")) != ver) or R.get("rev", 1) != REV:
        return True
    was, now = set(R.get("excluded", [])), set(excluded(key))
    names = {str(n).lower() for n in re.findall(r'"name": "([^"]+)"', text)}
    return bool(was - now) or bool((now - was) & names)      # one came back, or a newly excluded item is on the page

def judge(keys, ver, log=print):
    """Of the builds that are only behind on the WoWSims version: which does the new version change (guide/changes.py)?
    The others are marked as checked against it, and their pages say so. -> the builds still to sim."""
    from . import changes
    by, keep = {}, []
    for k in keys:
        if stale(k, ver, ours=True):
            keep.append(k)                                   # needs a re-sim whatever the version
        else:
            R = json.load(open(out_path(k)))
            by.setdefault(R.get("checked", R["version"]), []).append(k)
    verdict = changes.worth(by, ver, log) if by else {}
    for k, (resim, why) in verdict.items():
        if resim:
            keep.append(k); continue
        path = out_path(k)
        R = json.load(open(path))
        R["checked"], R["checked_why"] = ver, why
        json.dump(R, open(path + ".tmp", "w"), indent=1); os.replace(path + ".tmp", path)
    if verdict:
        render.write_all()
    return [k for k in keys if k in keep]

def prune(ver):
    """Sims are cached per WoWSims version: drop other versions' downloads and their cached sims."""
    mark = os.path.join(CACHE, "VERSION")
    if os.path.isdir(CACHE) and (not os.path.exists(mark) or open(mark).read().strip() != ver):
        shutil.rmtree(CACHE)
    os.makedirs(CACHE, exist_ok=True)
    open(mark, "w").write(ver)
    for d in os.listdir(DATA):
        if d.startswith("v") and d not in (ver, OLD) and os.path.isdir(os.path.join(DATA, d)):
            shutil.rmtree(os.path.join(DATA, d))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version"); ap.add_argument("--force", action="store_true"); ap.add_argument("--only")
    ap.add_argument("--spec"); ap.add_argument("--list", action="store_true"); ap.add_argument("--plan", help="print the version and the builds to sim; a comma list narrows it"); ap.add_argument("--judge", action="store_true", help="with --plan: skip builds a new WoWSims version doesn't change, and mark them checked"); ap.add_argument("--prune", action="store_true", help="delete other versions' downloads and cached sims")
    a = ap.parse_args()
    if a.list:
        print(json.dumps([s["key"] for s in SPECS])); return
    ver = a.version or latest_version()
    if a.plan is not None:      # the daily job's list: the builds to sim (unused ones only when named)
        only = [k.strip() for k in a.plan.split(",") if k.strip()]
        todo = [s["key"] for s in SPECS if (s["key"] in only if only or s["unused"] else True) and (a.force or stale(s["key"], ver))]
        if a.judge and not a.force:
            todo = judge(todo, ver, log=lambda m: print(m, file=sys.stderr, flush=True))
        print("version=" + ver)
        print("builds=" + json.dumps(todo))
        return
    if a.prune:
        prune(ver)
    log = lambda m: print(m, flush=True)   # noqa: E731
    for key in (a.spec.split(",") if a.spec else [s["key"] for s in SPECS]):
        path = out_path(key)
        if not stale(key, ver) and not a.force and not a.only:
            log(f"{key}: already on {ver}"); continue
        run_spec(BY_KEY[key], ver, set(a.only.split(",")) if a.only else None, log)
    render.write_all()
    print("wrote the pages")

if __name__ == "__main__":
    main()
