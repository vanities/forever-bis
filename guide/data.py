"""WoWSims Forever data for one version, downloaded once into data/<version>/ (git-ignored):
the item database, the SIML names of items and enchants, and the wowsimcli binary (checksum-verified).
Plus what's available on Forever: raids out (from guide/sources.json, see tools/journal.py) and raids not out yet."""
import hashlib, io, json, os, platform, stat, urllib.request, zipfile
from .specs import CLASSES, FACTION, ALLIANCE, HORDE

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "wowsims/forever"
DATA = os.path.join(ROOT, "data")
RAW = "https://raw.githubusercontent.com/" + REPO
OLD = "v1.0.39"            # the last database that still has Molten Core & co. as drop sources: used to leave them out

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "forever-bis"})
    if os.environ.get("GITHUB_TOKEN") and "api.github.com" in url:
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

def latest_version():
    return json.loads(_get(f"https://api.github.com/repos/{REPO}/releases/latest"))["tag_name"]

def _file(ver, rel, name):
    d = os.path.join(DATA, ver); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    if not os.path.exists(p):
        open(p + ".tmp", "wb").write(_get(f"{RAW}/{ver}/{rel}")); os.replace(p + ".tmp", p)
    return p

def cli(ver):
    """Path to wowsimcli for this version (downloaded from the release, sha256 checked)."""
    d = os.path.join(DATA, ver); os.makedirs(d, exist_ok=True)
    exe = os.path.join(d, "wowsimcli")
    if not os.path.exists(exe):
        arch = "arm64" if platform.machine() in ("aarch64", "arm64") else "amd64"
        zname = f"wowsimcli_linux_{arch}.zip"
        base = f"https://github.com/{REPO}/releases/download/{ver}/"
        blob = _get(base + zname)
        sums = dict(reversed(l.split()) for l in _get(base + "checksums.txt").decode().splitlines() if l.strip())
        if hashlib.sha256(blob).hexdigest() != sums.get(zname):
            raise RuntimeError(f"checksum mismatch for {zname}")
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            open(exe, "wb").write(z.read("wowsimcli"))
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IEXEC)
    return exe

TYPE = {1: "head", 2: "neck", 3: "shoulder", 4: "back", 5: "chest", 6: "wrist", 7: "hands", 8: "waist", 9: "legs",
        10: "feet", 11: "finger", 12: "trinket", 13: "weapon", 14: "ranged"}
ORDER = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist", "legs", "feet", "finger1", "finger2",
         "trinket1", "trinket2", "main_hand", "off_hand", "ranged"]
ARMOR = ("head", "shoulder", "chest", "wrist", "hands", "waist", "legs", "feet")
HELD, SHIELD = 5, 7                    # weapon types that only go in the off hand
MAIN, ONE, OFF, TWO = 1, 2, 3, 4       # hand types
PROFESSION = {1: "Alchemy", 2: "Blacksmithing", 3: "Enchanting", 4: "Engineering", 8: "Leatherworking", 11: "Tailoring"}
RAIDS_OUT = {"Hyjal Summit", "Barrow Deeps", "The Barrow Deeps", "Onyxia's Lair"}
NOT_OUT = {"Molten Core", "Blackwing Lair", "Ahn'Qiraj", "Naxxramas", "Zul'Gurub", "Ruins of Ahn'Qiraj"}
# not in game yet: the Emerald Dragons' loot, the AQ war signets and Rockfury Bracers
SKIP = {21186} | set(range(21196, 21211)) | {20577, 20578, 20579, 20580, 20581, 20582, 20599, 20600} | set(range(20615, 20640))
R14 = ("High Warlord's", "Grand Marshal's")
MAX_RANK = 10      # PvP rank gear above this (the rank 12-14 epics) is left out: few players ever hold those ranks
# where the pages go: public/ of the private site repo, checked out as site/ (or wherever SITE_DIR says)
SITE = os.environ.get("SITE_DIR") or os.path.join(ROOT, "site", "public")

