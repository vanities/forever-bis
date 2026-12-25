"""Is a new WoWSims release worth a re-sim? WoWSims tags a release every couple of hours and most touch only its
web UI, its tests, or one class. For the builds whose only reason to re-sim is a newer version, this reads what
changed between the version each was simmed on and the latest (commit subjects and changed files, from GitHub) and
asks Claude (the `claude` command, headless) which builds' numbers could move. The rest are marked as checked up to
that version (results.json "checked") and left alone.

Without `claude`, or when its answer can't be read, the paths decide: sim/<class>/ means that class, the shared
sim code and the item database mean everyone, anything else means nobody.
"""
import json, os, re, shutil, subprocess
from .data import Data, _get, _file, REPO
from .specs import SPECS, BY_KEY, CLASSES

SHARED = ("sim/core/", "sim/common/", "assets/database/", "sim/encounters/", "sim/siml/")    # every build's sim runs through these
NOISE = re.compile(r"(_test\.go|\.results|/testdata/|\.test\.tsx?|\.stories\.tsx?)$|^(ui|docs|\.github|schemas|assets/locales)/|\.md$")

def tags_between(was, ver):
    """The releases after `was` up to `ver`, oldest first (so each step's file list stays under GitHub's 300 cap)."""
    num = lambda t: tuple(int(x) for x in re.findall(r"\d+", t))      # noqa: E731
    rel = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases?per_page=100"))
    return sorted({r["tag_name"] for r in rel if num(was) < num(r["tag_name"]) <= num(ver)} | {ver}, key=num)

def db_diff(was, ver, keys):
    """What changed in the item database, in words, and for whom: per item, the builds that can wear it and that it
    is in the game for (the search's own rules), and the builds whose page shows it now."""
    def load(v):
        d = json.load(open(_file(v, "assets/database/db.json", "db.json")))
        return {k: {x.get("id", x.get("effectId")): x for x in d.get(k, [])} for k in ("items", "enchants")}
    from .run import out_path
    A, B, out = load(was), load(ver), []
    Ds = {k: Data(ver, BY_KEY[k]) for k in keys}
    pages = {k: open(out_path(k)).read() if os.path.exists(out_path(k)) else "" for k in keys}
    def who(i, name):
        can = [k for k, D in Ds.items() if i in D.item and 2 <= D.item[i].get("quality", 1) <= 4 and D.available(i) and D.fits(D.item[i])]
        on = [k for k in keys if json.dumps(name) in pages[k]]
        return ("searchable for " + ", ".join(can) if can else "not usable by, or not in the game for, any build") + \
               ("; shown on the page of " + ", ".join(on) if on else "")
    rows = [("added", B["items"][i]) for i in B["items"] if i not in A["items"]] + \
           [("removed", A["items"][i]) for i in A["items"] if i not in B["items"]] + \
           [("changed", B["items"][i]) for i in B["items"] if i in A["items"] and A["items"][i] != B["items"][i]]
    for word, it in rows[:80]:
        fields = "" if word != "changed" else " (" + ", ".join(sorted(f for f in set(it) | set(A["items"][it["id"]]) if it.get(f) != A["items"][it["id"]].get(f))) + ")"
        out.append(f"item {word}: {it['name']}{fields}: {who(it['id'], it['name'])}")
    if len(rows) > 80:
        out.append(f"... and {len(rows) - 80} more items")
    for word, es in (("added", [B["enchants"][i] for i in B["enchants"] if i not in A["enchants"]]),
                     ("removed", [A["enchants"][i] for i in A["enchants"] if i not in B["enchants"]]),
                     ("changed", [B["enchants"][i] for i in B["enchants"] if i in A["enchants"] and A["enchants"][i] != B["enchants"][i]])):
        if es:
            out.append(f"{len(es)} enchants {word}: " + ", ".join(sorted({e['name'] for e in es})[:40]))
    return out or ["no item or enchant changed"]

SKIP_PATCH = re.compile(r"_auto_gen\.go$|^assets/|\.json$|\.bin$|^proto/.*\.pb\.")
def compare(was, ver, keys=()):
    """What changed upstream between two versions: commit subjects, (status, lines changed, path) per file, the item
    database's own changes, and the diffs of the sim's hand-written code (up to a size)."""
    subjects, files, patches, cut, prev = [], {}, [], False, was
    for tag in tags_between(was, ver):
        d = json.loads(_get(f"https://api.github.com/repos/{REPO}/compare/{prev}...{tag}"))
        subjects += [c["commit"]["message"].split("\n")[0] for c in d.get("commits", [])]
        for f in d.get("files", []):
            st, n = files.get(f["filename"], (f["status"], 0))
            files[f["filename"]] = (st, n + f.get("changes", 0))
            if f.get("patch") and f["filename"].startswith(("sim/", "proto/")) and not NOISE.search(f["filename"]) and not SKIP_PATCH.search(f["filename"]):
                patches.append(f"--- {f['filename']} ({tag})\n{f['patch'][:6000]}")
        cut, prev = cut or len(d.get("files", [])) >= 300, tag
    db = db_diff(was, ver, keys) if any(f.startswith("assets/database/") for f in files) or cut else ["not touched"]
    text, n = [], 0
    for p in patches:                       # as many whole diffs as fit
        if n + len(p) > 60000:
            text.append(f"({len(patches) - len(text)} more diffs left out for length)"); break
        text.append(p); n += len(p)
    return {"commits": [s for s in subjects if not s.startswith("Merge ")], "cut": cut, "db": db, "patches": text,
            "files": [(st, n, f) for f, (st, n) in sorted(files.items())]}

