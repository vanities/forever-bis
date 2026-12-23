"""Write guide/specs/<key>.siml: each DPS build's whole sim setup (talents, rotation, consumables, buffs, a starting
gear set) as one SIML file, taken from that build's preset in WoWSims Forever.
    python3 tools/presets.py v1.0.128            # every build
    python3 tools/presets.py v1.0.128 mage-fire  # some
Run it again when WoWSims changes a spec's presets enough that the checked-in file stops simming.

Three kinds of upstream preset:
  - SIML specs (priest, balance, hunter, retribution, shaman): defaults.siml, with a build file laid over it;
  - warlock: one JSON file per build with everything in it;
  - mage, rogue, warrior, feral cat: the settings live in TypeScript, so they are written out below by hand
    (HAND), with the rotation and gear read from the spec's JSON/SIML files.
"""
import copy, io, json, os, re, subprocess, sys, tarfile, tempfile, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from guide.data import DATA, cli, _file          # noqa: E402
from guide.specs import SPECS                    # noqa: E402

OUT = os.path.join(ROOT, "guide", "specs")


def source(ver):
    """ui/specs of that release, unpacked once into data/<ver>/src."""
    d = os.path.join(DATA, ver, "src")
    if not os.path.isdir(os.path.join(d, "ui", "specs")):
        req = urllib.request.Request(f"https://github.com/wowsims/forever/archive/refs/tags/{ver}.tar.gz",
                                     headers={"User-Agent": "shadow-guide"})
        with urllib.request.urlopen(req, timeout=300) as r, tarfile.open(fileobj=io.BytesIO(r.read())) as t:
            for m in t.getmembers():
                rel = m.name.split("/", 1)[1] if "/" in m.name else ""
                if rel.startswith("ui/specs/") and m.isfile() and ".." not in rel:
                    p = os.path.join(d, rel)
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    open(p, "wb").write(t.extractfile(m).read())
    return os.path.join(d, "ui", "specs")


class Up:
    def __init__(self, ver):
        self.ver, self.exe, self.dir = ver, cli(ver), source(ver)
        db = json.load(open(_file(ver, "assets/database/db.json", "db.json")))
        self.cons = {re.sub(r"[^a-z0-9]", "", c["name"].lower()): c["id"] for c in db["consumables"]}

    def c(self, name):
        """A consumable's id from its name as presets.ts writes it (FlaskOfSupremePower)."""
        return self.cons[re.sub(r"[^a-z0-9]", "", name.lower())]

    def parse(self, rel):
        r = subprocess.run([self.exe, "siml", "parse", "-json", rel], cwd=self.dir, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"{rel}: {(r.stdout + r.stderr)[-500:]}")
        return json.loads(r.stdout)

    def load(self, rel):
        return self.parse(rel) if rel.endswith(".siml") else json.load(open(os.path.join(self.dir, rel)))

    def print(self, settings, spec):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(settings, f)
        r = subprocess.run([self.exe, "siml", "print", "-kind", "siml", "-spec", spec, f.name], capture_output=True, text=True)
        os.remove(f.name)
        if r.returncode:
            raise RuntimeError((r.stdout + r.stderr)[-800:])
        return r.stdout


def over(base, top):
    """A build file over its spec's defaults: what the build names replaces the default's, field by field one level
    into the player (so a build that only picks a pet keeps the default ammo)."""
    out = copy.deepcopy(base)
    for k, v in top.items():
        if k != "player":
            out[k] = v
            continue
        for pk, pv in v.items():
            if isinstance(pv, dict) and "options" in pv and pk in out["player"]:
                o = out["player"][pk].setdefault("options", {})
                for ok, ov in pv["options"].items():
                    o[ok] = {**o.get(ok, {}), **ov} if isinstance(ov, dict) else ov
            else:
                out["player"][pk] = pv
    return out


def apl(u, rel, **named):
    """A rotation file as the player's rotation, with its named on/off variables set (the site's "simple" rotation is
    built into an APL by the site, so the sim itself needs the APL)."""
    r = u.load(rel)
    r["type"] = "TypeAPL"
    names = {v["name"] for v in r.get("valueVariables", [])}
    for k, val in named.items():
        if k not in names:
            raise RuntimeError(f"{rel} has no variable {k!r}")
        for v in r["valueVariables"]:
            if v["name"] == k:
                v["value"] = {"const": {"val": "true" if val else "false"}}
    return r