def excluded(key=None):
    """guide/exclude.txt: names (lower-cased) of items left out of a build's searches. A line is an item's exact name,
    for every build, or 'name | build, build' for those builds only (an item that works, but not for them)."""
    p, out = os.path.join(ROOT, "guide", "exclude.txt"), set()
    for line in open(p) if os.path.exists(p) else []:
        name, _, builds = line.split("#")[0].partition("|")
        if name.strip() and (not builds.strip() or key in [b.strip() for b in builds.split(",")]):
            out.add(name.strip().lower())
    return sorted(out)

# PvP rank gear carries no faction in the database: its name does
PVP = {ALLIANCE: ("Knight's", "Knight-Lieutenant's", "Knight-Captain's", "Knight-Champion's", "Lieutenant Commander's", "Commander's",
                  "Marshal's", "Field Marshal's", "Sergeant Major's", "Master Sergeant's", "Private's", "Corporal's"),
       HORDE: ("Scout's", "Grunt's", "Senior Sergeant's", "First Sergeant's", "Stone Guard's", "Blood Guard's", "Legionnaire's",
               "Centurion's", "Champion's", "Lieutenant General's", "General's", "Warlord's")}


RANKS = [("Private", "Scout"), ("Corporal", "Grunt"), ("Sergeant", "Sergeant"), ("Master Sergeant", "Senior Sergeant"),
         ("Sergeant Major", "First Sergeant"), ("Knight", "Stone Guard"), ("Knight-Lieutenant", "Blood Guard"),
         ("Knight-Captain", "Legionnaire"), ("Knight-Champion", "Centurion"), ("Lieutenant Commander", "Champion"),
         ("Commander", "Lieutenant General"), ("Marshal", "General"), ("Field Marshal", "Warlord"), ("Grand Marshal", "High Warlord")]

def pvp_rank(name):
    """(rank number, title) a piece of rank gear is named for, e.g. "Marshal's Silk Leggings" -> (12, "Marshal")."""
    best = None
    for n, titles in enumerate(RANKS, 1):
        for t in titles:
            if name.startswith((t + "'s ", "Premier " + t + "'s ")) and (not best or len(t) > len(best[1])):
                best = (n, t)
    return best


