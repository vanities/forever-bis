"""Where Forever's loot drops, from the FojjiCore dungeon journal addon (its Raids.lua lists the raids that are out).
WoWSims' item database leaves the new raids' and dungeons' drop sources empty, so the guide reads them from here.
Writes guide/sources.json: item id -> [instance, boss, "raid"|"dungeon"]. Run when new content comes out:
    python3 tools/journal.py "<WoW>/_forever_/Interface/AddOns/FojjiCore_DungeonJournal/Data"
"""
import json, os, re, sys

RENAME = {"Blackrock Spire Upper Spire": "Upper Blackrock Spire", "Blackrock Spire Lower Spire": "Lower Blackrock Spire",
          "Stratholme Living": "Stratholme (Live)", "Stratholme Undead": "Stratholme (Undead)"}

def parse(path, kind):
    out, inst = {}, None
    for line in open(path, encoding="utf-8", errors="ignore"):
        m = re.search(r'\bkey = "[^"]+", name = "([^"]+)"', line)
        if m:
            fam = re.search(r'family = "([^"]+)"', line)
            aka = re.search(r'aka = "([^"]+)"', line)
            inst = aka.group(1) if aka else (f"{fam.group(1)} {m.group(1)}" if fam else m.group(1))
            inst = RENAME.get(inst, inst)
        for boss, ids in (re.findall(r'\bn = "([^"]+)".*?loot = \{([\d,\s]+)\}', line)
                          + [(a or b, c) for a, b, c in re.findall(r'(?:\["([^"]+)"\]|\b([A-Z]\w+)) = \{[^{}]*?loot = \{([\d,\s]+)\}', line)]):
            for i in ids.split(","):
                if i.strip() and inst:
                    out.setdefault(int(i), [inst, boss, kind])
    return out

def main(data_dir):
    src = parse(os.path.join(data_dir, "Raids.lua"), "raid")
    for i, v in parse(os.path.join(data_dir, "Dungeons.lua"), "dungeon").items():
        src.setdefault(i, v)
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "guide", "sources.json")
    json.dump({str(k): v for k, v in sorted(src.items())}, open(out, "w"), indent=0)
    print(f"{len(src)} items -> {out}")

if __name__ == "__main__":
    main(sys.argv[1])