# ---- the specs whose settings are TypeScript upstream (ui/specs/<class>/<spec>/presets.ts and spec.ts)
def cons(u, **kw):
    return {k: [u.c(x) for x in v] if isinstance(v, list) else u.c(v) for k, v in kw.items()}

MELEE_RAID = {"markOfTheWild": True, "strengthOfEarthTotem": 1, "windfuryTotem": True, "battleShout": 1,
              "leaderOfThePack": True, "graceOfAirTotem": 1, "powerWordFortitude": True}
MIGHT = {"greaterBlessingOfKings": True, "greaterBlessingOfMight": 1}

def mage(u, talents, apl, gear, imbue, dist=20):
    return {
        "raidBuffs": {"prayerOfSpirit": True, "arcaneIntellect": True, "markOfTheWild": True, "powerWordFortitude": True, "moonkinAura": True},
        "partyBuffs": {"manaSpringTotem": 2, "manaTideTotems": 1, "darkInspiration": 5},
        "debuffs": {"curseOfElements": True, "judgementOfWisdom": True},
        "player": {
            "race": "RaceTroll", "class": "ClassMage", "equipment": u.load(f"mage/dps/gear_sets/{gear}.gear.json"),
            "consumables": cons(u, flaskId="FlaskOfSupremePower", foodId="LobsterStew", mhImbueId="WizardOil", mhWeaponImbueId=imbue,
                                resourcePotId="MajorManaPotion",
                                elixirIds=["GreaterArcaneElixir", "ElixirOfTheWhale", "GreaterMagebloodElixir", "ElixirOfThePhalanx"]),
            "buffs": {"greaterBlessingOfKings": True, "greaterBlessingOfWisdom": 1},
            "mage": {"options": {"classOptions": {"defaultMageArmor": "MageArmorMageArmor"}}},
            "talentsString": talents, "profession1": "Engineering", "profession2": "Tailoring",
            "rotation": u.load(f"mage/dps/apls/{apl}.apl.json"),
            "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "channelClipDelayMs": 100, "channelClipDelayMaxMs": 250,
            "distanceFromTarget": dist}}

