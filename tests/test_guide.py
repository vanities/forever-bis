"""Offline checks (no downloads, no sims): the parts that turn data into sims and pages."""
import os, re, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from guide import render, run
from guide.data import Data
from guide.search import ep_stats, Search
from guide.sim import make, base, base_gear
from guide.specs import SPECS, BY_KEY, CLASSES, FACTION, RACE_NAME
sys.path.insert(0, os.path.join(ROOT, "tools"))
import journal, presets

def result(key):
    return {"version": "v1.0.95", "rev": run.REV, "generated": 1797636600, "iterations": 20000, "spec": key, "variants": [
        {"key": "raid", "label": "Best in slot", "why": "Everything", "dps": 1054.8, "pieces": [], "race": BY_KEY[key]["race"], "hyjal": True,
         "preraid": False, "weights": {"spell_damage": 0.61, "hit_rating": 0.5},
         "rows": [{"slot": "shoulder", "id": 278946, "name": "Deepburn Mantle", "q": 4, "icon": "inv_shoulder_03",
                   "kind": "raid", "src": "Umbrinoth (Barrow Deeps)", "ench": "Shadow Mantle of the Dawn",
                   "next": [{"id": 1, "name": "Dreamless <Sky> Epaulets", "q": 4, "icon": "x", "src": "s", "delta": -9.3}]}]},
        {"key": "notier", "label": "No raid tier", "why": "No tokens", "dps": 1040.0, "pieces": [], "race": BY_KEY[key]["race"],
         "hyjal": True, "preraid": False, "rows": []},
        {"key": "preraid", "label": "Pre-raid BiS", "why": "No raids", "dps": 980.0, "pieces": [], "race": BY_KEY[key]["race"], "hyjal": True,
         "preraid": True, "rows": []}]}

def fake(key, items):
    """A Data for one build over a handful of made-up items, with no download."""
    D = Data.__new__(Data)
    D.spec, D.cls = BY_KEY[key], CLASSES[BY_KEY[key]["cls"]]
    D.item = {it["id"]: {"scalingOptions": {"0": {"stats": {"0": 5}}}, "quality": 4, **it} for it in items}
    D.slug = {i: f"item_{i}" for i in D.item}
    D.names = {"items": {v: k for k, v in D.slug.items()}, "enchants": {}}
    D.db = {"enchants": []}
    D.tier, D.tier_ids, D.tier_all = {}, set(), set()
    D.excluded, D.later, D.journal, D.world, D.old_src, D.zone = set(), set(), {}, {}, {}, {}
    return D

class Specs(unittest.TestCase):
    def test_every_build_has_a_setup(self):
        self.assertEqual(len({s["key"] for s in SPECS}), len(SPECS))
        for sp in SPECS:
            t = base(sp["key"])
            self.assertIn(f"\nspec {sp['spec']}\n", t, sp["key"])
            self.assertRegex(t, r"(?m)^sim: iterations \d+$", sp["key"])
            self.assertRegex(t, r"(?m)^  race \w+$", sp["key"])
            self.assertIn("\npriority:\n", t, sp["key"])               # a real rotation: the sim builds none itself
            self.assertNotRegex(t, r"(?m)^simple:", sp["key"])
            g = base_gear(t)
            self.assertIn("main_hand", g, sp["key"])
            self.assertGreaterEqual(len(g), 14, sp["key"])
            self.assertIn(sp["race"], CLASSES[sp["cls"]]["races"], sp["key"])
        for c in CLASSES.values():
            for r in c["races"]:
                self.assertIn(r, FACTION); self.assertIn(r, RACE_NAME)

    def test_make(self):
        t = base("warrior-fury")
        s = make(t, {"head": "lionheart_helm + arcanum_of_rapidity", "off_hand": "x", "main_hand": "y"}, race="troll", iters=1234, hyjal=True,
                 bonus={"strength": 40})
        self.assertIn("  race troll\n", s)
        self.assertIn("sim: iterations 1234\n", s)
        self.assertEqual(s.count("area_types forest_grassland, mountainous"), 1)
        gear = re.search(r"\ngear:\n((?:  .*\n)+)", s).group(1).splitlines()
        self.assertEqual(gear, ["  head       lionheart_helm + arcanum_of_rapidity", "  main_hand  y", "  off_hand   x",
                                "  bonus_stats(stats(strength=40))"])          # the base file's gear is replaced, in slot order
        off = make(t, {}, race="orc", hyjal=False)
        self.assertNotIn("area_types", off); self.assertNotIn("zone_id", off)
        self.assertIn("\nencounter:\n", off)

    def test_variants(self):
        D = fake("warrior-fury", [])
        D.tier = {"head": 1, "chest": 2, "legs": 3, "feet": 4}
        vs = run.variants(BY_KEY["warrior-fury"], D)
        keys = [v[0] for v in vs]
        self.assertEqual(keys[:6], ["raid", "notier", "tier2", "tier4", "nobiome", "preraid"])
        self.assertEqual(vs[0][4], "best")
        self.assertEqual(len(keys), 6 + len(CLASSES["warrior"]["races"]) - 1)
        self.assertNotIn("race_orc", keys)
        D.tier = {"head": 1, "chest": 2}
        self.assertNotIn("tier4", [v[0] for v in run.variants(BY_KEY["warrior-fury"], D)])

