"""<site>/loot/index.html: every raid boss's drops, how rare each is, and which builds want it.
Nothing is simmed here: it reads the builds' results.json (each slot's best item and its runners-up, already simmed in
that build's finished set) and guide/bosses.json (the bosses' loot and observed drop odds, tools/journal.py)."""
import glob, json, os, re
from .data import ROOT, DATA, SITE, _get
from .specs import SPECS, CLASSES
from .render import HEAD, FOOT, CSS, WH, ICON, SLOT, esc, delta

ULTRA, RARE = 4.5, 8      # drop odds below these (%): the journal's odds fall in three groups, ~11%, ~6% and ~3%
PLACE = {1: "Best in slot", 2: "2nd best", 3: "3rd best", 4: "4th best"}
EXTRA = """
.chip{display:inline-block;font-size:12px;padding:1px 8px;border-radius:9px;border:1px solid currentColor;margin:2px 4px 2px 0;text-decoration:none;white-space:nowrap}
.chip small{color:inherit;opacity:.8}.rank{font-size:11px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em;margin-right:4px}
.tag{display:inline-block;font-size:11px;padding:0 7px;border-radius:9px;margin-left:6px;white-space:nowrap}
.tag.ultra{background:#ff8a1a;color:#111;font-weight:600}.tag.rare{border:1px solid #e0b35a;color:#e0b35a}
tr.bis td{background:color-mix(in srgb,var(--pos) 7%,transparent)}h2 small{font-weight:400;font-size:13px}
.who div{margin:1px 0}
nav.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 0;border-bottom:1px solid var(--line)}
nav.tabs a{padding:8px 16px;border:1px solid var(--line);border-bottom:0;border-radius:8px 8px 0 0;background:var(--panel);color:var(--mute);text-decoration:none;font-weight:600}
nav.tabs a small{font-weight:400;opacity:.8;margin-left:4px;padding:0 6px;border-radius:9px;background:var(--panel2)}
nav.tabs a.on{color:var(--acc);background:var(--panel2);border-color:var(--acc);box-shadow:0 1px 0 var(--panel2)}
.js .panel{display:none}.js .panel.on{display:block}
table.over td{padding:5px 8px}table.over tbody tr:hover td{background:color-mix(in srgb,var(--acc) 8%,transparent)}
.star .it{display:inline-flex;vertical-align:middle}.star img{width:20px;height:20px}
.card.boss{border-left:3px solid var(--acc);scroll-margin-top:10px}.card.boss h2{display:flex;align-items:center;gap:10px;padding-bottom:8px;border-bottom:1px solid var(--line);margin-bottom:6px}
.card.boss h2 small{margin-left:auto;text-align:right}.card.boss h2 small a{color:var(--mute)}
.num{display:inline-flex;align-items:center;justify-content:center;min-width:28px;height:28px;border-radius:8px;background:color-mix(in srgb,var(--acc) 22%,transparent);color:var(--acc);font-size:14px}
#find{position:relative}#q{width:100%;padding:10px 12px;font:inherit;font-size:16px;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:8px}
#q:focus{outline:1px solid var(--acc)}#sug{position:absolute;left:0;right:0;z-index:5;background:var(--panel2);border:1px solid var(--line);border-radius:8px;margin-top:4px;max-height:420px;overflow:auto}
#sug:empty{display:none}#sug div{padding:6px 10px;cursor:pointer;display:flex;gap:8px;align-items:center}#sug div.on,#sug div:hover{background:color-mix(in srgb,var(--acc) 18%,transparent)}
#sug img{width:20px;height:20px;border-radius:4px}#sug small{margin-left:auto;color:var(--mute);white-space:nowrap}#hit{margin-top:12px}#hit:empty{display:none}
"""