def rogue(u, talents, gear, simple, instant_mh):
    mh, oh = ("InstantPoisonVI", "DeadlyPoisonIV") if instant_mh else ("DeadlyPoisonIV", "InstantPoisonVI")
    return {
        "raidBuffs": MELEE_RAID, "partyBuffs": {},
        "debuffs": {"curseOfRecklessness": True, "giftOfArthas": True, "sunderArmor": True, "curseOfElements": True},
        "player": {
            "race": "RaceOrc", "class": "ClassRogue", "equipment": u.load(f"rogue/dps/gear_sets/{gear}.gear.json"),
            "consumables": cons(u, flaskId="FlaskOfNaturalPrecision", foodId="SwiftstrikeSteak", offensivePotId="MajorFrenzyPotion",
                                conjuredId="ThistleTea", mhImbueId="ElementalSharpeningStone", ohImbueId="ElementalSharpeningStone",
                                mhWeaponImbueId=mh, ohWeaponImbueId=oh,
                                elixirIds=["ElixirOfTheMongoose", "ElixirOfGreaterFortitude", "ElixirOfMinorForce"],
                                extraIds=["JujuMight", "JujuPower", "GroundScorpokAssay", "DragonbreathChili"]),
            "buffs": MIGHT, "rogue": {"options": {"classOptions": {}}},
            "talentsString": talents, "profession1": "Engineering", "profession2": "Blacksmithing",
            "rotation": apl(u, "rogue/dps/apls/default.apl.json", **simple),
            "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "distanceFromTarget": 5}}

SS = {"Use Backstab": False, "Use Expose Armor": False, "Start In Stealth": False, "Use Slice and Dice": True}
BS = {"Use Backstab": True, "Use Expose Armor": False, "Start In Stealth": False, "Use Slice and Dice": True}
NO_SND = {"Use Backstab": False, "Use Expose Armor": False, "Start In Stealth": False, "Use Slice and Dice": False}

def warrior(u, talents, gear, rot, dual):
    shared = open(os.path.join(u.dir, "warrior", "shared", "presets.ts")).read() if os.path.exists(os.path.join(u.dir, "warrior", "shared", "presets.ts")) else ""
    c = cons(u, flaskId="FlaskOfNaturalAggression", foodId="SmokedDesertDumplings", explosiveId="SAFTCleverDynamite",
             mhImbueId="ElementalSharpeningStone", resourcePotId="MightyRagePotion", elixirIds=["ElixirOfTheMongoose"],
             extraIds=["GoblinSapperCharge", "JujuPower", "JujuMight", "BoglingRoot", "ROIDS", "DragonbreathChili"])
    if dual:
        c["ohImbueId"] = u.c("ElementalSharpeningStone")
    return {
        **ts_buffs(shared),
        "player": {
            "race": "RaceOrc", "class": "ClassWarrior", "equipment": u.load(f"warrior/dps/gear_sets/{gear}.gear.json"),
            "consumables": c, "buffs": ts_block(shared, "DefaultIndividualBuffs") or MIGHT,
            "dpsWarrior": {"options": {"classOptions": {"queueDelay": 250, "startingRage": 50, "useBattleShout": True,
                                                        "defaultStance": "WarriorStanceBerserker", "stanceSnapshot": True}}},
            "talentsString": talents, "profession1": "Engineering", "profession2": "Blacksmithing",
            "rotation": apl(u, f"warrior/dps/apls/{rot}.apl.json"),
            "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "distanceFromTarget": 25}}

def ts_block(ts, name):
    """`export const <name> = X.create({ a: true, b: 1, c: TristateEffect.TristateEffectRegular })` -> dict."""
    m = re.search(r"export const %s\b[^{]*\{(.*?)\}\);" % name, ts, re.S)
    if not m:
        return None
    out = {}
    for k, v in re.findall(r"(\w+):\s*([\w.]+)", re.sub(r"//.*", "", m.group(1))):
        out[k] = True if v == "true" else False if v == "false" else int(v) if v.isdigit() else \
            {"TristateEffectRegular": 1, "TristateEffectImproved": 2}.get(v.split(".")[-1], v.split(".")[-1])
    return out

def ts_buffs(ts):
    return {"raidBuffs": ts_block(ts, "DefaultRaidBuffs") or MELEE_RAID, "partyBuffs": ts_block(ts, "DefaultPartyBuffs") or {},
            "debuffs": ts_block(ts, "DefaultDebuffs") or {"curseOfRecklessness": True, "giftOfArthas": True, "sunderArmor": True}}

def cat(u):
    return {
        "raidBuffs": {"arcaneIntellect": True, "prayerOfSpirit": True, "markOfTheWild": True, "powerWordFortitude": True,
                      "strengthOfEarthTotem": 1, "graceOfAirTotem": 1, "windfuryTotem": True, "battleShout": 1},
        "partyBuffs": {"manaSpringTotem": 1},
        "debuffs": {"judgementOfWisdom": True, "sunderArmor": True, "giftOfArthas": True, "vindication": True},
        "player": {
            "race": "RaceTauren", "class": "ClassDruid", "equipment": u.load("druid/feralcat/gear_sets/cat.gear.siml"),
            "consumables": cons(u, flaskId="FlaskOfNaturalAggression", foodId="SwiftstrikeSteak", conjuredId="DemonicRune",
                                explosiveId="EZThroDarkBomb", mhImbueId="DenseWeightstone", resourcePotId="MajorManaPotion",
                                offensivePotId="MightyRagePotion",
                                extraIds=["JujuMight", "GroundScorpokAssay", "GoblinSapperCharge", "JujuPower", "RumseyRumBlackLabel", "DragonbreathChili"],
                                elixirIds=["ElixirOfTheMongoose", "ElixirOfThePhalanx", "GreaterMagebloodElixir", "GiftOfArthas",
                                           "ElixirOfMinorForce", "GreaterArcaneElixir", "ElixirOfFirePower"]),
            "buffs": MIGHT, "feralCatDruid": {"options": {"classOptions": {}, "assumeBleedActive": True}},
            "talentsString": "050021-53200032123012125001-055", "profession1": "Engineering", "profession2": "Enchanting",
            "rotation": u.load("druid/feralcat/apls/adaptive.apl.siml"),
            "reactionTimeMs": 150, "reactionTimeMaxMs": 350, "distanceFromTarget": 25}}

HAND = {
    "mage-arcane": lambda u: mage(u, "050205223101311531-5500003-003", "arcane", "raidArcane", "ScrollOfImbuePrecision"),
    "mage-arcane-fire": lambda u: mage(u, "050205203100311531-525000012001-003", "arcaneFireFill", "raidArcane", "ScrollOfImbuePrecision"),
    "mage-frostfire": lambda u: mage(u, "-5550000123011303-2035010311013002", "ffb", "raidFire", "ScrollOfImbueGreaterFlame"),
    "mage-fire": lambda u: mage(u, "0502052001001-55500001230133031-003", "deepFire", "raidFire", "ScrollOfImbueGreaterFlame"),
    "mage-frost": lambda u: mage(u, "203205-5-053500011121331251", "frost", "raidFrost", "ScrollOfImbueGreaterFrost"),
    "mage-frost-meditation": lambda u: mage(u, "2032250100003--053500001121331251", "frost", "raidFrost", "ScrollOfImbueGreaterFrost"),
    "rogue-mutilate": lambda u: rogue(u, "00530311231251031-32030302020103-001", "muti/muti", SS, True),
    "rogue-combat-swords": lambda u: rogue(u, "00530320201-3200132202012321551", "sinister/sinister_ar", SS, False),
    "rogue-combat-daggers": lambda u: rogue(u, "005303002-3203030202012321351-005", "backstab/backstab", BS, False),
    "rogue-combat-venom": lambda u: rogue(u, "00530320241001-320013220201232115", "sinister/sinister_ar", SS, True),
    "rogue-death-mark": lambda u: rogue(u, "005320012-320002-025210231321101151", "hemo/hemo", NO_SND, False),
    "rogue-hemo": lambda u: rogue(u, "0053031121135102-02-0052030313210001", "hemo/hemo", SS, True),
    "warrior-fury": lambda u: warrior(u, "30303213102-050530035122100231", "bis_fury", "fury", True),
    "warrior-fury-2h": lambda u: warrior(u, "30303213032-050500350122110231", "bis_fury_2h", "fury_2h", False),
    "warrior-arms": lambda u: warrior(u, "30303213132215201-05050005012-1", "bis_arms", "arms", False),
    "feral-cat": cat,
}


def settings(u, sp):
    """One build's whole setup as the JSON the sim's settings file holds."""
    if sp["key"] in HAND:
        s = HAND[sp["key"]](u)
    else:
        files = sp["from"]
        s = u.load(files[0])
        for f in files[1:]:
            s = over(s, u.load(f))
    if sp.get("apl"):
        s["player"]["rotation"] = apl(u, sp["apl"])
    enc = u.parse("priest/dps/defaults.siml")["encounter"]          # the same 3 minute raid boss for every spec
    s.setdefault("encounter", enc)
    s["settings"] = {"iterations": 25000}
    p = s["player"]
    p["race"] = "Race" + "".join(w.capitalize() for w in sp["race"].split("_"))
    for k in ("potions", "conjuredItems"):                          # the site's lists of what the rotation may drink
        p.get("consumables", {}).pop(k, None)
    return s


def main():
    ver, only = sys.argv[1], set(sys.argv[2:])
    u = Up(ver)
    os.makedirs(OUT, exist_ok=True)
    bad = 0
    for sp in SPECS:
        if only and sp["key"] not in only:
            continue
        try:
            text = u.print(settings(u, sp), sp["spec"])
        except Exception as e:                                       # noqa: BLE001
            bad += 1
            print(f"FAIL {sp['key']}: {str(e)[:400]}")
            continue
        head = f"// {sp['name']}: WoWSims Forever {ver} preset, written by tools/presets.py. The guide replaces gear:, race and iterations.\n"
        open(os.path.join(OUT, sp["key"] + ".siml"), "w").write(head + text)
        print(f"ok   {sp['key']} ({len(text.splitlines())} lines)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