class Items(unittest.TestCase):
    def test_fits(self):
        sword1h = {"id": 1, "type": 13, "weaponType": 9, "handType": 2}
        sword2h = {"id": 2, "type": 13, "weaponType": 9, "handType": 4}
        shield = {"id": 3, "type": 13, "weaponType": 7, "handType": 3}
        plate = {"id": 4, "type": 5, "armorType": 4}
        cloak = {"id": 5, "type": 4, "armorType": 1}
        wand = {"id": 6, "type": 14, "rangedWeaponType": 5}
        bow = {"id": 7, "type": 14, "rangedWeaponType": 1}
        staff = {"id": 8, "type": 13, "weaponType": 8, "handType": 4}
        held = {"id": 9, "type": 13, "weaponType": 5, "handType": 3}
        priest_only = {"id": 10, "type": 1, "armorType": 1, "classAllowlist": [5]}
        suffix = {"id": 11, "type": 2, "scalingOptions": {"0": {}}}
        items = [sword1h, sword2h, shield, plate, cloak, wand, bow, staff, held, priest_only, suffix]
        def fits(key, it):
            return fake(key, items).fits(fake(key, items).item[it["id"]])
        self.assertEqual(fits("warrior-fury", sword1h), ("one_hand", "off_hand"))      # dual wield
        self.assertEqual(fits("warrior-fury", sword2h), ())                            # ...and only dual wield
        self.assertEqual(fits("warrior-fury", shield), ())
        self.assertEqual(fits("warrior-arms", sword2h), ("two_hand",))
        self.assertEqual(fits("warrior-arms", sword1h), ())
        self.assertEqual(fits("ret-paladin", sword1h), ("one_hand",))                  # no dual wield
        self.assertEqual(fits("ret-paladin", shield), ("off_hand",))
        self.assertEqual(fits("rogue-mutilate", sword2h), ())
        self.assertEqual(fits("warrior-fury", plate), ("chest",))
        self.assertEqual(fits("rogue-mutilate", plate), ())
        self.assertEqual(fits("rogue-mutilate", cloak), ("back",))
        self.assertEqual(fits("shadow-priest", wand), ("ranged",))
        self.assertEqual(fits("shadow-priest", bow), ())
        self.assertEqual(fits("hunter-marksmanship", bow), ("ranged",))
        self.assertEqual(fits("shadow-priest", staff), ("two_hand",))
        self.assertEqual(fits("shadow-priest", held), ("off_hand",))
        self.assertEqual(fits("shadow-priest", sword1h), ())
        self.assertEqual(fits("shadow-priest", priest_only), ("head",))
        self.assertEqual(fits("mage-fire", priest_only), ())
        self.assertEqual(fits("mage-fire", suffix), ())                                # random suffix: no stats of its own

    def test_valid(self):
        items = [{"id": 1, "type": 13, "weaponType": 9, "handType": 4}, {"id": 2, "type": 13, "weaponType": 9, "handType": 2, "unique": True},
                 {"id": 3, "type": 13, "weaponType": 9, "handType": 2}, {"id": 4, "type": 11}, {"id": 5, "type": 11},
                 {"id": 6, "type": 1, "limitCategory": 9, "limitQuantity": 1}, {"id": 7, "type": 9, "limitCategory": 9, "limitQuantity": 1}]
        S = Search(fake("warrior-fury", items), None, "orc")
        g = lambda **kw: {k: f"item_{v}" for k, v in kw.items()}   # noqa: E731
        self.assertTrue(S.valid(g(main_hand=3, off_hand=3)))
        self.assertFalse(S.valid(g(main_hand=2, off_hand=2)))                           # unique
        self.assertFalse(S.valid(g(main_hand=1, off_hand=3)))                           # two-hander + off hand
        self.assertFalse(S.valid(g(off_hand=3)))
        self.assertFalse(S.valid(g(finger1=4, finger2=4)))
        self.assertTrue(S.valid(g(finger1=4, finger2=5)))
        self.assertFalse(S.valid(g(head=6, legs=7)))                                    # one crafted tier piece at a time
        self.assertTrue(S.valid(g(head=6)))

    def test_pvp_faction(self):
        D = fake("hunter-marksmanship", [{"id": 1, "type": 1, "name": "Field Marshal's Chain Helm", "sources": [{"pvp": {}}]},
                                         {"id": 2, "type": 1, "name": "Warlord's Chain Helmet", "sources": [{"pvp": {}}]}])
        self.assertFalse(D.faction_ok(1, "orc")); self.assertTrue(D.faction_ok(2, "orc"))
        self.assertTrue(D.faction_ok(1, "dwarf")); self.assertFalse(D.faction_ok(2, "night_elf"))

    def test_pvp_rank(self):
        from guide.data import pvp_rank
        self.assertEqual(pvp_rank("Marshal's Silk Leggings"), (12, "Marshal"))
        self.assertEqual(pvp_rank("Field Marshal's Coronet"), (13, "Field Marshal"))
        self.assertEqual(pvp_rank("Knight-Lieutenant's Silk Boots"), (7, "Knight-Lieutenant"))
        self.assertEqual(pvp_rank("General's Chain Wristguards"), (12, "General"))
        self.assertIsNone(pvp_rank("Don Julio's Band"))

    def test_high_rank_pvp_gear_is_out(self):
        D = fake("warrior-fury", [{"id": 1, "type": 7, "name": "Marshal's Plate Gauntlets", "sources": [{"pvp": {}}]},
                                  {"id": 2, "type": 7, "name": "Lieutenant Commander's Plate Gauntlets", "sources": [{"pvp": {}}]}])
        self.assertFalse(D.available(1)); self.assertTrue(D.available(2))

    def test_unreleased_quest_rewards_are_out(self):
        D = fake("warrior-fury", [{"id": 1, "type": 13, "name": "A", "sources": [{"quest": {"id": 8573}}]},
                                  {"id": 2, "type": 13, "name": "B", "sources": [{"quest": {"id": 8573}}, {"drop": {}}]}])
        D.later = {8573}
        self.assertFalse(D.available(1)); self.assertTrue(D.available(2))

    def test_excluded_items(self):
        D = fake("warrior-fury", [{"id": 1, "type": 13, "name": "Earthstrike", "sources": [{"quest": {}}]}])
        self.assertTrue(D.available(1))
        D.excluded = {"earthstrike"}
        self.assertFalse(D.available(1))

    def test_exclude_file(self):
        from unittest import mock
        from guide.data import excluded
        self.assertIn("earthstrike", excluded("warrior-fury"))
        self.assertIn("talisman of ascendance", excluded("mage-fire"))
        with mock.patch("builtins.open", mock.mock_open(read_data="A Thing | shadow-priest, mage-fire  # why\nOther\n")):
            self.assertEqual(excluded("shadow-priest"), ["a thing", "other"])        # only for the builds named on its line
            self.assertEqual(excluded("warrior-fury"), ["other"])

    def test_stale(self):
        import json
        from unittest import mock
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run, "SITE", d):
            self.assertTrue(run.stale("shadow-priest", "v1.0.95"))                 # never simmed
            os.makedirs(os.path.join(d, "shadow-priest"))
            json.dump(result("shadow-priest"), open(run.out_path("shadow-priest"), "w"))
            with mock.patch.object(run, "excluded", lambda k: []):
                self.assertFalse(run.stale("shadow-priest", "v1.0.95"))
                self.assertTrue(run.stale("shadow-priest", "v1.0.96"))             # a new WoWSims
            with mock.patch.object(run, "excluded", lambda k: ["earthstrike"]):
                self.assertFalse(run.stale("shadow-priest", "v1.0.95"))            # excluded, but not on this page
            with mock.patch.object(run, "excluded", lambda k: ["deepburn mantle"]):
                self.assertTrue(run.stale("shadow-priest", "v1.0.95"))             # excluded and on the page

    def test_area_stats_both_formats(self):
        w = {"5": .5}
        old = ep_stats({}, [{"areaType": 5, "stats": {"5": 10}}], w)
        new = ep_stats({}, [{"areaType": 5, "unitStats": {"stats": [0, 0, 0, 0, 0, 10]}}], w)
        self.assertAlmostEqual(old, new)
        self.assertGreater(new, 0)

