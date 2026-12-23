"""Every DPS build the guide covers, and what each class can wear.
A build's sim setup is guide/specs/<key>.siml (written by tools/presets.py from WoWSims' own preset)."""

ALLIANCE, HORDE = 1, 2
FACTION = {"human": ALLIANCE, "dwarf": ALLIANCE, "night_elf": ALLIANCE, "gnome": ALLIANCE, "high_order_skyborne": ALLIANCE,
           "orc": HORDE, "undead": HORDE, "tauren": HORDE, "troll": HORDE, "windshaper_skyborne": HORDE}
RACE_NAME = {"human": "Human", "dwarf": "Dwarf", "night_elf": "Night Elf", "gnome": "Gnome", "high_order_skyborne": "High Order Skyborne",
             "orc": "Orc", "undead": "Undead", "tauren": "Tauren", "troll": "Troll", "windshaper_skyborne": "Windshaper Skyborne"}

# WoWSims enums: armor 1 cloth, 2 leather, 3 mail, 4 plate.  weapons 1 axe, 2 dagger, 3 fist, 4 mace, 5 held in off hand,
# 6 polearm, 7 shield, 8 staff, 9 sword (True: the two-handed kind too).  ranged 1 bow, 2 crossbow, 3 gun, 4 thrown,
# 5 wand, 6 idol, 7 libram, 8 totem.   From ui/sim/player/classes/capabilities_auto_gen.ts.
CLASSES = {
    "warrior": dict(id=1, name="Warrior", color="#c69b6d", armor={1, 2, 3, 4}, ranged={1, 2, 3, 4},
                    weapons={1: True, 2: False, 3: False, 4: True, 5: False, 6: True, 7: False, 8: True, 9: True},
                    races=["orc", "undead", "tauren", "troll", "windshaper_skyborne", "human", "dwarf", "night_elf", "gnome", "high_order_skyborne"]),
    "paladin": dict(id=2, name="Paladin", color="#f48cba", armor={1, 2, 3, 4}, ranged={7},
                    weapons={1: True, 4: True, 5: False, 6: True, 7: False, 9: True}, races=["human", "dwarf", "undead"]),
    "hunter": dict(id=3, name="Hunter", color="#aad372", armor={1, 2, 3}, ranged={1, 2, 3},
                   weapons={1: True, 2: False, 3: False, 6: True, 8: True, 9: True},
                   races=["orc", "tauren", "troll", "windshaper_skyborne", "human", "dwarf", "night_elf", "high_order_skyborne"]),
    "rogue": dict(id=4, name="Rogue", color="#fff468", armor={1, 2}, ranged={1, 2, 3, 4},
                  weapons={1: False, 2: False, 3: False, 4: False, 5: False, 9: False},
                  races=["orc", "undead", "troll", "windshaper_skyborne", "human", "dwarf", "night_elf", "gnome", "high_order_skyborne"]),
    "priest": dict(id=5, name="Priest", color="#e8e8f0", armor={1}, ranged={5}, weapons={2: False, 4: False, 5: False, 8: True},
                   races=["undead", "troll", "human", "dwarf", "night_elf", "gnome"]),
    "shaman": dict(id=7, name="Shaman", color="#2f8fe6", armor={1, 2, 3}, ranged={8},
                   weapons={1: True, 2: False, 3: False, 4: True, 5: False, 7: False, 8: True},
                   races=["orc", "tauren", "troll", "windshaper_skyborne", "dwarf"]),
    "mage": dict(id=8, name="Mage", color="#3fc7eb", armor={1}, ranged={5}, weapons={2: False, 5: False, 8: True, 9: False},
                 races=["orc", "undead", "troll", "human", "gnome", "high_order_skyborne"]),
    "warlock": dict(id=9, name="Warlock", color="#8788ee", armor={1}, ranged={5}, weapons={2: False, 5: False, 8: True, 9: False},
                    races=["orc", "undead", "troll", "human", "gnome"]),
    "druid": dict(id=11, name="Druid", color="#ff7c0a", armor={1, 2}, ranged={6},
                  weapons={2: False, 3: False, 4: True, 5: False, 6: True, 8: True},
                  races=["tauren", "windshaper_skyborne", "night_elf", "high_order_skyborne"]),
}

def _s(key, cls, name, spec, race, tier, src, phys=False, dual=False, hands=None, apl=None):
    """key: the page's folder and siml file.  spec: the sim's spec name.  tier: the class's Tier 1 set for this role.
    src: the upstream preset files (tools/presets.py); apl: a rotation file to use in place of the preset's "simple" one.  phys: weapon damage matters, so weapons are also picked by DPS.
    dual: can hold a weapon in the off hand.  hands: "2h" or "dw" when the talents only work with that."""
    return dict(key=key, cls=cls, name=name, spec=spec, race=race, tier=tier, phys=phys, dual=dual, hands=hands, apl=apl, **{"from": src})

