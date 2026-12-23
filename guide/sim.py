"""Run wowsimcli: a gear dict (slot -> "item_slug + enchant_slug") on a build's base file (guide/specs/<key>.siml),
cached by input hash. Variants: race, whether the fight is in Hyjal Summit (Forever's forest/grassland + mountain
item bonuses on), and bonus stats (for weighing stats)."""
import concurrent.futures as cf, hashlib, json, os, re, subprocess
from .data import ROOT, ORDER

CACHE = os.path.join(ROOT, "data", "cache")
WORKERS = int(os.environ.get("SIM_WORKERS", "2"))
NICE = os.environ.get("SIM_CPUS")            # e.g. "13-15" on a desktop: low priority, pinned cores
AREA = "  area_types forest_grassland, mountainous\n  zone_id 16597\n"

def base(key):
    return open(os.path.join(ROOT, "guide", "specs", key + ".siml")).read()

def base_gear(text):
    """The gear set a base file starts with."""
    rows = re.search(r"\ngear:\n((?:  .*\n)+)", text).group(1)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^  (\w+)\s+(.+)$", rows, re.M) if m.group(1) in ORDER}

def make(text, gear, race, iters=20000, hyjal=True, bonus=None):
    rows = "".join(f"  {k:10} {gear[k]}\n" for k in ORDER if k in gear)
    if bonus:
        rows += "  bonus_stats(stats(" + ", ".join(f"{k}={v}" for k, v in bonus.items()) + "))\n"
    s = re.sub(r"\ngear:\n(?:  .*\n)+", lambda m: "\ngear:\n" + rows, text, count=1)
    s = re.sub(r"^  (area_types|zone_id) .*\n", "", s, flags=re.M)
    if hyjal:
        s = re.sub(r"(\nencounter:\n(?:  .*\n)+)", lambda m: m.group(1) + AREA, s, count=1)
    s, n = re.subn(r"^  race \w+$", f"  race {race}", s, count=1, flags=re.M)
    if not n:
        s = s.replace("\nsettings:\n", f"\nsettings:\n  race {race}\n", 1)
    return re.sub(r"^sim: iterations \d+$", f"sim: iterations {iters}", s, count=1, flags=re.M)

class Sim:
    def __init__(self, exe, key):
        self.exe, self.text = exe, base(key)
        os.makedirs(CACHE, exist_ok=True)

    def run(self, gear, **kw):
        """-> (avg dps, standard error)"""
        s = make(self.text, gear, **kw)
        key = hashlib.sha1((os.path.basename(os.path.dirname(self.exe)) + s).encode()).hexdigest()[:20]
        out = os.path.join(CACHE, key + ".json")
        if not os.path.exists(out):
            inp = os.path.join(CACHE, key + ".siml")
            open(inp, "w").write(s)
            cmd = [self.exe, "sim", "--infile", inp, "--outfile", out + ".tmp"]
            if NICE:
                cmd = ["nice", "-n", "19", "taskset", "-c", NICE] + cmd
            r = subprocess.run(cmd, capture_output=True, text=True)
            ok = not r.returncode and os.path.exists(out + ".tmp")
            if ok:                                  # keep only what's read back: the full result is megabytes
                d = json.load(open(out + ".tmp"))
                p = None if d.get("error") else d["raidMetrics"]["parties"][0]["players"][0]["dps"]
                slim = {"error": d["error"]} if d.get("error") else {
                    "avg": p["avg"], "stdev": p["stdev"], "n": p.get("aggregatorData", {}).get("n") or kw.get("iters", 20000)}
                json.dump(slim, open(out, "w"))
            for f in (out + ".tmp", inp):
                if os.path.exists(f):
                    os.remove(f)
            if not ok:
                raise RuntimeError((r.stdout + r.stderr)[-600:])
        d = json.load(open(out))
        if d.get("error"):
            raise RuntimeError(json.dumps(d["error"])[:600])
        if "raidMetrics" in d:                      # a cache file from before results were slimmed
            p = d["raidMetrics"]["parties"][0]["players"][0]["dps"]
            d = {"avg": p["avg"], "stdev": p["stdev"], "n": p.get("aggregatorData", {}).get("n") or kw.get("iters", 20000)}
        return d["avg"], d["stdev"] / d["n"] ** .5

    def many(self, gears, **kw):
        """Sim several gear sets in parallel; a set that fails to sim gets None."""
        def one(g):
            try:
                return self.run(g, **kw)[0]
            except RuntimeError:
                return None
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            return list(ex.map(one, gears))