class Runs(unittest.TestCase):
    def sets(self, dps):
        """run_spec with a fake search that returns the given DPS per set; -> the order searched, and the results."""
        order = []
        class FakeSearch:
            def __init__(self, D, S, race, log=None, **opts):
                self.o = opts
            def run(self, g0, reuse=None):
                k = "notier" if self.o.get("tokens") is False else f"tier{self.o['tier']}" if self.o.get("tier") else \
                    "preraid" if self.o.get("preraid") else "plain"
                order.append((k, g0.get("from")))
                return {"gear": {"from": k}, "dps": dps[k], "next": {}, "pieces": [], "cands": {}, "weights": {}}
        D = fake("warrior-fury", [])
        D.tier = {"head": 1, "chest": 2, "legs": 3, "feet": 4}
        D.tier_ids = {1, 2, 3, 4}
        sim = mock.Mock(text="")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run, "SITE", d), mock.patch.object(run, "Data", lambda v, sp: D), \
             mock.patch.object(run, "Sim", lambda *a: sim), mock.patch.object(run, "cli", lambda v: ""), \
             mock.patch.object(run, "calibrate", lambda *a: 1), mock.patch.object(run, "Search", FakeSearch), \
             mock.patch.object(run, "base_gear", lambda t: {"from": "preset"}), \
             mock.patch.object(run, "detail", lambda D, res: [{"id": {"tier4": 1}.get(res["gear"]["from"], 9)}]):
            out = run.run_spec(BY_KEY["warrior-fury"], "v1", log=lambda *a: None)
        return order, {v["key"]: v for v in out["variants"]}, [v["key"] for v in out["variants"]]

    def test_best_in_slot_starts_from_the_best_set_and_never_sims_lower(self):
        order, R, keys = self.sets({"notier": 1000, "tier2": 1010, "tier4": 1040, "plain": 1030, "preraid": 900})
        self.assertEqual(order[:4], [("notier", "preset"), ("tier2", "notier"), ("tier4", "notier"), ("plain", "tier4")])
        self.assertEqual(keys[:4], ["raid", "notier", "tier2", "tier4"])          # the page still leads with it
        self.assertEqual(R["raid"]["dps"], 1040)                                    # the search lost to 4pc: 4pc's set is kept
        self.assertEqual(R["raid"]["raw"], {"from": "tier4"})
        self.assertIn("1 raid tier piece.", R["raid"]["why"])

    def test_best_in_slot_keeps_its_own_set_when_it_wins(self):
        order, R, _ = self.sets({"notier": 1050, "tier2": 1010, "tier4": 1040, "plain": 1055, "preraid": 900})
        self.assertEqual(order[3], ("plain", "notier"))
        self.assertEqual(R["raid"]["dps"], 1055)
        self.assertIn("No raid tier pieces", R["raid"]["why"])
        self.assertEqual(order[4][1], "plain")                                      # the later sets start from best in slot

