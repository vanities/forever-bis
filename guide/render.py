"""<site>/<build>/results.json -> <site>/<build>/index.html and <site>/index.html: static pages, Wowhead tooltips on every item."""
import datetime, html, json, os
from .data import ROOT, SITE
from .specs import SPECS, BY_KEY, CLASSES, RACE_NAME

SLOT = {"finger1": "ring", "finger2": "ring", "trinket1": "trinket", "trinket2": "trinket", "main_hand": "weapon",
        "off_hand": "off hand", "ranged": "wand"}
WH = "https://www.wowhead.com/forever/item="
ICON = "https://wow.zamimg.com/images/wow/icons/medium/{}.jpg"
esc = html.escape

CSS = """
:root{--bg:#121318;--panel:#1a1c23;--panel2:#22252e;--ink:#dcdfe5;--mute:#8d95a1;--line:#2b2f39;--acc:#b48cf0;--acc2:#8f6bd6;
--pos:#62c98f;--neg:#e88a7d;--raid:#b48cf0;--dungeon:#6fb6d9;--crafted:#e0b35a;--rep:#62c98f;--quest:#d9d27a;--vendor:#8d95a1;--world:#8d95a1;--pvp:#e88a7d}
*{box-sizing:border-box}body{background:var(--bg);color:var(--ink);font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;margin:0;padding:18px}
main{max-width:1080px;margin:auto}h1{color:var(--acc);font-size:26px;margin:.1em 0}h2{color:var(--acc);font-size:19px;margin:0 0 .3em}
h3{font-size:15px;margin:1.2em 0 .4em;color:var(--ink)}a{color:var(--acc)}small,.mute{color:var(--mute)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:14px 0}
table{border-collapse:collapse;width:100%}td,th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--mute);font-weight:500;font-size:12px;text-transform:uppercase;letter-spacing:.04em}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.it{display:flex;gap:8px;align-items:center}.it img{width:28px;height:28px;border-radius:5px;border:1px solid #444;flex:none}
.it a{text-decoration:none;font-weight:500}.it a:hover{text-decoration:underline}
.q2{color:#3fcf3f}.q3{color:#3d8fe0}.q4{color:#a970f0}.q5{color:#ff8a1a}img.q3{border-color:#3d8fe0}img.q4{border-color:#a970f0}
.src{font-size:12px}.k-raid{color:var(--raid)}.k-dungeon{color:var(--dungeon)}.k-crafted{color:var(--crafted)}.k-rep{color:var(--rep)}
.k-quest{color:var(--quest)}.k-vendor,.k-world{color:var(--vendor)}.ench{font-size:12px;color:var(--mute)}
.big{font-size:30px;font-weight:600;color:var(--ink)}.pill{display:inline-block;font-size:11px;padding:1px 7px;border-radius:9px;border:1px solid var(--line);color:var(--mute);margin-right:4px}
.pos{color:var(--pos)}.neg{color:var(--neg)}.slot{color:var(--mute);width:72px;text-transform:capitalize}
details summary{cursor:pointer;color:var(--mute);font-size:12px}details[open] summary{color:var(--ink)}
.alts{margin:4px 0 2px}.alts td{font-size:13px;border-bottom:1px dashed var(--line);padding:3px 6px}.alts img{width:20px;height:20px}
nav.top a{margin-right:12px;font-size:13px}tr.main td{background:color-mix(in srgb,var(--acc) 9%,transparent)}
ul{padding-left:20px}li{margin:3px 0}footer{color:var(--mute);font-size:12px;margin:30px 0 10px;text-align:center}
@media(max-width:700px){.hide-s{display:none}body{padding:10px}}
"""

def item(i, name, q, icon, small=False):
    return (f'<span class="it"><img class="q{q}" src="{ICON.format(esc(icon))}" alt="" loading="lazy"'
            f'{" style=width:20px;height:20px" if small else ""}><a class="q{q}" href="{WH}{i}" data-wh-icon-size="small">{esc(name)}</a></span>')

def oh_txt(a):
    return f'<span class="ench"> + {esc(a["oh"])}</span>' if a.get("oh") else ""

def ench_txt(r):
    return f'<div class="ench">{esc(r["ench"])}</div>' if r.get("ench") else ""

def delta(x):
    return f'<span class="{"pos" if x > 0 else "neg"}">{x:+.1f}</span>'