H, R, W = "hunter/dps/", "paladin/retribution/", "warlock/dps/builds/"
SPECS = [
    _s("shadow-priest", "priest", "Shadow Priest", "dps_priest", "undead", "Raiments of Conviction", ["priest/dps/defaults.siml"]),
    _s("balance-druid", "druid", "Balance Druid", "balance_druid", "tauren", "Grovekeeper Eclipse", ["druid/balance/defaults.siml"]),
    _s("feral-cat", "druid", "Feral Cat Druid", "feral_cat_druid", "tauren", "Grovekeeper Ferocity", None, phys=True),
    _s("hunter-marksmanship", "hunter", "Marksmanship Hunter", "hunter", "orc", "Wildstalker Armor", [H + "defaults.siml", H + "builds/mm.siml"], phys=True, dual=True),
    _s("hunter-beast-mastery", "hunter", "Beast Mastery Hunter", "hunter", "orc", "Wildstalker Armor", [H + "defaults.siml", H + "builds/bm.siml"], phys=True, dual=True),
    _s("hunter-survival", "hunter", "Survival Hunter", "hunter", "orc", "Wildstalker Armor", [H + "defaults.siml", H + "builds/sv.siml"], phys=True, dual=True),
    _s("hunter-survival-weave", "hunter", "Survival Hunter (melee weave)", "hunter", "orc", "Wildstalker Armor", [H + "defaults.siml", H + "builds/sv_weave.siml"], phys=True, dual=True),
    _s("hunter-survival-melee", "hunter", "Survival Hunter (melee)", "hunter", "orc", "Wildstalker Armor", [H + "defaults.siml", H + "builds/sv_melee.siml"], phys=True, dual=True),
    _s("mage-fire", "mage", "Fire Mage", "mage", "troll", "Manaflare Regalia", None),
    _s("mage-frostfire", "mage", "Frostfire Mage", "mage", "troll", "Manaflare Regalia", None),
    _s("mage-arcane", "mage", "Arcane Mage", "mage", "troll", "Manaflare Regalia", None),
    _s("mage-arcane-fire", "mage", "Arcane Fire Mage", "mage", "troll", "Manaflare Regalia", None),
    _s("mage-frost", "mage", "Frost Mage (Incineration)", "mage", "troll", "Manaflare Regalia", None),
    _s("mage-frost-meditation", "mage", "Frost Mage (Meditation)", "mage", "troll", "Manaflare Regalia", None),
    _s("ret-paladin", "paladin", "Retribution Paladin (Unsealed Wrath)", "retribution_paladin", "undead", "Justice Battlegear", [R + "defaults.siml"], phys=True, apl=R + "apls/default.apl.siml"),
    _s("ret-paladin-holy-shock", "paladin", "Retribution Paladin (Holy Shock)", "retribution_paladin", "undead", "Justice Battlegear", [R + "defaults.siml", R + "builds/holy_shock.siml"], phys=True, apl=R + "apls/holy_shock.apl.siml"),
    _s("rogue-combat-swords", "rogue", "Combat Rogue (Sinister Strike)", "rogue", "orc", "Grimstitch Armor", None, phys=True, dual=True, hands="dw"),
    _s("rogue-combat-daggers", "rogue", "Combat Rogue (Backstab)", "rogue", "orc", "Grimstitch Armor", None, phys=True, dual=True, hands="dw"),
    _s("rogue-combat-venom", "rogue", "Combat Rogue (Venom)", "rogue", "orc", "Grimstitch Armor", None, phys=True, dual=True, hands="dw"),
    _s("rogue-mutilate", "rogue", "Assassination Rogue (Mutilate)", "rogue", "orc", "Grimstitch Armor", None, phys=True, dual=True, hands="dw"),
    _s("rogue-death-mark", "rogue", "Subtlety Rogue (Death Mark)", "rogue", "orc", "Grimstitch Armor", None, phys=True, dual=True, hands="dw"),
    _s("rogue-hemo", "rogue", "Subtlety Rogue (Hemorrhage, Seal Fate)", "rogue", "orc", "Grimstitch Armor", None, phys=True, dual=True, hands="dw"),
    _s("elemental-shaman", "shaman", "Elemental Shaman", "elemental_shaman", "troll", "The Spiritcaller's Storm", ["shaman/elemental/defaults.siml"]),
    _s("enhancement-shaman", "shaman", "Enhancement Shaman", "enhancement_shaman", "orc", "The Spiritcaller's Rage", ["shaman/enhancement/defaults.siml"], phys=True),
    _s("warlock-destruction", "warlock", "Destruction Warlock", "warlock", "orc", "Demonheart Raiment", [W + "destro.build.json"]),
    _s("warlock-affliction", "warlock", "Affliction Warlock (Wrack)", "warlock", "orc", "Demonheart Raiment", [W + "aff_wrack.build.json"]),
    _s("warlock-demonology-fire", "warlock", "Demonology Warlock (Fire Brand)", "warlock", "orc", "Demonheart Raiment", [W + "demo_fire_brand.build.json"]),
    _s("warlock-demonology-shadow", "warlock", "Demonology Warlock (Shadow Brand)", "warlock", "orc", "Demonheart Raiment", [W + "demo_shadow_brand.build.json"]),
    _s("warrior-fury", "warrior", "Fury Warrior", "dps_warrior", "orc", "Battlegear of Glory", None, phys=True, dual=True, hands="dw"),
    _s("warrior-fury-2h", "warrior", "Fury Warrior (two-hander)", "dps_warrior", "orc", "Battlegear of Glory", None, phys=True, dual=True, hands="2h"),
    _s("warrior-arms", "warrior", "Arms Warrior", "dps_warrior", "orc", "Battlegear of Glory", None, phys=True, dual=True, hands="2h"),
]
# Builds kept on the site (at the bottom of the front page) but no longer re-simmed: every build that isn't its spec's
# top Raid BiS DPS (v1.0.130 run). To bring one back, take it out of here.
UNUSED = {"hunter-survival", "hunter-survival-melee", "mage-frostfire", "mage-arcane", "mage-frost", "ret-paladin-holy-shock",
          "rogue-combat-swords", "rogue-combat-daggers", "rogue-hemo", "warlock-demonology-shadow", "warrior-fury-2h"}
for _sp in SPECS:
    _sp["unused"] = _sp["key"] in UNUSED
BY_KEY = {s["key"]: s for s in SPECS}