class Changes(unittest.TestCase):
    def test_paths_decide_when_claude_cannot(self):
        from guide import changes
        keys = ["mage-fire", "warrior-fury", "hunter-marksmanship"]
        d = lambda *fs: {"files": [("modified", 3, f) for f in fs], "cut": False}      # noqa: E731
        self.assertEqual(changes.by_path(d("ui/specs/mage/presets.ts", "sim/mage/fire/TestFire.results", "README.md"), keys)[0], set())
        self.assertEqual(changes.by_path(d("sim/hunter/pets.go", "ui/x.tsx"), keys)[0], {"hunter-marksmanship"})
        self.assertEqual(changes.by_path(d("sim/core/spell.go"), keys)[0], set(keys))
        self.assertEqual(changes.by_path({"files": [], "cut": True}, keys)[0], set(keys))

    def test_a_checked_version_counts_and_unaffected_builds_are_marked(self):
        from guide import changes
        with tempfile.TemporaryDirectory() as d, mock.patch.object(run, "SITE", d), mock.patch.object(render, "SITE", d):
            for k in ("shadow-priest", "mage-fire"):
                os.makedirs(os.path.join(d, k)); R = result(k)
                __import__("json").dump(R, open(run.out_path(k), "w"))
            self.assertTrue(run.stale("mage-fire", "v2"))
            self.assertFalse(run.stale("mage-fire", "v2", ours=True))
            seen = {}
            def worth(by, ver, log):
                seen.update(by); return {"shadow-priest": (True, "priest changed"), "mage-fire": (False, "nothing for mages")}
            with mock.patch.object(changes, "worth", worth):
                todo = run.judge(["shadow-priest", "mage-fire"], "v2", log=lambda m: None)
            self.assertEqual(seen, {"v1.0.95": ["shadow-priest", "mage-fire"]})
            self.assertEqual(todo, ["shadow-priest"])
            self.assertFalse(run.stale("mage-fire", "v2")); self.assertTrue(run.stale("mage-fire", "v3"))
            self.assertTrue(run.stale("shadow-priest", "v2"))
            self.assertIn("nothing that affects this build changed up to v2", open(os.path.join(d, "mage-fire", "index.html")).read())

