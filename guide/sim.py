"""Run wowsimcli: a gear dict (slot -> "item_slug + enchant_slug") on the base priest file, cached by input hash.
Variants: race, and whether the fight is in Hyjal Summit (Forever's forest/grassland + mountain item bonuses on)."""
import concurrent.futures as cf, hashlib, json, os, re, subprocess
from .data import ROOT

BASE = open(os.path.join(ROOT, "guide", "priest.siml")).read()
CACHE = os.path.join(ROOT, "data", "cache")
WORKERS = int(os.environ.get("SIM_WORKERS", "2"))
NICE = os.environ.get("SIM_CPUS")            # e.g. "13-15" on a desktop: low priority, pinned cores

def make(gear, race="undead", iters=20000, hyjal=True):
    s = re.sub(r"\ngear:\n(?:  .*\n)+", "\ngear:\n" + "".join(f"  {k:10} {v}\n" for k, v in gear.items()), BASE)
    if hyjal:
        s = s.replace("      can_crush)\n", "      can_crush)\n  area_types forest_grassland, mountainous\n  zone_id 16597\n", 1)
    return s.replace("  race human", f"  race {race}").replace("sim: iterations 25000", f"sim: iterations {iters}")

class Sim:
    def __init__(self, exe):
        self.exe = exe
        os.makedirs(CACHE, exist_ok=True)

    def run(self, gear, **kw):
        """-> (avg dps, standard error)"""
        s = make(gear, **kw)
        key = hashlib.sha1((os.path.basename(os.path.dirname(self.exe)) + s).encode()).hexdigest()[:20]
        out = os.path.join(CACHE, key + ".json")
        if not os.path.exists(out):
            inp = os.path.join(CACHE, key + ".siml")
            open(inp, "w").write(s)
            cmd = [self.exe, "sim", "--infile", inp, "--outfile", out + ".tmp"]
            if NICE:
                cmd = ["nice", "-n", "19", "taskset", "-c", NICE] + cmd
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode or not os.path.exists(out + ".tmp"):
                raise RuntimeError((r.stdout + r.stderr)[-600:])
            os.replace(out + ".tmp", out)
            os.remove(inp)
        d = json.load(open(out))
        if d.get("error"):
            raise RuntimeError(json.dumps(d["error"])[:600])
        p = d["raidMetrics"]["parties"][0]["players"][0]["dps"]
        n = p.get("aggregatorData", {}).get("n") or kw.get("iters", 20000)
        return p["avg"], p["stdev"] / n ** .5

    def many(self, gears, **kw):
        """Sim several gear sets in parallel; a set that fails to sim gets None."""
        def one(g):
            try:
                return self.run(g, **kw)[0]
            except RuntimeError:
                return None
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            return list(ex.map(one, gears))