def section(v, top):
    rows = []
    for r in v["rows"]:
        alts = "".join(
            f'<tr><td>{item(a["id"], a["name"], a["q"], a["icon"], True)}'
            f'{oh_txt(a)}</td>'
            f'<td class="src">{esc(a["src"])}</td><td class="n">{delta(a["delta"])}</td></tr>' for a in r["next"])
        nxt = (f'<details><summary>next best</summary><table class="alts">{alts}</table></details>' if alts else "")
        rows.append(f'<tr><td class="slot">{SLOT.get(r["slot"], r["slot"])}</td>'
                    f'<td>{item(r["id"], r["name"], r["q"], r["icon"])}'
                    f'{ench_txt(r)}{nxt}</td>'
                    f'<td class="src k-{r["kind"]} hide-s">{esc(r["src"])}</td></tr>')
    pills = [RACE_NAME.get(v["race"], v["race"]), "Hyjal Summit" if v["hyjal"] else "no area bonus"]
    if v["preraid"]:
        pills.append("pre-raid")
    if v["pieces"]:
        pills.append(f'{len(v["pieces"])}pc tier: ' + ", ".join(v["pieces"]))
    diff = v["dps"] - top
    return (f'<section class="card" id="{v["key"]}"><h2>{esc(v["label"])}</h2>'
            f'<div><span class="big">{v["dps"]:.1f}</span> <span class="mute">DPS</span>'
            f'{"" if v["key"] == "raid" else f" &nbsp;{delta(diff)} <small>vs best</small>"}</div>'
            f'<p>{" ".join(f"<span class=pill>{esc(p)}</span>" for p in pills)}</p><p class="mute">{esc(v["why"])}</p>'
            f'<table><thead><tr><th>Slot</th><th>Item</th><th class="hide-s">Where from</th></tr></thead><tbody>{"".join(rows)}</tbody></table></section>')

HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<style>{css}:root{{--acc:{color};--raid:{color}}}</style><script>const whTooltips={{colorLinks:false,iconizeLinks:false,renameLinks:false}};</script>
<script src="https://wow.zamimg.com/js/tooltips.js"></script></head><body><main>"""
FOOT = ("""<footer>Not affiliated with Blizzard Entertainment. Item data and icons: WoWSims, Wowhead. """
        """Source: <a href="https://github.com/vanities/forever-bis">github.com/vanities/forever-bis</a></footer></main></body></html>""")

def when(R):
    return datetime.datetime.fromtimestamp(R["generated"], datetime.timezone.utc).strftime("%b %d %Y, %H:%M UTC")

def page(R, sp):
    """One build's page."""
    vs, name = R["variants"], sp["name"]
    top = next((v["dps"] for v in vs if v["key"] == "raid"), vs[0]["dps"])
    race = RACE_NAME.get(next((v["race"] for v in vs if v["key"] == "raid"), sp["race"]), sp["race"])
    rank = "".join(
        f'<tr{" class=main" if v["key"] == "raid" else ""}><td><a href="#{v["key"]}">{esc(v["label"])}</a></td>'
        f'<td class="n">{v["dps"]:.1f}</td><td class="n">{"" if v["key"] == "raid" else delta(v["dps"] - top)}</td>'
        f'<td class="mute hide-s">{esc(v["why"])}</td></tr>' for v in vs)
    w = next((v.get("weights") for v in vs if v["key"] == "raid" and v.get("weights")), None)
    weights = ("<li><b>What each stat is worth here</b> (DPS per point, measured by the sim on the starting set; used only to "
               "choose which items get simmed): " + ", ".join(f"{esc(k.replace('_', ' '))} {x:.2f}" for k, x in sorted(w.items(), key=lambda kv: -kv[1]))
               + ".</li>") if w else ""
    head = HEAD.format(title=f"{esc(name)} BiS · WoW Forever", css=CSS, color=CLASSES[sp["cls"]]["color"],
                       desc=f"Simmed best-in-slot gear for {esc(name)} in World of Warcraft: Forever.")
    return f"""{head}
<p><a href="../">← every spec</a></p>
<h1>{esc(name)} BiS · WoW Forever</h1>
<p class="mute">Every set below is a full search with <a href="https://github.com/wowsims/forever">WoWSims Forever</a> {esc(R["version"])}
(updated {when(R)}){f"; nothing that affects this build changed up to {esc(R['checked'])}" if R.get("checked") and R["checked"] != R["version"] else ""}. {"Not the top build of its spec, so it is no longer re-simmed for new WoWSims versions." if sp["unused"] else "Re-simmed when a new WoWSims version changes something that affects the build."}</p>
<nav class="top">{"".join(f'<a href="#{v["key"]}">{esc(v["label"])}</a>' for v in vs)}<a href="#method">How it's simmed</a></nav>
<section class="card"><h2>Ranking</h2><table><thead><tr><th>Set</th><th class="n">DPS</th><th class="n">vs best</th><th class="hide-s">What it is</th></tr></thead>
<tbody>{rank}</tbody></table></section>
{"".join(section(v, top) for v in vs)}
<section class="card" id="method"><h2>How it's simmed</h2><ul>
<li>WoWSims Forever {esc(R["version"])}, {R["iterations"]:,} iterations per sim, 3 minute fight (±5 s) against a level 63 boss. Talents, rotation, raid buffs
and consumables are WoWSims' own preset for this build (<a href="https://github.com/vanities/forever-bis/blob/main/guide/specs/{sp["key"]}.siml">the exact setup</a>). {esc(race)} unless the set says otherwise.</li>
<li><b>Hyjal Summit</b>: the fight counts as forest/grassland + mountainous, so Forever items with area bonuses get them. The <a href="#nobiome">no area bonus</a> set is for everywhere else.</li>
<li><b>The search</b>: every item the class can use is screened slot by slot with short sims (the top by rough stat value, every item with an effect, raid drops,
and for physical specs the hardest-hitting weapons), then the best few per slot are swapped in with full sims until nothing beats the set by more than the sim's noise.
Enchants are picked the same way. "Next best" is each slot's runners-up simmed in the finished set.</li>
{weights}
<li><b>What's in the game</b>: Hyjal Summit, Barrow Deeps and Onyxia's Lair. Molten Core, Blackwing Lair, Zul'Gurub, AQ and Naxxramas loot, the Emerald Dragons' loot and rank 14 PvP gear are left out.
Drop sources for Forever's new raids and dungeons come from the FojjiCore dungeon journal.</li>
<li>Tier 1 token pieces only appear in the tier sets. Random-enchantment ("of the Tiger") items aren't searched: which suffix you get is random.</li>
<li>The sim's numbers are only as good as its model of each item and rotation: a proc the sim doesn't model counts as nothing.</li>
</ul></section>
{FOOT}"""