class Pages(unittest.TestCase):
    def test_page(self):
        h = render.page(result("shadow-priest"), BY_KEY["shadow-priest"])
        self.assertIn("Shadow Priest BiS", h)
        self.assertIn('href="https://www.wowhead.com/forever/item=278946"', h)
        self.assertIn("Dreamless &lt;Sky&gt; Epaulets", h)          # names are escaped
        self.assertIn("-74.8", h)                                   # pre-raid vs raid
        self.assertIn('id="preraid"', h)
        self.assertIn("spell damage 0.61", h)
        self.assertIn("guide/specs/shadow-priest.siml", h)
        self.assertNotIn("{", h.split("<style>")[0])               # no template leftovers before the CSS
        self.assertNotRegex(h.split("</style>")[1], r"\{[a-z_]+\}")
        self.assertIn(CLASSES["warrior"]["color"], render.page(result("warrior-fury"), BY_KEY["warrior-fury"]))

    def test_index(self):
        h = render.index({"shadow-priest": result("shadow-priest")})
        self.assertIn('href="shadow-priest/"', h)
        self.assertIn(">1055<", h); self.assertIn(">1040<", h); self.assertIn(">980<", h)
        self.assertIn("not simmed yet", h)                           # the builds with no results
        for c in CLASSES.values():
            self.assertIn(c["name"], h)

