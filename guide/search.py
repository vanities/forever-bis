"""BiS search for one variant of one build: weigh each stat with the sim, screen every usable item per slot (short
sims), then coordinate descent (full sims): swap in each slot's best candidates until nothing beats the set by more
than the noise. Then pick enchants the same way, and sim each slot's runners-up in the finished set ("next best")."""
import itertools, os
from .data import ORDER, HELD, SHIELD, TWO
from .sim import WORKERS  # noqa: F401  (re-exported for callers that size their logs)

KIND = {"finger1": "finger", "finger2": "finger", "trinket1": "trinket", "trinket2": "trinket"}
PAIR = {"finger1": "finger2", "finger2": "finger1", "trinket1": "trinket2", "trinket2": "trinket1"}
FULL = int(os.environ.get("SIM_FULL", 20000))        # iterations of a sim that decides something
SCREEN = int(os.environ.get("SIM_SCREEN", FULL // 5))  # ...and of one that only ranks candidates
TOP_EP, KEEP, NOISE = 14, 4, 0.3

def set_iters(full):
    """A slow spec gets fewer iterations (guide.run calibrates); the noise threshold follows the sim's own error."""
    global FULL, SCREEN
    FULL, SCREEN = full, max(500, full // 5)
# stats worth weighing (WoWSims stat index -> its SIML name, how much to add when measuring it)
STATS = {0: ("strength", 40), 1: ("agility", 40), 3: ("intellect", 40), 5: ("spell_damage", 60), 6: ("arcane_damage", 60),
         7: ("fire_damage", 60), 8: ("frost_damage", 60), 9: ("holy_damage", 60), 10: ("nature_damage", 60),
         11: ("shadow_damage", 60), 12: ("spell_piercing", 20), 13: ("spirit", 40), 14: ("attack_power", 80),
         15: ("ranged_attack_power", 80), 16: ("feral_attack_power", 80), 17: ("hit_rating", 20), 18: ("crit_rating", 28),
         19: ("haste_rating", 28), 20: ("armor_penetration", 100), 21: ("expertise_rating", 20), 31: ("mp5", 20)}
WEAK = ("_lesser_", "_minor_", "fishing", "beastslayer", "elemental_slayer", "demonslaying")     # enchants not worth a sim

def ep_stats(st, areas, w):
    st = dict(st)
    for a in areas:
        extra = a.get("stats") or {str(n): v for n, v in enumerate(a.get("unitStats", {}).get("stats", [])) if v}
        for k, v in extra.items():
            st[k] = st.get(k, 0) + v
    return sum(w.get(k, 0) * v for k, v in st.items())

def ench_stats(e):
    return {str(n): x for n, x in enumerate(e.get("unitStats", {}).get("stats", [])) if x}

def ench_other(e):
    """Does it do something a stat weight can't value: attack speed, weapon damage, a proc."""
    return any(e.get("unitStats", {}).get("pseudoStats", [])) or not ench_stats(e)


class Search:
    def __init__(self, D, S, race, hyjal=True, preraid=False, tier=0, tokens=True, log=print):
        self.D, self.S, self.race, self.hyjal, self.preraid, self.tier, self.log = D, S, race, hyjal, preraid, tier, log
        self.tokens = tokens                # may the search pick this build's raid tier pieces as ordinary items
        self.kw = dict(race=race, hyjal=hyjal)
        self.by_eff = {e["effectId"]: e for e in D.db["enchants"]}
        self.w, self.pool, self.noise, self.fallback = {}, {}, NOISE, {}

    # ---- what a stat is worth, measured on the start set
    def weights(self, g):
        base, se = self.S.run(g, iters=FULL, **self.kw)
        self.noise = max(NOISE, se)
        ds = self._many_bonus(g, [{name: n} for name, n in STATS.values()])
        w = {}
        for (idx, (name, n)), d in zip(STATS.items(), ds):
            if d is not None and d - base > 3 * se:
                w[str(idx)] = (d - base) / n
        self.log("  weights " + ", ".join(f"{STATS[int(k)][0]} {v:.2f}" for k, v in sorted(w.items(), key=lambda x: -x[1])))
        return w

    def _many_bonus(self, g, bonuses):
        import concurrent.futures as cf
        def one(b):
            try:
                return self.S.run(g, iters=FULL, bonus=b, **self.kw)[0]
            except RuntimeError:
                return None
        with cf.ThreadPoolExecutor(WORKERS) as ex:
            return list(ex.map(one, bonuses))

    def ep(self, it):
        so = it.get("scalingOptions", {}).get("0", {})
        return ep_stats(so.get("stats", {}), so.get("areaStats", []) if self.hyjal else [], self.w)

    # ---- candidates
    def allowed(self, i):
        """The pools item i may go in for this variant ((): not at all)."""
        D, it = self.D, self.D.item.get(i)
        if (not it or not 2 <= it.get("quality", 1) <= 4 or not D.available(i) or not D.faction_ok(i, self.race)
                or (self.preraid and D.is_raid(i))):
            return ()
        # the raid token pieces of this build's set are ordinary items in a plain raid search (they beat the crafted
        # pieces of the same set); a forced 2pc/4pc search holds exactly its locked pieces, and other roles' sets stay out
        if i in D.tier_all and (self.tier or self.preraid or not self.tokens or i not in D.tier_ids):
            return ()
        return D.fits(it)

    def _pool(self, start=()):
        """Per pool, the items worth a sim: the best by stat value, those with an effect, raid drops, the hardest-hitting
        weapons for a physical build, and whatever the start set wears."""
        D, pool = self.D, {}
        for i in D.item:
            for k in self.allowed(i):
                pool.setdefault(k, []).append(i)
        ilvl = lambda i: D.item[i].get("scalingOptions", {}).get("0", {}).get("ilvl", 0)    # noqa: E731
        for k in pool:
            by = sorted(pool[k], key=lambda i: self.ep(D.item[i]), reverse=True)
            eff = [i for i in by if D.item[i].get("itemEffects") and (self.ep(D.item[i]) > 0 or (k == "trinket" and ilvl(i) >= 50))]
            raid = [i for i in by if D.is_raid(i) and (self.ep(D.item[i]) > 0 or D.item[i].get("itemEffects"))]
            hard = sorted(pool[k], key=D.weapon_dps, reverse=True)[:12] if D.spec["phys"] and k in ("two_hand", "one_hand", "off_hand", "ranged") else []
            worn = [i for i in start if i in pool[k]]
            pool[k] = list(dict.fromkeys(by[:TOP_EP] + eff[:70 if k == "trinket" else 10] + raid[:24] + hard + worn))
        return pool

    def ids(self, g):
        return {sl: self.D.names["items"].get(v.split(" + ")[0].split(" ")[0]) for sl, v in g.items()}

    def valid(self, g):
        """No item twice where it can't be, nothing in the off hand under a two-hander, equip limits kept."""
        D, ids = self.D, {sl: i for sl, i in self.ids(g).items() if i in self.D.item}
        for a, b in (("finger1", "finger2"), ("trinket1", "trinket2")):
            if a in ids and ids[a] == ids.get(b):
                return False
        mh, oh = ids.get("main_hand"), ids.get("off_hand")
        if oh and (not mh or D.two_hand(mh) or (mh == oh and D.item[mh].get("unique"))):
            return False
        lim = {}
        for i in ids.values():
            c = D.item[i].get("limitCategory")
            if c:
                lim[c] = lim.get(c, 0) + 1
                if lim[c] > (D.item[i].get("limitQuantity") or 1):
                    return False
        return True

    # ---- enchants
    def ench_fits(self, slug, sl, i):
        D, v = self.D, self.D.names["enchants"].get(slug)
        if not v:
            return False
        e, it = self.by_eff.get(v["effectId"]), D.item[i]
        if not e:                                # a name the sim knows with no database entry: not a real enchant
            return False
        if (e.get("classAllowlist") and D.cls["id"] not in e["classAllowlist"]) or not D.enchant_ok(e):
            return False
        if sl == "ranged":
            return "ranged" in v["slots"] and it.get("rangedWeaponType") in (1, 2, 3)
        if sl not in ("main_hand", "off_hand"):
            return sl in v["slots"]
        wt, shield, held = it.get("weaponType"), slug.startswith("shield_") or slug.endswith("shield_spike"), slug.startswith("off_hand_")
        if wt == SHIELD:
            return shield
        if wt == HELD:
            return held
        if shield or held or not ({"main_hand", "off_hand"} & set(v["slots"])):
            return False
        if slug.startswith("enchant_2h") or slug == "weapon_counterweight":
            return D.two_hand(i)
        return True

    def ench_options(self, sl, i, n=5):
        """The enchants worth simming on this item: the best few by stat value, and every one that isn't just stats."""
        seen, st, other = set(), [], []
        for slug, v in self.D.names["enchants"].items():
            if v["effectId"] in seen or any(x in slug for x in WEAK) or not self.ench_fits(slug, sl, i):
                continue
            seen.add(v["effectId"])
            e = self.by_eff.get(v["effectId"], {})
            val = ep_stats(ench_stats(e), [], self.w)
            if val > 0:
                st.append((val, slug))
            elif ench_other(e) and e.get("lvl", 60) >= 45 and sl in ("main_hand", "off_hand", "ranged", "hands", "head", "legs", "feet", "back"):
                other.append(slug)
        return [s for _, s in sorted(st, reverse=True)[:n]] + other

    def with_ench(self, g, sl, i):
        """The slot's row for item i: the enchant it has now if that still fits, else the best one for that kind of item."""
        D, e = self.D, g.get(sl, "").partition(" + ")[2]
        if e and not self.ench_fits(e, sl, i):
            it = D.item[i]
            kind = (sl, it.get("handType") == TWO, it.get("weaponType") in (HELD, SHIELD) and it.get("weaponType"), it.get("rangedWeaponType"))
            if kind not in self.fallback:
                opts = self.ench_options(sl, i)
                trial = {k: v for k, v in g.items() if not (sl == "main_hand" and D.two_hand(i) and k == "off_hand")}
                ds = self.S.many([{**trial, sl: f"{D.slug[i]} + {s}"} for s in opts], iters=SCREEN, **self.kw)
                self.fallback[kind] = max(((d, s) for d, s in zip(ds, opts) if d), default=(0, ""))[1]
            e = self.fallback[kind]
        return D.slug[i] + (f" + {e}" if e else "")

    # ---- building sets
    def build(self, g, sl, i, oh=None):
        g, D = dict(g), self.D
        if sl == "main_hand":
            if D.two_hand(i):
                g.pop("off_hand", None)
            elif oh or "off_hand" not in g:
                oh = oh or next((o for o in self.pool.get("off_hand", []) if o != i or not D.item[o].get("unique")), None)
                if oh:
                    g["off_hand"] = self.with_ench(g, "off_hand", oh)
        g[sl] = self.with_ench(g, sl, i)
        return g

    def dps(self, g):
        return self.S.run(g, iters=FULL, **self.kw)[0]

    def tries(self, g, sl):
        if sl == "main_hand":
            ts = [(i, None) for i in self.pool.get("two_hand", []) + self.pool.get("one_hand", [])]
        elif sl == "off_hand":
            mh = self.ids(g).get("main_hand")
            ts = [(i, None) for i in self.pool.get("off_hand", [])] if mh and not self.D.two_hand(mh) else []
        else:
            ts = [(i, None) for i in self.pool.get(KIND.get(sl, sl), [])]
        out = []
        for i, oh in ts:
            b = self.build(g, sl, i, oh)
            if self.valid(b):
                out.append((i, oh, b))
        return out

    # ---- the search
    def screen_slot(self, g, sl):
        ts = self.tries(g, sl)
        ds = self.S.many([b for _, _, b in ts], iters=SCREEN, **self.kw)
        res = sorted(((d, i, oh) for d, (i, oh, _) in zip(ds, ts) if d), reverse=True)
        out = res[:KEEP + (2 if sl == "main_hand" else 0)]
        if sl == "main_hand":       # off hands for the best one-handers
            ones = [i for _, i, _ in res if not self.D.two_hand(i)][:3]
            pairs = [(i, o) for i in ones for o in self.pool.get("off_hand", [])]
            built = [(i, o, self.build(g, sl, i, o)) for i, o in pairs]
            built = [x for x in built if self.valid(x[2])]
            ds = self.S.many([b for _, _, b in built], iters=SCREEN, **self.kw)
            out += sorted(((d, i, o) for d, (i, o, _) in zip(ds, built) if d), reverse=True)[:3]
        self.log(f"  {sl:9} " + ", ".join(f"{self.D.item[i]['name']} {d:.0f}" for d, i, _ in out[:4]))
        return out

    def screen(self, g, locked=()):
        return {sl: self.screen_slot(g, sl) for sl in ORDER if sl not in locked}

    def descend(self, g, cands):
        cur = self.dps(g)
        for rnd in range(5):
            moved = False
            for sl, cs in cands.items():
                opts = [self.build(g, sl, i, oh) for _, i, oh in cs]
                opts = [o for o in opts if o != g and self.valid(o)]
                if not opts:
                    continue
                ds = self.S.many(opts, iters=FULL, **self.kw)
                d, o = max(((d, o) for d, o in zip(ds, opts) if d), default=(None, None), key=lambda x: x[0])
                if d and d > cur + self.noise:
                    self.log(f"  round {rnd} {sl}: {cur:.1f} -> {d:.1f}")
                    g, cur, moved = o, d, True
            if not moved:
                break
        return g, cur

    def enchants(self, g):
        """Best enchant per slot, simmed. One that adds nothing (a resistance) is dropped."""
        D, cur = self.D, self.dps(g)
        for sl in ORDER:
            if sl not in g or sl in KIND:
                continue
            item, _, now = g[sl].partition(" + ")
            i = self.ids(g)[sl]
            if i not in D.item:
                continue
            if now:
                e0 = self.by_eff.get(D.names["enchants"].get(now, {}).get("effectId"), {})
                if not self.ench_fits(now, sl, i) or (ep_stats(ench_stats(e0), [], self.w) <= 0 and not ench_other(e0)):
                    g = {**g, sl: item}; now = ""
                    cur = self.dps(g)
            opts = [s for s in self.ench_options(sl, i) if s != now]
            if len(opts) > 5:
                ds = self.S.many([{**g, sl: f"{item} + {s}"} for s in opts], iters=SCREEN, **self.kw)
                opts = [s for _, s in sorted(((d, s) for d, s in zip(ds, opts) if d), reverse=True)[:4]]
            if not opts:
                continue
            gs = [{**g, sl: f"{item} + {s}"} for s in opts]
            ds = self.S.many(gs, iters=FULL, **self.kw)
            d, o = max(((d, x) for d, x in zip(ds, gs) if d), default=(None, None), key=lambda x: x[0])
            if d and d > cur + self.noise:
                self.log(f"  enchant {sl}: {o[sl].partition(' + ')[2]} {cur:.1f} -> {d:.1f}")
                g, cur = o, d
        return g, cur

    def runners_up(self, g, cands, n=3):
        """Per slot: the next best items in the finished set, as DPS vs the pick."""
        out, base, here = {}, self.dps(g), self.ids(g)
        for sl, cs in cands.items():
            alts = [(i, oh, self.build(g, sl, i, oh)) for _, i, oh in cs if i != here.get(sl)]
            alts = [a for a in alts if self.valid(a[2])][:n]
            ds = self.S.many([b for _, _, b in alts], iters=FULL, **self.kw)
            out[sl] = [{"id": i, **({"oh": oh} if oh else {}), "delta": round(d - base, 1)}
                       for (i, oh, _), d in zip(alts, ds) if d is not None]
        return out

    def run(self, start, cands=None):
        """cands: another search's screened candidates (same faction, same rules) to reuse in place of screening."""
        g = {sl: v for sl, v in start.items() if sl in ORDER}
        self.w = self.weights(g)
        self.pool = self._pool(self.ids(g).values())
        locked = ()
        if self.tier:
            g, locked = self.best_tier(g)
        cands = dict(cands) if cands else self.screen(g, locked)
        g = self.legal(g, cands, locked)
        g, d = self.descend(g, cands)
        if "off_hand" in g and not cands.get("off_hand"):     # it took a one-hander: now look at off hands properly
            cands["off_hand"] = self.screen_slot(g, "off_hand")
            g, d = self.descend(g, cands)
        g, d = self.enchants(g)
        g, d = self.descend(g, cands)                  # enchants can move the best items
        return {"gear": g, "dps": round(d, 1), "next": self.runners_up(g, cands), "pieces": list(locked), "cands": cands,
                "weights": {STATS[int(k)][0]: round(v, 2) for k, v in self.w.items()}}

    def legal(self, g, cands, locked=()):
        """The start set can hold items this variant doesn't allow (another faction's, a raid drop pre-raid, a tier
        piece): swap each for the slot's best screened item, so the search can't keep them."""
        ok_ids = {i for v in self.pool.values() for i in v}
        for sl in ORDER:
            cs, i = cands.get(sl) or [], self.ids(g).get(sl)
            if sl not in g or sl in locked or i in ok_ids:
                continue
            pick = next(((j, oh) for _, j, oh in cs if self.valid(self.build(g, sl, j, oh))), None)
            if pick:
                self.log(f"  {sl}: {self.D.item.get(i, {}).get('name', i)} isn't allowed here -> {self.D.item[pick[0]]['name']}")
                g = self.build(g, sl, *pick)
            elif sl != "main_hand":
                g = {k: v for k, v in g.items() if k != sl}
        return g

    def best_tier(self, g):
        best, T = None, self.D.tier
        for combo in itertools.combinations(T, self.tier):
            t = dict(g)
            for sl in combo:
                t[sl] = self.with_ench(t, sl, T[sl])
            if not self.valid(t):
                continue
            d = self.dps(t)
            if not best or d > best[0]:
                best = (d, t, combo)
        self.log(f"  best {self.tier}pc: {'+'.join(best[2])} {best[0]:.1f}")
        return best[1], best[2]