# The search box: type an item, pick a suggestion, see who wants it - closest to their best set first.
JS = r"""
const D=__DATA__,B=D.builds,$=id=>document.getElementById(id),q=$('q'),sug=$('sug'),hit=$('hit');
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const img=x=>`<img class="q${x.q}" src="https://wow.zamimg.com/images/wow/icons/medium/${esc(x.icon)}.jpg" alt="">`;
const PLACE={1:'Best in slot',2:'2nd best',3:'3rd best',4:'4th best'};
let list=[],on=0;
function suggest(){
  const s=q.value.trim().toLowerCase();
  if(!s){sug.innerHTML='';return}
  const w=s.split(/\s+/);
  list=D.items.filter(x=>w.every(p=>x.l.includes(p)))
    .sort((a,b)=>(b.l.startsWith(s)-a.l.startsWith(s))||(b.w.length-a.w.length)||a.n.localeCompare(b.n)).slice(0,12);
  on=0;draw();
}
function draw(){
  sug.innerHTML=list.map((x,i)=>`<div data-i="${i}" class="${i==on?'on':''}">${img(x)}<span class="q${x.q}">${esc(x.n)}</span><small>${esc(x.s)}</small></div>`).join('')
    ||'<div class="mute">No item by that name in any build\'s lists or on a raid boss.</div>';
}
function pick(x){
  if(!x)return;
  q.value=x.n;sug.innerHTML='';
  const rows=[...x.w].sort((a,b)=>b[1]-a[1]||a[0]-b[0]);       // 0 behind = it IS their best; then the least DPS lost
  const odds=x.o==null?'':` &middot; drops ${x.o}%${x.o<D.ultra?' <span class="tag ultra">ultra rare</span>':x.o<D.rare?' <span class="tag rare">rare</span>':''}`;
  hit.innerHTML=`<div class="it" style="font-size:16px">${img(x)}<a class="q${x.q}" href="https://www.wowhead.com/forever/item=${x.id}">${esc(x.n)}</a></div>
<p class="mute">${x.a?`<a href="#${x.a}">${esc(x.s)}</a>`:esc(x.s)}${odds}</p>`+(rows.length?
`<table><thead><tr><th>Build</th><th>Slot</th><th>For them it is</th><th class="n">DPS behind their best</th></tr></thead><tbody>${rows.map(r=>
`<tr${r[0]==1?' class=bis':''}><td><a class="chip" style="color:${B[r[2]][1]}" href="../${r[2]}/">${esc(B[r[2]][0])}</a></td><td class="slot">${esc(r[3])}</td>
<td>${PLACE[r[0]]||'#'+r[0]}</td><td class="n">${r[0]==1?'<span class="pos">best</span>':`<span class="neg">${r[1].toFixed(1)}</span>`}</td></tr>`).join('')}</tbody></table>`
:'<p class="mute">In no DPS build\'s top 4 for its slot: healer or tank gear, a token, or outclassed for everyone.</p>');
  if(window.$WowheadPower)$WowheadPower.refreshLinks();
}
q.addEventListener('input',suggest);
q.addEventListener('keydown',e=>{
  if(e.key=='ArrowDown'||e.key=='ArrowUp'){on=(on+(e.key=='ArrowDown'?1:list.length-1))%Math.max(list.length,1);draw();e.preventDefault()}
  else if(e.key=='Enter'){if(!sug.innerHTML)suggest();pick(list[on])}
  else if(e.key=='Escape')sug.innerHTML='';
});
sug.addEventListener('mousedown',e=>{const d=e.target.closest('[data-i]');if(d){e.preventDefault();pick(list[+d.dataset.i])}});
// raid tabs: one raid's tables at a time; a link to a boss opens its raid first
const panels=[...document.querySelectorAll('.panel')],tabs=[...document.querySelectorAll('nav.tabs a')];
function show(id,jump){
  const el=id&&document.getElementById(id),p=el&&el.closest('.panel');
  if(!p)return false;
  panels.forEach(x=>x.classList.toggle('on',x==p));tabs.forEach(a=>a.classList.toggle('on',a.dataset.tab==p.id));
  if(jump&&el!=p)el.scrollIntoView();
  return true;
}
document.body.classList.add('js');
function route(){
  const h=decodeURIComponent(location.hash.slice(1));
  if(h.startsWith('item=')){const x=D.items.find(x=>x.id==h.slice(5));if(x)pick(x)}
  if(!show(h,true)&&!document.querySelector('.panel.on')&&panels[0])show(panels[0].id);
}
addEventListener('hashchange',route);route();
"""

def bosses():
    p = os.path.join(ROOT, "guide", "bosses.json")
    return json.load(open(p)) if os.path.exists(p) else []