class Tools(unittest.TestCase):
    def test_journal(self):
        lua = ('    { key = "raid_barrow", name = "Barrow Deeps", size = 10,\n'
               '        ["Umbrinoth"] = { face = 1, loot = {278946,278947}, odds = {1,2} },\n'
               '        key = "ubrs", name = "Upper Spire", zone = "x", family = "Blackrock Spire",\n'
               '            { n = "Gyth", npc = 1, at = { 1, 2 }, loot = {12345} },\n')
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(lua)
        got = journal.parse(f.name, "raid")
        self.assertEqual(got[278946], ["Barrow Deeps", "Umbrinoth", "raid"])
        self.assertEqual(got[12345], ["Upper Blackrock Spire", "Gyth", "raid"])

    def test_journal_bosses(self):
        # today's journal: a boss row has nested tables (at = { x, y }) before its loot; odds line up with the loot
        lua = ('    { key = "raid_hyjal", mapInstance = 1,\n'
               '        name = "Mount Hyjal", aka = "Hyjal Summit", size = 20, bosses = { "Bandalar",\n'
               '        "The Wild King" }, info = {\n'
               '        ["Bandalar"] = { f = 1, at = { 40, 51 }, face = 1, loot = {278509,278202}, odds = {13,2.7}, tip = "x" },\n'
               '        ["The Wild King"] = { f = 4, at = { 51, 52 }, loot = {278488}, spells = {1,2} },\n'
               '    }, rewards = { { title = "The Wild King Must Die", items = {294110}, boss = "The Wild King" } } },\n')
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(lua)
        self.assertEqual(journal.parse(f.name, "raid")[278202], ["Hyjal Summit", "Bandalar", "raid"])
        self.assertEqual(journal.bosses(f.name), [{"raid": "Hyjal Summit", "size": 20, "bosses": [
            {"name": "Bandalar", "loot": [[278509, 13.0], [278202, 2.7]], "quest": []},
            {"name": "The Wild King", "loot": [[278488, None]], "quest": [["The Wild King Must Die", [294110]]]}]}])

    def test_loot_page(self):
        from guide import loot
        def res(best, nxt):
            row = lambda i, n, **k: {"id": i, "name": n, "q": 4, "icon": "inv_x", "src": "somewhere", **k}
            return {"variants": [{"key": "raid", "rows": [{"slot": "head", **row(*best), "kind": "raid",
                                                           "next": [row(i, n, delta=d) for i, n, d in nxt]}]}]}
        all_r = {"warrior-fury": res((1, "Crown"), [(2, "Lionheart", -9.9)]), "ret-paladin": res((2, "Lionheart"), [(1, "Crown", -4.5)])}
        want = loot.wanted(all_r)
        self.assertEqual([(p, d, k) for p, d, k, _ in want[1]], [(1, 0.0, "warrior-fury"), (2, -4.5, "ret-paladin")])
        raids = [{"raid": "Barrow Deeps", "size": 10, "bosses": [{"name": "Umbrinoth", "loot": [[2, 12.0]], "quest": []}]},
                 {"raid": "Hyjal Summit", "size": 20, "bosses": [{"name": "The Wild King", "loot": [[1, 3.3]], "quest": []}]}]
        h = loot.page(all_r, raids)
        self.assertLess(h.index('id="hyjal-summit-the-wild-king"'), h.index('id="barrow-deeps-umbrinoth"'))     # Hyjal first
        self.assertIn("20-player raid", h); self.assertIn("10-player raid", h)
        self.assertIn('3.3%<span class="tag ultra">ultra rare</span>', h)
        self.assertRegex(h, r'2nd best</span><a class="chip"[^>]*href="\.\./ret-paladin/"[^>]*>[^<]*<small>-4\.5')
        self.assertIn('<a href="#hyjal-summit" data-tab="hyjal-summit">Hyjal Summit <small>20</small></a>', h)     # a tab per raid
        self.assertRegex(h, r'<table class="over">.*?<a href="#hyjal-summit-the-wild-king"><b>The Wild King</b></a></td><td class="n">1</td><td class="n">1</td>')
        self.assertEqual(h.split('<div class="panel" id="chase"')[1].split("</section>")[0].count("<tr>"), 2)      # the heading row + the one rare drop that is best in slot
        self.assertIn('"id":1,"n":"Crown"', h)                         # the search box's data
        self.assertNotRegex(h.split("</style>")[1].split("const D=")[0], r"\{[a-z_]+\}")

    def test_journal_name_on_a_later_line(self):
        # the raid's name comes lines after its key; quest rewards and trash drops count too
        lua = ('    { key = "raid_onyxia", name = "Onyxia\'s Lair", info = {\n'
               '        Onyxia = { face = 1, loot = {17068} },\n'
               '    }, rewards = { { title = "Head of Onyxia", items = {18406} } } },\n'
               '    { key = "raid_barrow", mapInstance = 3052,\n'
               '        floors = { { 1, "Vor\'danaar Prison" } },\n'
               '        name = "Barrow Deeps", size = 10, info = {\n'
               '        ["Umbrinoth"] = { secret = true, loot = {278990} },\n'
               '    }, uncertain = {278972}, rewards = { { title = "The Darkened Glaive", items = {276786} } }, trash = {278991} },\n')
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
            f.write(lua)
        got = journal.parse(f.name, "raid")
        self.assertEqual(got[17068], ["Onyxia's Lair", "Onyxia", "raid"])
        self.assertEqual(got[278990], ["Barrow Deeps", "Umbrinoth", "raid"])
        self.assertEqual(got[276786], ["Barrow Deeps", "Quest: The Darkened Glaive", "raid"])
        self.assertEqual(got[278972][:2], ["Barrow Deeps", "Trash"]); self.assertEqual(got[278991][:2], ["Barrow Deeps", "Trash"])
        self.assertEqual(got[18406][0], "Onyxia's Lair")

    def test_build_over_defaults(self):
        d = {"raidBuffs": {"a": True}, "player": {"race": "RaceOrc", "talentsString": "1", "consumables": {"flaskId": 1, "foodId": 2},
                                                  "hunter": {"options": {"classOptions": {"ammo": "A", "petUptime": 1}}}}}
        b = {"player": {"talentsString": "2", "consumables": {"flaskId": 9}, "hunter": {"options": {"classOptions": {"petType": "Raptor"}}}}}
        o = presets.over(d, b)
        self.assertEqual(o["player"]["talentsString"], "2")
        self.assertEqual(o["player"]["race"], "RaceOrc")
        self.assertEqual(o["player"]["consumables"], {"flaskId": 9})                    # a section the build names replaces the default's
        self.assertEqual(o["player"]["hunter"]["options"]["classOptions"], {"ammo": "A", "petUptime": 1, "petType": "Raptor"})
        self.assertEqual(d["player"]["talentsString"], "1")                             # the defaults are untouched

    def test_ts_block(self):
        ts = "export const DefaultRaidBuffs = RaidBuffs.create({\n\tpowerWordFortitude: true,\n\tbattleShout: 1, // Rank 6\n\tx: TristateEffect.TristateEffectImproved,\n});"
        self.assertEqual(presets.ts_block(ts, "DefaultRaidBuffs"), {"powerWordFortitude": True, "battleShout": 1, "x": 2})
        self.assertIsNone(presets.ts_block(ts, "Nope"))

if __name__ == "__main__":
    unittest.main()
