"""Where Forever's loot drops, from the FojjiCore dungeon journal addon (its Raids.lua lists the raids that are out).
WoWSims' item database leaves the new raids' and dungeons' drop sources empty, so the guide reads them from here.
Writes guide/sources.json: item id -> [instance, boss, "raid"|"dungeon"|"world"] ("world": no boss, from FojjiCore_BiS),
and guide/bosses.json: each raid's bosses with their loot and drop odds (the loot page). Run when new content comes out:
    python3 tools/journal.py "<WoW>/_forever_/Interface/AddOns/FojjiCore_DungeonJournal/Data"
"""
import json, os, re, sys

RENAME = {"Blackrock Spire Upper Spire": "Upper Blackrock Spire", "Blackrock Spire Lower Spire": "Lower Blackrock Spire",
          "Stratholme Living": "Stratholme (Live)", "Stratholme Undead": "Stratholme (Undead)"}

def parse(path, kind):
    """item id -> [instance, boss, kind]. An instance is a { key = "...", ... } table; its name may come lines later."""
    text = open(path, encoding="utf-8", errors="ignore").read()
    out, cuts = {}, [m.start() for m in re.finditer(r'\bkey = "[^"]+"', text)]
    for a, b in zip(cuts, cuts[1:] + [len(text)]):
        blk = text[a:b]
        name = re.search(r'\bname = "([^"]+)"', blk)
        if not name:
            continue
        fam, aka = re.search(r'\bfamily = "([^"]+)"', blk), re.search(r'\baka = "([^"]+)"', blk)
        inst = aka.group(1) if aka else (f"{fam.group(1)} {name.group(1)}" if fam else name.group(1))
        inst = RENAME.get(inst, inst)
        def add(ids, who):
            for i in ids.split(","):
                if i.strip():
                    out.setdefault(int(i), [inst, who, kind])
        for line in blk.splitlines():       # a boss is one line: its name, then loot = {...}
            for boss, ids in (re.findall(r'\bn = "([^"]+)".*?\bloot = \{([\d,\s]+)\}', line)
                              + [(x or y, c) for x, y, c in re.findall(r'(?:\["([^"]+)"\]|\b([A-Z]\w+)) = \{(?:[^{}]|\{[^{}]*\})*?\bloot = \{([\d,\s]+)\}', line)]):
                add(ids, boss)
        for title, ids in re.findall(r'\btitle = "([^"]+)", items = \{([\d,\s]+)\}', blk):
            add(ids, "Quest: " + title)
        for ids in re.findall(r'\b(?:trash|uncertain) = \{([\d,\s]+)\}', blk):
            add(ids, "Trash")
    return out

def bosses(path):
    """The raids, boss by boss, for the loot page: [{raid, size, bosses: [{name, loot: [[item id, drop % or None], ...],
    quest: [[quest title, [item ids]], ...]}]}]. Odds are the journal's observed drop percentages."""
    text = open(path, encoding="utf-8", errors="ignore").read()
    out, cuts = [], [m.start() for m in re.finditer(r'\bkey = "[^"]+"', text)]
    for a, b in zip(cuts, cuts[1:] + [len(text)]):
        blk = text[a:b]
        name, order = re.search(r'\bname = "([^"]+)"', blk), re.search(r'\bbosses = \{([^{}]*)\}', blk)
        if not name or not order:
            continue
        aka, size = re.search(r'\baka = "([^"]+)"', blk), re.search(r'\bsize = (\d+)', blk)
        found = {}
        for x, y, ids, odds in re.findall(r'(?:\["([^"]+)"\]|\b([A-Z]\w+)) = \{(?:[^{}]|\{[^{}]*\})*?\bloot = \{([\d,\s]+)\}(?:, odds = \{([\w.,\s]+)\})?', blk):
            ids = [int(i) for i in ids.split(",") if i.strip()]
            odds = [float(o) if re.fullmatch(r"[\d.]+", o.strip()) else None for o in odds.split(",") if o.strip()]
            found[x or y] = [[i, odds[n] if n < len(odds) else None] for n, i in enumerate(ids)]
        quests = {}
        for title, ids, who in re.findall(r'\btitle = "([^"]+)", items = \{([\d,\s]+)\}, boss = "([^"]+)"', blk):
            quests.setdefault(who, []).append([title, [int(i) for i in ids.split(",") if i.strip()]])
        rows = [{"name": n, "loot": found[n], "quest": quests.get(n, [])} for n in re.findall(r'"([^"]+)"', order.group(1)) if n in found]
        if rows:
            out.append({"raid": RENAME.get(aka.group(1) if aka else name.group(1), aka.group(1) if aka else name.group(1)),
                        "size": int(size.group(1)) if size else None, "bosses": rows})
    return out

