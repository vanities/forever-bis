"""Offline checks (no downloads, no sims): the parts that turn data into sims and pages."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from guide import render
from guide.search import ep_stats
from guide.sim import make
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import journal

RESULT = {"version": "v1.0.95", "generated": 1797636600, "iterations": 20000, "variants": [
    {"key": "raid", "label": "Raid BiS", "why": "Everything", "dps": 1054.8, "pieces": [], "race": "undead", "hyjal": True,
     "preraid": False, "rows": [{"slot": "shoulder", "id": 278946, "name": "Deepburn Mantle", "q": 4, "icon": "inv_shoulder_03",
                                 "kind": "raid", "src": "Umbrinoth (Barrow Deeps)", "ench": "Shadow Mantle of the Dawn",
                                 "next": [{"id": 1, "name": "Dreamless <Sky> Epaulets", "q": 4, "icon": "x", "src": "s", "delta": -9.3}]}]},
    {"key": "preraid", "label": "Pre-raid BiS", "why": "No raids", "dps": 980.0, "pieces": [], "race": "undead", "hyjal": True,
     "preraid": True, "rows": []}]}

class T(unittest.TestCase):
    def test_make(self):
        s = make({"head": "crown_of_the_hollow_queen + arcanum_of_focus"}, race="troll", iters=1234, hyjal=True)
        self.assertIn("  race troll", s)
        self.assertIn("iterations 1234", s)
        self.assertIn("area_types forest_grassland, mountainous", s)
        self.assertIn("  head       crown_of_the_hollow_queen + arcanum_of_focus\n", s)
        self.assertNotIn("spellweavers_turban", s)               # the base file's gear is replaced, not added to
        self.assertNotIn("area_types", make({}, hyjal=False))

    def test_area_stats_both_formats(self):
        old = ep_stats({}, [{"areaType": 5, "stats": {"5": 10}}])
        new = ep_stats({}, [{"areaType": 5, "unitStats": {"stats": [0, 0, 0, 0, 0, 10]}}])
        self.assertAlmostEqual(old, new)
        self.assertGreater(new, 0)

    def test_page(self):
        h = render.page(RESULT)
        self.assertIn("Shadow Priest BiS", h)
        self.assertIn('href="https://www.wowhead.com/forever/item=278946"', h)
        self.assertIn("Dreamless &lt;Sky&gt; Epaulets", h)          # names are escaped
        self.assertIn("-74.8", h)                                   # pre-raid vs raid
        self.assertIn('id="preraid"', h)
        self.assertNotIn("{", h.split("<style>")[0])               # no template leftovers before the CSS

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

if __name__ == "__main__":
    unittest.main()