def index(all_r):
    """The front page: every build, by class, with its best-in-slot and pre-raid DPS."""
    def dps(R, key):
        v = next((v for v in R["variants"] if v["key"] == key), None)
        return f'{v["dps"]:.0f}' if v else ""
    def table(specs):
        rows, last = [], None
        for sp in specs:
            R = all_r.get(sp["key"])
            c = CLASSES[sp["cls"]]
            if c["name"] != last:
                rows.append(f'<tr><th colspan="6" style="color:{c["color"]};padding-top:14px">{esc(c["name"])}</th></tr>')
                last = c["name"]
            if R:
                rows.append(f'<tr><td><a style="color:{c["color"]}" href="{sp["key"]}/">{esc(sp["name"])}</a></td><td class="n">{dps(R, "raid")}</td>'
                            f'<td class="n">{dps(R, "notier")}</td><td class="n">{dps(R, "preraid")}</td>'
                            f'<td class="mute hide-s">{esc(R["version"])}</td><td class="mute hide-s">{when(R)}</td></tr>')
            else:
                rows.append(f'<tr><td class="mute">{esc(sp["name"])}</td><td class="mute" colspan="5">not simmed yet</td></tr>')
        return ('<table><thead><tr><th>Build</th><th class="n">Best in slot</th><th class="n">No raid tier</th><th class="n">Pre-raid</th>'
                f'<th class="hide-s">WoWSims</th><th class="hide-s">Updated</th></tr></thead><tbody>{"".join(rows)}</tbody></table>')
    old = [sp for sp in SPECS if sp["unused"] and sp["key"] in all_r]
    other = f"""<section class="card"><details><summary class="mute">Other builds ({len(old)}), no longer re-simmed</summary>
<p class="mute">Lesser-used variants. Their pages stay as they were last simmed and are not updated for new WoWSims versions.</p>
{table(old)}</details></section>""" if old else ""
    head = HEAD.format(title="DPS BiS guides · WoW Forever", css=CSS, color="#b48cf0",
                       desc="Simmed best-in-slot gear for every DPS spec in World of Warcraft: Forever.")
    return f"""{head}
<h1>DPS BiS guides · WoW Forever</h1>
<p class="mute">Best-in-slot gear for every DPS build, each one a full gear search with <a href="https://github.com/wowsims/forever">WoWSims Forever</a>:
best in slot, without raid tier, with exactly 2 and 4 tier pieces, outside Hyjal Summit, pre-raid, and per race. Re-simmed when a new WoWSims version changes something that affects the build.</p>
<p><a href="loot/"><b>Loot by boss</b></a>: what every raid boss drops, how rare it is, and which builds it is best in slot or next best for. Search any item to see who wants it.</p>
<section class="card">{table([sp for sp in SPECS if not sp["unused"]])}
<p class="mute">DPS on a 3 minute single-target fight in Hyjal Summit with each build's WoWSims preset (rotation, buffs, consumables).
It compares gear sets within a build. Between builds it is only as fair as those presets are alike, so don't read it as a tier list.</p></section>
{other}
{FOOT}"""

def load_all():
    out = {}
    for sp in SPECS:
        p = os.path.join(SITE, sp["key"], "results.json")
        if os.path.exists(p):
            out[sp["key"]] = json.load(open(p))
    return out

def write_all():
    all_r = load_all()
    for key, R in all_r.items():
        open(os.path.join(SITE, key, "index.html"), "w").write(page(R, BY_KEY[key]))
    open(os.path.join(SITE, "index.html"), "w").write(index(all_r))
    from . import loot                                   # the loot-by-boss page reads every build's results
    loot.write(all_r)
    return len(all_r)

if __name__ == "__main__":
    print(f"wrote {write_all()} build pages and the index")