def wanted(all_r):
    """item id -> [(place, DPS behind the build's best, build key, slot)], best place first. From each build's
    best-in-slot set: place 1 is the item in the set, 2-4 its slot's runners-up."""
    out = {}
    for key, R in all_r.items():
        v = next((v for v in R["variants"] if v["key"] == "raid"), None)
        best = {}
        for r in v["rows"] if v else []:
            for place, i, d in [(1, r["id"], 0.0)] + [(n + 2, a["id"], a["delta"]) for n, a in enumerate(r["next"])]:
                if i not in best or place < best[i][0]:      # two ring/trinket slots: the better place counts
                    best[i] = (place, d, key, SLOT.get(r["slot"], r["slot"]))
        for i, row in best.items():
            out.setdefault(i, []).append(row)
    order = {sp["key"]: n for n, sp in enumerate(SPECS)}
    for rows in out.values():
        rows.sort(key=lambda x: (x[0], order.get(x[2], 99)))
    return out

class Items:
    """Name, quality and icon of any item id: WoWSims' newest downloaded database, else Wowhead (tier tokens and
    quest rewards aren't gear to WoWSims), cached in data/wowhead.json."""
    def __init__(self, rows=()):
        self.known = {r["id"]: (r["name"], r["q"], r["icon"]) for r in rows}
        dbs = sorted(glob.glob(os.path.join(DATA, "v*", "db.json")), key=lambda p: [int(n) for n in re.findall(r"\d+", p.split(os.sep)[-2])])
        self.db = {it["id"]: it for it in json.load(open(dbs[-1]))["items"]} if dbs else {}
        self.path = os.path.join(DATA, "wowhead.json")
        self.web = json.load(open(self.path)) if os.path.exists(self.path) else {}

    def get(self, i):
        """-> (name, quality, icon)"""
        if i in self.known:
            return self.known[i]
        it = self.db.get(i, {})
        if not (it.get("name") and it.get("icon")):
            if str(i) not in self.web:
                try:
                    self.web[str(i)] = json.loads(_get(f"https://nether.wowhead.com/forever/tooltip/item/{i}"))
                except Exception:
                    return it.get("name") or f"Item {i}", it.get("quality", 4), "inv_misc_questionmark"
                self.web[str(i)] = {k: self.web[str(i)].get(k) for k in ("name", "quality", "icon")}
                os.makedirs(DATA, exist_ok=True)
                json.dump(self.web, open(self.path, "w"))
            w = self.web[str(i)]
            return it.get("name") or w.get("name") or f"Item {i}", it.get("quality") or w.get("quality") or 4, it.get("icon") or w.get("icon") or "inv_misc_questionmark"
        return it["name"], it.get("quality", 4), it["icon"]

def rarity(odds):
    if odds is None:
        return '<span class="mute">?</span>'
    tag = '<span class="tag ultra">ultra rare</span>' if odds < ULTRA else '<span class="tag rare">rare</span>' if odds < RARE else ""
    return f"{odds:g}%{tag}"

def chips(rows, names):
    """Who wants it, a line per place: "Best in slot  [Fury Warrior] [Arms Warrior]"."""
    out = []
    for place in sorted({r[0] for r in rows}):
        cs = "".join(f'<a class="chip" style="color:{names[k][1]}" href="../{k}/" title="{esc(slot)}">{esc(names[k][0])}'
                     f'{f" <small>{d:+.1f}</small>" if place > 1 else ""}</a>' for p, d, k, slot in rows if p == place)
        out.append(f'<div><span class="rank">{PLACE.get(place, f"#{place}")}</span>{cs}</div>')
    return "".join(out)

def cell(i, I):
    name, q, icon = I.get(i)
    return (f'<span class="it"><img class="q{q}" src="{ICON.format(esc(icon))}" alt="" loading="lazy">'
            f'<a class="q{q}" href="{WH}{i}" data-wh-icon-size="small">{esc(name)}</a></span>')

def anchor(raid, boss=""):
    return re.sub(r"[^a-z0-9]+", "-", f"{raid} {boss}".lower()).strip("-")

