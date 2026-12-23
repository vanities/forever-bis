# DPS BiS guides · WoW Forever

Simmed best-in-slot gear for every DPS build in World of Warcraft: Forever, published at
**https://vanities.github.io/forever-bis/**.

Every set on a build's page is a full gear search with [WoWSims Forever](https://github.com/wowsims/forever):

| Set | What it is |
|---|---|
| Raid BiS | everything in the game now, Hyjal Summit fight, no tier pieces |
| 2pc / 4pc tier | the best pieces of the build's Tier 1 set, other slots re-searched around them |
| No area bonus | for fights outside Hyjal Summit (Forever items' forest/mountain bonuses off) |
| Pre-raid BiS | no raid drops: dungeons, crafted, reputation, quests |
| Per race | every other race the class can be |

## The builds

| Class | Build | Key |
|---|---|---|
| Priest | [Shadow Priest](https://vanities.github.io/forever-bis/shadow-priest/) | `shadow-priest` |
| Druid | [Balance Druid](https://vanities.github.io/forever-bis/balance-druid/) | `balance-druid` |
| Druid | [Feral Cat Druid](https://vanities.github.io/forever-bis/feral-cat/) | `feral-cat` |
| Hunter | [Marksmanship Hunter](https://vanities.github.io/forever-bis/hunter-marksmanship/) | `hunter-marksmanship` |
| Hunter | [Beast Mastery Hunter](https://vanities.github.io/forever-bis/hunter-beast-mastery/) | `hunter-beast-mastery` |
| Hunter | [Survival Hunter](https://vanities.github.io/forever-bis/hunter-survival/) | `hunter-survival` |
| Hunter | [Survival Hunter (melee weave)](https://vanities.github.io/forever-bis/hunter-survival-weave/) | `hunter-survival-weave` |
| Hunter | [Survival Hunter (melee)](https://vanities.github.io/forever-bis/hunter-survival-melee/) | `hunter-survival-melee` |
| Mage | [Fire Mage](https://vanities.github.io/forever-bis/mage-fire/) | `mage-fire` |
| Mage | [Frostfire Mage](https://vanities.github.io/forever-bis/mage-frostfire/) | `mage-frostfire` |
| Mage | [Arcane Mage](https://vanities.github.io/forever-bis/mage-arcane/) | `mage-arcane` |
| Mage | [Arcane Fire Mage](https://vanities.github.io/forever-bis/mage-arcane-fire/) | `mage-arcane-fire` |
| Mage | [Frost Mage (Incineration)](https://vanities.github.io/forever-bis/mage-frost/) | `mage-frost` |
| Mage | [Frost Mage (Meditation)](https://vanities.github.io/forever-bis/mage-frost-meditation/) | `mage-frost-meditation` |
| Paladin | [Retribution Paladin (Unsealed Wrath)](https://vanities.github.io/forever-bis/ret-paladin/) | `ret-paladin` |
| Paladin | [Retribution Paladin (Holy Shock)](https://vanities.github.io/forever-bis/ret-paladin-holy-shock/) | `ret-paladin-holy-shock` |
| Rogue | [Combat Rogue (Sinister Strike)](https://vanities.github.io/forever-bis/rogue-combat-swords/) | `rogue-combat-swords` |
| Rogue | [Combat Rogue (Backstab)](https://vanities.github.io/forever-bis/rogue-combat-daggers/) | `rogue-combat-daggers` |
| Rogue | [Combat Rogue (Venom)](https://vanities.github.io/forever-bis/rogue-combat-venom/) | `rogue-combat-venom` |
| Rogue | [Assassination Rogue (Mutilate)](https://vanities.github.io/forever-bis/rogue-mutilate/) | `rogue-mutilate` |
| Rogue | [Subtlety Rogue (Death Mark)](https://vanities.github.io/forever-bis/rogue-death-mark/) | `rogue-death-mark` |
| Rogue | [Subtlety Rogue (Hemorrhage, Seal Fate)](https://vanities.github.io/forever-bis/rogue-hemo/) | `rogue-hemo` |
| Shaman | [Elemental Shaman](https://vanities.github.io/forever-bis/elemental-shaman/) | `elemental-shaman` |
| Shaman | [Enhancement Shaman](https://vanities.github.io/forever-bis/enhancement-shaman/) | `enhancement-shaman` |
| Warlock | [Destruction Warlock](https://vanities.github.io/forever-bis/warlock-destruction/) | `warlock-destruction` |
| Warlock | [Affliction Warlock (Wrack)](https://vanities.github.io/forever-bis/warlock-affliction/) | `warlock-affliction` |
| Warlock | [Demonology Warlock (Fire Brand)](https://vanities.github.io/forever-bis/warlock-demonology-fire/) | `warlock-demonology-fire` |
| Warlock | [Demonology Warlock (Shadow Brand)](https://vanities.github.io/forever-bis/warlock-demonology-shadow/) | `warlock-demonology-shadow` |
| Warrior | [Fury Warrior](https://vanities.github.io/forever-bis/warrior-fury/) | `warrior-fury` |
| Warrior | [Fury Warrior (two-hander)](https://vanities.github.io/forever-bis/warrior-fury-2h/) | `warrior-fury-2h` |
| Warrior | [Arms Warrior](https://vanities.github.io/forever-bis/warrior-arms/) | `warrior-arms` |

A build is a line in [`guide/specs.py`](guide/specs.py) plus its sim setup, [`guide/specs/<key>.siml`](guide/specs):
talents, rotation, raid buffs, consumables and a starting gear set, taken from WoWSims' own preset for that build by
[`tools/presets.py`](tools/presets.py). Run that again (`python3 tools/presets.py <version> [key ...]`) when WoWSims
changes a preset enough that the checked-in file stops simming.

## How it updates

A GitHub Actions workflow ([`sim.yml`](.github/workflows/sim.yml)) runs daily. When WoWSims Forever has a new release
(new items, hotfixes), each build gets its own job: it downloads that version's item database and `wowsimcli`
(checksum-verified), re-runs every search, renders the pages and commits `docs/` (served by GitHub Pages) as soon as it finishes. Run it by hand from the Actions tab, with **force** and/or a list of build keys.

Only the top-DPS build of each spec, and any build close to it, is re-simmed. The others (`UNUSED` in [`guide/specs.py`](guide/specs.py)) keep their
last page, listed at the bottom of the front page, and are simmed only when named in a manual run.

A slow sim gets fewer iterations so a build fits one job (a warlock sim costs about 25 times a priest's): the page
says how many it used, and the search's noise threshold follows the sim's own error.

## Run it yourself

```sh
python3 -m guide.run --version v1.0.128 --spec mage-fire --force     # one build, every set
python3 -m guide.run --spec warrior-fury --only raid,preraid         # just some sets
python3 -m guide.render                                              # the pages again, from docs/*/results.json
python3 -m unittest tests/test_guide.py
```

Python 3.10+, no packages. `SIM_WORKERS` sims at once (default 2); `SIM_CPUS=8-15` pins sims to those cores at low
priority; `SIM_FULL=2000` sets the iterations per sim (for a quick look); `--prune` deletes other versions' downloads.

## Data

- **Items, enchants, the simulator, each build's setup:** WoWSims Forever's release for that version.
- **Which raids are out, and where Forever's new loot drops:** [`guide/sources.json`](guide/sources.json), read from the
  FojjiCore dungeon journal addon with `tools/journal.py` (WoWSims' database leaves those sources empty).
- **Raids not out yet** (Molten Core, BWL, ZG, AQ, Naxx) are recognized from WoWSims v1.0.39's database, the last with their sources.
- **What a class can wear, and which races it can be:** WoWSims' class tables, copied into `guide/specs.py`.

Not affiliated with Blizzard Entertainment.