class Data:
    """The item database, seen by one build (guide/specs.py): what its class can wear, and its Tier 1 set."""
    def __init__(self, ver, spec):
        self.ver, self.spec, self.cls = ver, spec, CLASSES[spec["cls"]]
        self.db = json.load(open(_file(ver, "assets/database/db.json", "db.json")))
        self.names = json.load(open(_file(ver, "sim/siml/names.json", "names.json")))
        self.item = {it["id"]: it for it in self.db["items"]}
        self.slug = {}
        for s, i in self.names["items"].items():
            self.slug.setdefault(i, s)
        self.zone = {z["id"]: z["name"] for z in self.db["zones"]}
        self.npc = {n["id"]: n["name"] for n in self.db["npcs"]}
        self.faction = {f["id"]: f["name"] for f in self.db.get("factions", [])} if isinstance(self.db.get("factions"), list) else {}
        self.excluded = set(excluded(spec["key"]))
        p = os.path.join(ROOT, "guide", "quests_later.json")        # quests of phases that aren't out (tools/journal.py)
        self.later = set(json.load(open(p))) if os.path.exists(p) else set()
        rows = {int(k): v for k, v in json.load(open(os.path.join(ROOT, "guide", "sources.json"))).items()}
        self.journal = {i: v for i, v in rows.items() if v[2] != "world"}       # boss loot: says where, over WoWSims
        # only for items WoWSims has no source for; an unnamed "world drop" above pre-raid item level is a guess
        # (it lists Ahn'Qiraj bracers), so those stay out
        self.world = {i: v for i, v in rows.items() if v[2] == "world" and i in self.item and
                      (v[1] != "World drop" or self.item[i]["scalingOptions"].get("0", {}).get("ilvl", 0) <= 66)}
        old = json.load(open(_file(OLD, "assets/database/db.json", "db.json")))
        self.old_src = {it["id"]: it["sources"] for it in old["items"] if it.get("sources")}
        # the Tier 1 token pieces of this build's set (the crafted pieces of the same name are ordinary items)
        self.tier = {TYPE[it["type"]]: it["id"] for it in self.db["items"]
                     if it.get("setName") == spec["tier"] and it["scalingOptions"].get("0", {}).get("ilvl", 0) >= 66
                     and TYPE.get(it.get("type")) in ARMOR}
        self.tier_ids = set(self.tier.values())
        # every Tier 1 token piece of the class, this role's or not: none is searched as an ordinary item
        sets = {it["setName"] for it in self.db["items"] if 280000 <= it["id"] < 282000 and it.get("setName")
                and it.get("classAllowlist") == [self.cls["id"]]}
        self.tier_all = {it["id"] for it in self.db["items"] if it.get("setName") in sets and it["id"] >= 280000}

    # -- what an item is and where it's from
    def zones(self, it):
        srcs = (it.get("sources") or []) + self.old_src.get(it["id"], [])
        return {self.zone.get(v.get("zoneId")) for s in srcs for v in s.values() if isinstance(v, dict)}

    def is_raid(self, i):
        """Only from a raid: a raid drop that a vendor also sells (Valiant's Waistguard) is pre-raid gear too."""
        if any("soldBy" in s for s in self.item[i].get("sources") or []):
            return False
        j = self.journal.get(i)
        return (j and j[2] == "raid") or i in self.tier_ids or bool(self.zones(self.item[i]) & RAIDS_OUT)

    def available(self, i):
        """In the game now: not from a raid that isn't out, not a rank 14 piece, and known somewhere if it has no source."""
        it = self.item[i]
        if i in SKIP or it["name"].lower() in self.excluded or any(r in it["name"] for r in R14) or self.zones(it) & NOT_OUT:
            return False
        if any("pvp" in s for s in it.get("sources") or []) and (pvp_rank(it["name"]) or (0,))[0] > MAX_RANK:
            return False
        srcs = (it.get("sources") or []) + self.old_src.get(i, [])
        if srcs and i not in self.journal and all("quest" in s and s["quest"].get("id") in self.later for s in srcs):
            return False            # a reward of quests that aren't released, and nothing else gives it
        return bool(it.get("sources") or self.old_src.get(i) or i in self.journal or i in self.world or i in self.tier_ids)

    def enchant_ok(self, e):
        """An enchant that's in the game: none from Zul'Gurub (Presence of Sight, signets), AQ or Naxxramas (Power of the Scourge)."""
        zs = {self.zone.get(v.get("zoneId")) for s in e.get("sources") or [] for v in s.values() if isinstance(v, dict)}
        return not (zs & NOT_OUT)

    def faction_ok(self, i, race):
        f = self.item[i].get("factionRestriction")
        if f in (ALLIANCE, HORDE) and f != FACTION[race]:
            return False
        if any("pvp" in s for s in self.item[i].get("sources", [])):
            other = HORDE if FACTION[race] == ALLIANCE else ALLIANCE
            if self.item[i]["name"].startswith(PVP[other]):
                return False
        q = [v for s in self.item[i].get("sources", []) for v in s.values() if isinstance(v, dict) and "faction" in v]
        return not (q and all(v["faction"] != FACTION[race] for v in q))

    def source(self, i):
        """("raid"|"dungeon"|"crafted"|"rep"|"quest"|"vendor"|"pvp"|"world", text)"""
        if i in self.tier_ids:
            return "raid", "Tier 1 token (raid), item level %d" % self.item[i]["scalingOptions"].get("0", {}).get("ilvl", 0)
        if i in self.journal:
            inst, boss, kind = self.journal[i]
            return kind, f"{boss} ({inst})"
        it = self.item[i]
        for s in (it.get("sources") or []) + self.old_src.get(i, []):
            k, v = next(iter(s.items()))
            if k == "drop":
                z = self.zone.get(v.get("zoneId"), "")
                who = self.npc.get(v.get("npcId"), v.get("otherName", ""))
                kind = "raid" if z in RAIDS_OUT else "dungeon" if z else "world"
                return kind, ", ".join(x for x in (who, z) if x) or "world drop"
            if k == "crafted":
                prof = PROFESSION.get(v.get("profession"))
                low = ", item level %d tier piece" % it["scalingOptions"].get("0", {}).get("ilvl", 0) if it.get("setName") and it["setName"] in {self.item[t].get("setName") for t in self.tier_all} else ""
                return "crafted", "Crafted" + (f" ({prof})" if prof else "") + low
            if k == "rep":
                lvl = {4: "Friendly", 5: "Honored", 6: "Revered", 7: "Revered", 8: "Exalted"}.get(v.get("repLevel"), "")
                return "rep", f"{self.faction.get(v.get('repFactionId'), 'Reputation')} {lvl}".strip()
            if k == "quest":
                return "quest", "Quest: " + v.get("name", "")
            if k == "soldBy":
                return "vendor", "Vendor: " + v.get("npcName", "")
            if k == "pvp":
                r = pvp_rank(it["name"])
                return "pvp", f"PvP rank {r[0]} ({r[1]})" if r else "PvP"
        if i in self.world:
            where, who, _ = self.world[i]
            return "world", f"{who} ({where})" if where else who
        return "world", "?"

    def fits(self, it):
        """The pools an item goes in for a level 60 of this build: an armor slot, "finger", "trinket", "ranged",
        "two_hand", "one_hand" (the main hand) and/or "off_hand" (held items, shields, and weapons if it dual wields)."""
        c, sp = self.cls, self.spec
        if it.get("classAllowlist") and c["id"] not in it["classAllowlist"]:
            return ()
        if (it.get("reqLvl") or 0) > 60 or it["id"] not in self.slug:
            return ()
        so = it.get("scalingOptions", {}).get("0", {})
        if not so.get("stats") and not it.get("itemEffects") and not so.get("weaponDamageMax"):
            return ()                                     # random-suffix items: which suffix is unknown
        k = TYPE.get(it.get("type"))
        if k in ARMOR:
            return (k,) if it.get("armorType") in (None, 0) or it["armorType"] in c["armor"] else ()
        if k == "ranged":
            return (k,) if it.get("rangedWeaponType") in c["ranged"] else ()
        if k != "weapon":
            return (k,) if k else ()
        wt, ht, hands = it.get("weaponType"), it.get("handType"), sp["hands"]
        if wt not in c["weapons"]:
            return ()
        if ht == TWO:
            return ("two_hand",) if c["weapons"][wt] and hands != "dw" else ()
        if hands == "2h":
            return ()
        if wt in (HELD, SHIELD):
            return ("off_hand",) if hands != "dw" else ()
        return tuple(k for k, ok in (("one_hand", ht in (MAIN, ONE)), ("off_hand", sp["dual"] and ht in (ONE, OFF))) if ok)

    def weapon_dps(self, i):
        return self.item[i].get("scalingOptions", {}).get("0", {}).get("unroundedDps", 0)

    def two_hand(self, i):
        return self.item[i].get("handType") == TWO

    def icon(self, i):
        """The item's icon: WoWSims' database, else Wowhead's tooltip data (cached in data/icons.json)."""
        ic = self.item.get(i, {}).get("icon")
        if ic:
            return ic
        p = os.path.join(DATA, "icons.json")
        cache = json.load(open(p)) if os.path.exists(p) else {}
        if str(i) not in cache:
            try:
                cache[str(i)] = json.loads(_get(f"https://nether.wowhead.com/forever/tooltip/item/{i}")).get("icon")
            except Exception:
                cache[str(i)] = None
            json.dump(cache, open(p, "w"))
        return cache[str(i)] or "inv_misc_questionmark"