def page(all_r, raids=None):
    raids = bosses() if raids is None else raids
    want = wanted(all_r)
    names = {sp["key"]: (sp["name"], CLASSES[sp["cls"]]["color"]) for sp in SPECS}
    I = Items([x for R in all_r.values() for v in R["variants"] for r in v["rows"] for x in [r] + r["next"]])
    raids = sorted(raids, key=lambda r: (r["raid"] != "Hyjal Summit", r["size"] or 0))      # Hyjal first, then by size
    chase, panels, found = [], [], {}       # found: item id -> (where it drops, drop odds, the boss's anchor), for the search
    for raid in raids:
        cards, over = [], []
        for num, b in enumerate(raid["bosses"], 1):
            aid = anchor(raid["raid"], b["name"])
            loot = [(i, odds, "") for i, odds in b["loot"]] + [(i, None, title) for title, ids in b.get("quest", []) for i in ids]
            # the wanted ones first: by best place, then how many builds
            loot.sort(key=lambda x: (want[x[0]][0][0], -len(want[x[0]])) if x[0] in want else (9, 0))
            rows, rest = [], []
            for i, odds, quest in loot:
                found.setdefault(i, (f'{b["name"]} ({raid["raid"]})' + (f", quest: {quest}" if quest else ""), odds, aid))
                drop = f'<span class="mute">quest: {esc(quest)}</span>' if quest else rarity(odds)
                if i not in want:
                    rest.append(f'<tr><td>{cell(i, I)}</td><td class="n">{drop}</td></tr>')
                    continue
                top = want[i][0][0] == 1
                rows.append(f'<tr{" class=bis" if top else ""}><td>{cell(i, I)}</td><td class="n">{drop}</td><td class="who">{chips(want[i], names)}</td></tr>')
                if top and odds is not None and odds < RARE:
                    chase.append((odds, f'<tr><td>{cell(i, I)}</td><td class="n">{rarity(odds)}</td><td class="src"><a href="#{aid}">{esc(b["name"])}</a>'
                                        f'<div class="mute">{esc(raid["raid"])}</div></td><td class="who">{chips([r for r in want[i] if r[0] == 1], names)}</td></tr>'))
            other = (f'<details><summary>{len(rest)} more: in no DPS build\'s top 4 for its slot (healer and tank gear, tokens, or outclassed)</summary>'
                     f'<table class="alts">{"".join(rest)}</table></details>') if rest else ""
            table = (f'<table><thead><tr><th>Drop</th><th class="n">Drop odds</th><th>Who it\'s for</th></tr></thead><tbody>{"".join(rows)}</tbody></table>'
                     if rows else '<p class="mute">Nothing here is in a DPS build\'s top 4 for its slot.</p>')
            bis = [(i, odds) for i, odds, _ in loot if i in want and want[i][0][0] == 1]
            hard = [o for _, o in bis if o is not None and o < RARE]
            ultra = sum(o < ULTRA for o in hard)
            star = max(bis, key=lambda x: sum(r[0] == 1 for r in want[x[0]]), default=None)      # the drop the most builds have in their best set
            starred = (f'{cell(star[0], I)}<span class="mute"> &nbsp;best for {sum(r[0] == 1 for r in want[star[0]])} build{"s" * (sum(r[0] == 1 for r in want[star[0]]) != 1)}</span>'
                       if star else '<span class="mute">-</span>')
            rare = (f'{len(hard)}' + (f'<span class="tag ultra">{ultra} ultra rare</span>' if ultra else "")) if hard else '<span class="mute">-</span>'
            over.append(f'<tr><td class="n mute">{num}</td><td><a href="#{aid}"><b>{esc(b["name"])}</b></a></td><td class="n">{len(b["loot"])}</td>'
                        f'<td class="n">{len(bis) or "-"}</td><td class="n hide-s">{rare}</td><td class="hide-s"><span class="star">{starred}</span></td></tr>')
            cards.append(f'<section class="card boss" id="{aid}"><h2><span class="num">{num}</span>{esc(b["name"])}<small class="mute">'
                         f'{len(bis)} best-in-slot drop{"s" * (len(bis) != 1)}{f", {len(hard)} of them rare" if hard else ""} &nbsp;<a href="#{anchor(raid["raid"])}">↑ {esc(raid["raid"])}</a></small></h2>{table}{other}</section>')
        size = f'{raid["size"]}-player raid' if raid.get("size") else "raid"
        nb = len(raid["bosses"])
        panels.append((anchor(raid["raid"]), raid["raid"], f'{raid["size"]}' if raid.get("size") else "",
                       f'<section class="card"><h2>{esc(raid["raid"])} <small class="mute">{size}, {nb} boss{"es" * (nb != 1)}</small></h2>'
                       f'<table class="over"><thead><tr><th class="n">#</th><th>Boss</th><th class="n">Drops</th><th class="n">Best in slot</th><th class="n hide-s">Rare best in slot</th>'
                       f'<th class="hide-s">Most wanted drop</th></tr></thead><tbody>{"".join(over)}</tbody></table></section>{"".join(cards)}'))
    chase.sort(key=lambda x: x[0])
    if chase:
        panels.append(("chase", "The hard ones", f"{len(chase)}",
                       f'<section class="card"><h2>The hard ones: rare drops that are best in slot</h2>'
                       f'<p class="mute">Drops under {RARE}% that some build\'s best-in-slot set uses, rarest first. The "2nd best" on each boss is what to wear until they drop.</p>'
                       f'<table><thead><tr><th>Drop</th><th class="n">Drop odds</th><th>Boss</th><th>Best in slot for</th></tr></thead><tbody>{"".join(r for _, r in chase)}</tbody></table></section>'))
    tabs = '<nav class="tabs">' + "".join(f'<a href="#{a}" data-tab="{a}">{esc(label)}{f" <small>{n}</small>" if n else ""}</a>' for a, label, n, _ in panels) + "</nav>"
    body = "".join(f'<div class="panel" id="{a}">{h}</div>' for a, _, _, h in panels)
    src = {x["id"]: x["src"] for R in all_r.values() for v in R["variants"] if v["key"] == "raid" for r in v["rows"] for x in [r] + r["next"]}
    data = {"builds": names, "ultra": ULTRA, "rare": RARE, "items": []}
    for i in sorted(set(want) | set(found), key=lambda i: I.get(i)[0]):
        name, q, icon = I.get(i)
        where, odds, a = found.get(i, (src.get(i, ""), None, ""))
        data["items"].append({"id": i, "n": name, "l": name.lower(), "q": q, "icon": icon, "s": where, "o": odds, "a": a, "w": want.get(i, [])})
    find = (f'<section class="card" id="find"><h2>Find an item</h2><input id="q" type="search" autocomplete="off" spellcheck="false" '
            f'placeholder="Type an item: crown of the wild king, thundercrest..."><div id="sug"></div><div id="hit"></div>'
            f'<p class="mute" style="margin:8px 0 0">Shows every build that wants it, closest to its best set first. {len(data["items"]):,} items: every raid drop, and everything in a build\'s top 4 for a slot.</p></section>')
    script = "<script>" + JS.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("</", "<\\/")) + "</script>"
    head = HEAD.format(title="Loot by boss · WoW Forever", css=CSS + EXTRA, color="#b48cf0",
                       desc="Every raid boss's drops in World of Warcraft: Forever: drop odds, and which DPS builds each one is best in slot or next best for.")
    return f"""{head}
<p><a href="../">← every spec</a></p>
<h1>Loot by boss · WoW Forever</h1>
<p class="mute">What each raid boss drops, how often, and which DPS builds want it. "Best in slot" means the item is in that build's
simmed best-in-slot set; "2nd best" (and 3rd, 4th) that it is the runner-up for its slot, with the DPS it loses against the best
(simmed in the finished set). Click a build for its whole set.</p>
{find}
{tabs}
{body}
<section class="card" id="method"><h2>How to read it</h2><ul>
<li><b>Drop odds</b> are the observed drop percentages from the FojjiCore dungeon journal; "?" where it has none yet.
<span class="tag ultra">ultra rare</span> is under {ULTRA}%, <span class="tag rare">rare</span> under {RARE}%; most drops are 10-15%.</li>
<li>Only DPS builds are simmed, so healer and tank drops show under "more". A build's page keeps each slot's best item and three runners-up:
an item that is 5th or lower for everyone also lands there.</li>
<li>The ranking is each build's best-in-slot set in Hyjal Summit (area bonuses on). Outside Hyjal, and for other races, see the build's page.</li>
<li>Tier tokens show as the token: the tier pieces themselves are on each build's page.</li>
</ul></section>
{FOOT.replace("</main>", script + "</main>")}"""

def write(all_r):
    os.makedirs(os.path.join(SITE, "loot"), exist_ok=True)
    open(os.path.join(SITE, "loot", "index.html"), "w").write(page(all_r))
