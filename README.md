# Shadow Priest BiS · WoW Forever

Simmed best-in-slot gear for Shadow Priests in World of Warcraft: Forever, published at
**https://vanities.github.io/shadow-guide/**.

Every set on the page is a full gear search with [WoWSims Forever](https://github.com/wowsims/forever):

| Set | What it is |
|---|---|
| Raid BiS | everything in the game now, Hyjal Summit fight, Undead |
| 2pc / 4pc tier | the best Raiments of Conviction pieces, other slots re-searched around them |
| No area bonus | for fights outside Hyjal Summit (Forever items' forest/mountain bonuses off) |
| Pre-raid BiS | no raid drops: dungeons, crafted, reputation, quests |
| Per race | Troll, Human, Dwarf, Night Elf, Gnome |

## How it updates

A GitHub Actions job ([`sim.yml`](.github/workflows/sim.yml)) runs daily. When WoWSims Forever has a new release
(new items, hotfixes), it downloads that version's item database and `wowsimcli` (checksum-verified), re-runs every
search, and commits the new `docs/` (served by GitHub Pages). Run it by hand from the Actions tab with **force**.

## Run it yourself

```sh
python3 -m guide.run --version v1.0.95 --force              # every set (about an hour on 4 cores)
python3 -m guide.run --version v1.0.95 --only raid,preraid  # just some
python3 -m unittest tests/test_guide.py
```

Python 3.10+, no packages. `SIM_WORKERS` sims at once (default 2); `SIM_CPUS=8-15` pins sims to those cores at low priority.

## Data

- **Items, enchants, the simulator:** WoWSims Forever's release for that version.
- **Which raids are out, and where Forever's new loot drops:** [`guide/sources.json`](guide/sources.json), read from the
  FojjiCore dungeon journal addon with `tools/journal.py` (WoWSims' database leaves those sources empty).
- **Raids not out yet** (Molten Core, BWL, ZG, AQ, Naxx) are recognized from WoWSims v1.0.39's database, the last with their sources.
- The base character, consumables and rotation: [`guide/priest.siml`](guide/priest.siml), from WoWSims' priest defaults.

Not affiliated with Blizzard Entertainment.
