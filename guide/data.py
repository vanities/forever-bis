"""WoWSims Forever data for one version, downloaded once into data/<version>/ (git-ignored):
the item database, the SIML names of items and enchants, and the wowsimcli binary (checksum-verified).
Plus what's available on Forever: raids out (from guide/sources.json, see tools/journal.py) and raids not out yet."""
import hashlib, io, json, os, platform, re, stat, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "wowsims/forever"
DATA = os.path.join(ROOT, "data")
RAW = "https://raw.githubusercontent.com/" + REPO
OLD = "v1.0.39"            # the last database that still has Molten Core & co. as drop sources: used to leave them out

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "shadow-guide"})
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
PRIEST = 5
ALLIANCE, HORDE = 1, 2
RACES = {"undead": HORDE, "troll": HORDE, "human": ALLIANCE, "dwarf": ALLIANCE, "night_elf": ALLIANCE, "gnome": ALLIANCE}
RACE_NAME = {"undead": "Undead", "troll": "Troll", "human": "Human", "dwarf": "Dwarf", "night_elf": "Night Elf", "gnome": "Gnome"}
TIER = {"head": 280924, "shoulder": 280923, "chest": 280919, "hands": 280920, "legs": 280922, "feet": 280921}  # Raiments of Conviction
RAIDS_OUT = {"Hyjal Summit", "Barrow Deeps", "The Barrow Deeps", "Onyxia's Lair"}
NOT_OUT = {"Molten Core", "Blackwing Lair", "Ahn'Qiraj", "Naxxramas", "Zul'Gurub", "Ruins of Ahn'Qiraj"}
# not in game yet: the Emerald Dragons' loot, the AQ war signets and Rockfury Bracers
SKIP = {21186} | set(range(21196, 21211)) | {20577, 20578, 20579, 20580, 20581, 20582, 20599, 20600} | set(range(20615, 20640))
R14 = ("High Warlord's", "Grand Marshal's")


class Data:
    def __init__(self, ver):
        self.ver = ver
        self.db = json.load(open(_file(ver, "assets/database/db.json", "db.json")))
        self.names = json.load(open(_file(ver, "sim/siml/names.json", "names.json")))
        self.item = {it["id"]: it for it in self.db["items"]}
        self.slug = {}
        for s, i in self.names["items"].items():
            self.slug.setdefault(i, s)
        self.zone = {z["id"]: z["name"] for z in self.db["zones"]}
        self.npc = {n["id"]: n["name"] for n in self.db["npcs"]}
        self.faction = {f["id"]: f["name"] for f in self.db.get("factions", [])} if isinstance(self.db.get("factions"), list) else {}
        self.journal = {int(k): v for k, v in json.load(open(os.path.join(ROOT, "guide", "sources.json"))).items()}
        old = json.load(open(_file(OLD, "assets/database/db.json", "db.json")))
        self.old_src = {it["id"]: it["sources"] for it in old["items"] if it.get("sources")}

    # -- what an item is and where it's from
    def zones(self, it):
        srcs = (it.get("sources") or []) + self.old_src.get(it["id"], [])
        return {self.zone.get(v.get("zoneId")) for s in srcs for v in s.values() if isinstance(v, dict)}

    def is_raid(self, i):
        j = self.journal.get(i)
        return (j and j[2] == "raid") or i in TIER.values() or bool(self.zones(self.item[i]) & RAIDS_OUT)

    def available(self, i):
        """In the game now: not from a raid that isn't out, not a rank 14 piece, and known somewhere if it has no source."""
        it = self.item[i]
        if i in SKIP or any(r in it["name"] for r in R14) or self.zones(it) & NOT_OUT:
            return False
        return bool(it.get("sources") or self.old_src.get(i) or i in self.journal or i in TIER.values())

    def enchant_ok(self, e):
        """An enchant that's in the game: none from Zul'Gurub (Presence of Sight, signets), AQ or Naxxramas (Power of the Scourge)."""
        zs = {self.zone.get(v.get("zoneId")) for s in e.get("sources") or [] for v in s.values() if isinstance(v, dict)}
        return not (zs & NOT_OUT)

    def faction_ok(self, i, race):
        f = self.item[i].get("factionRestriction")
        if f in (ALLIANCE, HORDE) and f != RACES[race]:
            return False
        q = [v for s in self.item[i].get("sources", []) for v in s.values() if isinstance(v, dict) and "faction" in v]
        return not (q and all(v["faction"] != RACES[race] for v in q))

    def source(self, i):
        """("raid"|"dungeon"|"crafted"|"rep"|"quest"|"vendor"|"pvp"|"world", text)"""
        if i in TIER.values():
            return "raid", "Tier 1 token (raid)"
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
                return "crafted", "Crafted" + (" (Tailoring)" if v.get("profession") == 11 else "")
            if k == "rep":
                lvl = {4: "Friendly", 5: "Honored", 6: "Revered", 7: "Revered", 8: "Exalted"}.get(v.get("repLevel"), "")
                return "rep", f"{self.faction.get(v.get('repFactionId'), 'Reputation')} {lvl}".strip()
            if k == "quest":
                return "quest", "Quest: " + v.get("name", "")
            if k == "soldBy":
                return "vendor", "Vendor: " + v.get("npcName", "")
            if k == "pvp":
                return "pvp", "PvP"
        return "world", "?"

    def fits(self, it):
        """Sim slot kind for an item a level 60 priest can use, else None."""
        if it.get("classAllowlist") and PRIEST not in it["classAllowlist"]:
            return None
        if (it.get("reqLvl") or 0) > 60 or it["id"] not in self.slug:
            return None
        so = it.get("scalingOptions", {}).get("0", {})
        if not so.get("stats") and not it.get("itemEffects"):
            return None                                   # random-suffix items: which suffix is unknown
        k = TYPE.get(it.get("type"))
        if k in ("head", "shoulder", "back", "chest", "wrist", "hands", "waist", "legs", "feet") and it.get("armorType") not in (None, 0, 1):
            return None
        if k == "weapon":
            wt, ht = it.get("weaponType"), it.get("handType")
            if wt == 8 and ht == 4:
                return "staff"
            if wt in (2, 4) and ht in (1, 2):
                return "one_hand"
            return "off_hand" if wt == 5 else None
        if k == "ranged":
            return "ranged" if it.get("rangedWeaponType") == 5 else None
        return k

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
