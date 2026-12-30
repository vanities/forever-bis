# DPS BiS guides · WoW Forever

Simmed best-in-slot gear for every DPS build in World of Warcraft: Forever, published to a private, password-protected site.

Every set on a build's page is a full gear search with [WoWSims Forever](https://github.com/wowsims/forever):

| Set | What it is |
|---|---|
| Best in slot | the highest-simming set of everything in the game now, Hyjal Summit fight; searched from the best of the three sets below, so it never sims lower than them |
| No raid tier | the same without raid tier tokens (the crafted pieces of the set are allowed) |
| 2pc / 4pc raid tier | exactly that many raid pieces of the build's Tier 1 set, other slots re-searched around them |
| No area bonus | for fights outside Hyjal Summit (Forever items' forest/mountain bonuses off) |
| Pre-raid BiS | no raid drops: dungeons, crafted, reputation, quests |
| Per race | every other race the class can be |

**Loot by boss** (`/loot/`, [`guide/loot.py`](guide/loot.py)): every raid boss's drops with their drop odds (rare and ultra
rare ones marked), and for each drop the builds it is best in slot for, or 2nd to 4th best with the DPS lost. A search box
finds any item and lists who wants it, closest to their best set first. Nothing extra is simmed: it reads the builds' pages
and [`guide/bosses.json`](guide/bosses.json) (the journal's bosses, loot and odds, written by `tools/journal.py`).

## The builds

| Class | Build | Key |
|---|---|---|
| Priest | Shadow Priest | `shadow-priest` |
| Druid | Balance Druid | `balance-druid` |
| Druid | Feral Cat Druid | `feral-cat` |
| Hunter | Marksmanship Hunter | `hunter-marksmanship` |
| Hunter | Beast Mastery Hunter | `hunter-beast-mastery` |
| Hunter | Survival Hunter | `hunter-survival` |
| Hunter | Survival Hunter (melee weave) | `hunter-survival-weave` |
| Hunter | Survival Hunter (melee) | `hunter-survival-melee` |
| Mage | Fire Mage | `mage-fire` |
| Mage | Frostfire Mage | `mage-frostfire` |
| Mage | Arcane Mage | `mage-arcane` |
| Mage | Arcane Fire Mage | `mage-arcane-fire` |
| Mage | Frost Mage (Incineration) | `mage-frost` |
| Mage | Frost Mage (Meditation) | `mage-frost-meditation` |
| Paladin | Retribution Paladin (Unsealed Wrath) | `ret-paladin` |
| Paladin | Retribution Paladin (Holy Shock) | `ret-paladin-holy-shock` |
| Rogue | Combat Rogue (Sinister Strike) | `rogue-combat-swords` |
| Rogue | Combat Rogue (Backstab) | `rogue-combat-daggers` |
| Rogue | Combat Rogue (Venom) | `rogue-combat-venom` |
| Rogue | Assassination Rogue (Mutilate) | `rogue-mutilate` |
| Rogue | Subtlety Rogue (Death Mark) | `rogue-death-mark` |
| Rogue | Subtlety Rogue (Hemorrhage, Seal Fate) | `rogue-hemo` |
| Shaman | Elemental Shaman | `elemental-shaman` |
| Shaman | Enhancement Shaman | `enhancement-shaman` |
| Warlock | Destruction Warlock | `warlock-destruction` |
| Warlock | Affliction Warlock (Wrack) | `warlock-affliction` |
| Warlock | Demonology Warlock (Fire Brand) | `warlock-demonology-fire` |
| Warlock | Demonology Warlock (Shadow Brand) | `warlock-demonology-shadow` |
| Warrior | Fury Warrior | `warrior-fury` |
| Warrior | Fury Warrior (two-hander) | `warrior-fury-2h` |
| Warrior | Arms Warrior | `warrior-arms` |

A build is a line in [`guide/specs.py`](guide/specs.py) plus its sim setup, [`guide/specs/<key>.siml`](guide/specs):
talents, rotation, raid buffs, consumables and a starting gear set, taken from WoWSims' own preset for that build by
[`tools/presets.py`](tools/presets.py). Run that again (`python3 tools/presets.py <version> [key ...]`) when WoWSims
changes a preset enough that the checked-in file stops simming.

## How it updates

**The automatic runs are paused** while the guide is being tested. For now builds are simmed on a PC and published with
[`tools/sim-local.sh`](tools/sim-local.sh): `tools/sim-local.sh` for every build that needs it, `tools/sim-local.sh shadow-priest`
for one, `QUICK=1` for a rough fast pass, `CORES=8-15` to keep it off the cores a game is using. A systemd user timer runs it every night at 02:00 (and again at 05:00, which does nothing if the first is still going or finished the job):
`systemctl --user link $PWD/systemd/forever-bis-sim.{service,timer} && systemctl --user enable --now forever-bis-sim.timer`;
`journalctl --user -u forever-bis-sim` shows what it did.

WoWSims tags a release every couple of hours, and most change nothing a build's gear depends on. So the nightly run
first asks whether the new version is worth a re-sim ([`guide/changes.py`](guide/changes.py)): it reads what changed
since each build was last simmed (commits, the sim's code diffs, and which items changed and which builds can wear
them) and has Claude (`claude -p`) pick the builds whose numbers could move. Only those are re-simmed; the others
are marked as checked against that version, and their pages say so. Without `claude` the changed paths decide
(a class's own code: that class; shared sim code or the item database: everyone). What follows is the
GitHub job, which still runs by hand from the Actions tab.

A GitHub Actions workflow ([`sim.yml`](.github/workflows/sim.yml)) runs daily. When WoWSims Forever has a new release
(new items, hotfixes), each build gets its own job: it downloads that version's item database and `wowsimcli`
(checksum-verified), re-runs every search, renders its page and commits it to the site's own private repo (`vanities/forever-bis-site`,
served by Vercel behind a password) as soon as it finishes; the `SITE_DEPLOY_KEY` secret is that repo's deploy key. Run it by hand from the Actions tab, with **force** and/or a list of build keys.

**Items that aren't in the game.** WoWSims lists gear Forever doesn't have yet. Put the item's exact name on a line of
[`guide/exclude.txt`](guide/exclude.txt) and push: the builds whose pages show it are re-simmed without it. `Name | build-key` leaves it out for that build only.

Only the top-DPS build of each spec, and any build close to it, is re-simmed. The others (`UNUSED` in [`guide/specs.py`](guide/specs.py)) keep their
last page, listed at the bottom of the front page, and are simmed only when named in a manual run.

A slow sim gets fewer iterations so a build fits one job (a warlock sim costs about 25 times a priest's): the page
says how many it used, and the search's noise threshold follows the sim's own error.

## Run it yourself

```sh
python3 -m guide.run --version v1.0.128 --spec mage-fire --force     # one build, every set
python3 -m guide.run --spec warrior-fury --only raid,preraid         # just some sets
python3 -m guide.render                                              # the pages again, from site/public/*/results.json (a checkout of the site repo as site/)
python3 -m unittest tests/test_guide.py
```

Python 3.10+, no packages. `SIM_WORKERS` sims at once (default 2); `SIM_CPUS=8-15` pins sims to those cores at low
priority; `SIM_FULL=2000` sets the iterations per sim (for a quick look); `--prune` deletes other versions' downloads.

## Data

- **Items, enchants, the simulator, each build's setup:** WoWSims Forever's release for that version.
- **Which raids are out, and where Forever's new loot drops:** [`guide/sources.json`](guide/sources.json), read from the
  FojjiCore dungeon journal addon with `tools/journal.py` (WoWSims' database leaves those sources empty): boss loot,
  raid trash, raid quest rewards, and FojjiCore_BiS's world drops. **Re-run it when the addon updates** and bump `REV`
  in `guide/run.py`, or new loot never gets searched.
- **Quests that aren't released:** [`guide/quests_later.json`](guide/quests_later.json), from Questie's Forever
  content phases (same tool). An item whose only sources are those quests is left out.
- **Left out by rule:** PvP rank gear above rank 10, and everything in [`guide/exclude.txt`](guide/exclude.txt).
- **Raids not out yet** (Molten Core, BWL, ZG, AQ, Naxx) are recognized from WoWSims v1.0.39's database, the last with their sources.
- **What a class can wear, and which races it can be:** WoWSims' class tables, copied into `guide/specs.py`.

Not affiliated with Blizzard Entertainment.