def world(bis_dir):
    """Items with no boss: FojjiCore_BiS's world drops (a mob's name when one drops it) and its own source notes."""
    out = {}
    wd = open(os.path.join(bis_dir, "WorldDrops.lua"), encoding="utf-8", errors="ignore").read()
    wd = wd[wd.index("Gear.WorldDrops = {"):]
    wd = wd[:wd.index("\n}")]
    for i, mob in re.findall(r'\[(\d+)\]\s*=\s*(?:true|\{\s*"([^"]*)")', wd):
        out[int(i)] = ["", mob or "World drop", "world"]
    pre = open(os.path.join(bis_dir, "GearPreRaid.lua"), encoding="utf-8", errors="ignore").read()
    pre = pre[pre.index("Gear.ItemSource = {"):]
    pre = pre[:pre.index("\n}")]
    for i, kind, who, where in re.findall(r'\[(\d+)\] = \{ "(\w+)", "([^"]*)", "([^"]*)" \}', pre):
        if kind in ("drop", "event"):
            out[int(i)] = [where, who, "world"]
    return out

def later_quests(addons, now=2):
    """Quest ids Questie's Forever data holds back for a later phase (its phase 2 is the raids that are out)."""
    p = os.path.join(addons, "Questie", "Database", "Corrections", "ContentPhases", "Forever.lua")
    if not os.path.exists(p):
        return None
    text, out, phase = open(p, encoding="utf-8", errors="ignore").read(), set(), 0
    for line in text.split("local questsToBlacklistByPhase = {")[1].split("\n}")[0].splitlines():
        m = re.match(r"    \[(\d+)\] = \{", line)
        if m:
            phase = int(m.group(1))
        m = re.match(r"\s+\[(\d+)\] = true", line)
        if m and phase > now:
            out.add(int(m.group(1)))
    return sorted(out)

def main(data_dir):
    src = parse(os.path.join(data_dir, "Raids.lua"), "raid")
    for i, v in parse(os.path.join(data_dir, "Dungeons.lua"), "dungeon").items():
        src.setdefault(i, v)
    addons = os.path.dirname(os.path.dirname(os.path.abspath(data_dir)))
    guide = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "guide")
    later = later_quests(addons)
    if later is not None:       # guide/data.py leaves out an item whose only sources are these quests
        json.dump(later, open(os.path.join(guide, "quests_later.json"), "w"))
        print(f"{len(later)} quests not released yet -> quests_later.json")
    bis = os.path.join(addons, "FojjiCore_BiS")
    if os.path.isdir(bis):      # "world" rows only stand in where WoWSims itself names no source (guide/data.py)
        for i, v in world(bis).items():
            src.setdefault(i, v)
    raids = bosses(os.path.join(data_dir, "Raids.lua"))       # the loot page (guide/loot.py)
    json.dump(raids, open(os.path.join(guide, "bosses.json"), "w"), indent=0)
    print(f"{sum(len(r['bosses']) for r in raids)} raid bosses -> bosses.json")
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "guide", "sources.json")
    json.dump({str(k): v for k, v in sorted(src.items())}, open(out, "w"), indent=0)
    print(f"{len(src)} items -> {out}")

if __name__ == "__main__":
    main(sys.argv[1])