def by_path(diff, keys):
    """The fallback: which of these builds do the changed paths touch."""
    if diff["cut"]:
        return set(keys), "too many files changed to tell"
    hit = set()
    for _, _, f in diff["files"]:
        if NOISE.search(f):
            continue
        if f.startswith(SHARED) or f.startswith("proto/"):
            return set(keys), f"shared sim code changed ({f})"
        m = re.match(r"sim/([a-z_]+)/", f)
        if m:
            hit |= {k for k in keys if BY_KEY[k]["cls"].replace("-", "_") == m.group(1) or CLASSES[BY_KEY[k]["cls"]]["name"].lower() == m.group(1)}
    return hit, "by changed paths"

PROMPT = """You decide whether gear-sim results need re-running after an update to WoWSims Forever (a WoW sim, Go code in sim/, web UI in ui/).

A build's results are a search for its best-in-slot gear: thousands of DPS sims of the build's spec, with talents, rotation and buffs from a file we keep ourselves. They can only change when the simulation itself changes for that build:
- its class or spec code (sim/<class>/..., including spells, talents, auras, pets);
- shared sim code that changes outcomes (sim/core, sim/common: combat rules, stats, item effects, set bonuses, enchants, consumables, procs, the encounter/target);
- the item database (assets/database): items, enchants or their stats that the class can use.
They do NOT change for: the web UI (ui/, including ui/specs presets, gear sets, EP weights and default rotations, since we keep our own copies), translations, tests and test result files (*.results, *_test.go, testdata), docs, CI, tooling, refactors with no behaviour change, crash fixes for setups we don't use, or another class's code.

A 2 DPS change on one spell matters; a tooltip does not.

The builds (key: class, spec):
{builds}

Changes from {was} to {ver}{cut}:

Commits:
{commits}

What changed in the item database (assets/database). Each line was worked out with the gear search's own rules, so trust it: an item matters only to the builds it is searchable for or shown on the page of, and an item that is "not usable by, or not in the game for, any build" matters to nobody:
{db}

Files other than the web UI, tests and docs (status, lines changed, path):
{files}

Diffs of the sim's hand-written code (generated files, tests and data left out). Read them: decide from what the code does, not from the file's name.
{patches}

Pick builds one by one. "I can't rule it out" is not a reason on its own: say what in the diff would change that build's damage or its choice of gear. If a change only affects a case our sims never hit (a crash fix, another class's items, a display value, a tool), leave the build out.

Answer with one JSON object and nothing else:
{{"resim": ["<build key>", ...], "why": "<one or two plain sentences: what changed that matters, or that nothing does>"}}"""

def ask_claude(diff, keys, was, ver):
    """-> (set of builds, why), or None when Claude can't be asked or its answer can't be read."""
    exe = shutil.which("claude") or os.path.expanduser("~/.local/state/omarchy/agent-accounts/bin/claude")
    if not os.path.exists(exe) or os.environ.get("NO_CLAUDE"):
        return None
    text = PROMPT.format(builds="\n".join(f"- {k}: {CLASSES[BY_KEY[k]['cls']]['name']}, {BY_KEY[k]['name']}" for k in keys), was=was, ver=ver,
                         cut=" (one release's file list was cut off at 300: assume more changed)" if diff["cut"] else "",
                         commits="\n".join("- " + c for c in diff["commits"]) or "(none)",
                         db="\n".join("- " + x for x in diff["db"]), patches="\n\n".join(diff["patches"]) or "(none)",
                         files="\n".join(f"{s} {n} {f}" for s, n, f in diff["files"] if not NOISE.search(f)) or "(none)")
    try:
        out = subprocess.run([exe, "-p", "--tools", "", "--no-session-persistence"], input=text, capture_output=True, text=True,
                             timeout=600, cwd=os.path.expanduser("~")).stdout
        m = re.search(r"\{.*\}", out, re.S)
        ans = json.loads(m.group(0))
        picked = set(ans["resim"])
    except Exception:
        return None
    if not picked <= set(keys):
        return None
    return picked, str(ans.get("why", "")).strip()

def worth(by_version, ver, log=print):
    """by_version: {version simmed (or last checked) on: [build keys]}. -> {build: (re-sim?, why)}"""
    out = {}
    for was, keys in sorted(by_version.items()):
        try:
            diff = compare(was, ver, keys)
        except Exception as e:
            log(f"{was} -> {ver}: couldn't read what changed ({e}): re-simming {', '.join(keys)}")
            out.update({k: (True, "couldn't read what changed") for k in keys}); continue
        real = [f for _, _, f in diff["files"] if not NOISE.search(f) and not (f.startswith("assets/database/") and diff["db"] == ["no item or enchant changed"])]
        if not real and not diff["cut"]:
            picked, why, who = set(), "only the web UI, tests or docs changed", "paths"
        else:
            ans = ask_claude(diff, keys, was, ver)
            (picked, why), who = (ans, "Claude") if ans else (by_path(diff, keys), "paths")
        log(f"{was} -> {ver} ({len(diff['commits'])} commits, {len(diff['files'])} files; {who}): "
            f"{'re-sim ' + ', '.join(sorted(picked)) if picked else 'nothing to re-sim'}. {why}")
        out.update({k: (k in picked, why) for k in keys})
    return out
