"""BiS search for one variant: screen every usable item per slot (short sims), then coordinate descent (full sims):
swap in each slot's best candidates until nothing beats the set by more than the noise. Then pick enchants the same
way, and sim each slot's runners-up in the finished set (the "next best" list)."""
import itertools
from .data import TIER, ORDER

# rough stat values, only to pick which items get simmed (keys = WoWSims stat index)
W = {"5": .54, "11": .57, "17": .60, "18": .52, "12": 1.3, "3": .08, "13": .02}
KIND = {"finger1": "finger", "finger2": "finger", "trinket1": "trinket", "trinket2": "trinket"}
PAIR = {"finger1": "finger2", "finger2": "finger1", "trinket1": "trinket2", "trinket2": "trinket1"}
SCREEN, FULL, TOP_EP, KEEP, NOISE = 4000, 20000, 14, 4, 0.3

def ep_stats(st, areas):
    st = dict(st)
    for a in areas:
        extra = a.get("stats") or {str(n): v for n, v in enumerate(a.get("unitStats", {}).get("stats", [])) if v}
        for k, v in extra.items():
            st[k] = st.get(k, 0) + v
    return sum(W.get(k, 0) * v for k, v in st.items())

def ep(it):
    so = it.get("scalingOptions", {}).get("0", {})
    return ep_stats(so.get("stats", {}), so.get("areaStats", []))


class Search:
    def __init__(self, D, S, race="undead", hyjal=True, preraid=False, tier=0, log=print):
        self.D, self.S, self.race, self.hyjal, self.preraid, self.tier, self.log = D, S, race, hyjal, preraid, tier, log
        self.kw = dict(race=race, hyjal=hyjal)
        self.pool = self._pool()

    # ---- candidates
    def _pool(self):
        D, pool = self.D, {}
        for i, it in D.item.items():
            k = D.fits(it)
            if (not k or not 2 <= it.get("quality", 1) <= 4 or not D.available(i) or not D.faction_ok(i, self.race)
                    or i in TIER.values() or (self.preraid and D.is_raid(i))):
                continue
            pool.setdefault(k, []).append(i)
        for k in pool:
            by = sorted(pool[k], key=lambda i: ep(D.item[i]), reverse=True)
            eff = [i for i in by if D.item[i].get("itemEffects") and (ep(D.item[i]) > 0 or k == "trinket")]
            raid = [i for i in by if D.is_raid(i)]
            pool[k] = list(dict.fromkeys(by[:TOP_EP] + eff[:40 if k == "trinket" else 10] + raid))
        return pool

    def ids(self, g):
        return {sl: self.D.names["items"].get(v.split(" + ")[0]) for sl, v in g.items()}

    def ok(self, g, sl, i):
        return not (sl in PAIR and self.ids(g).get(PAIR[sl]) == i)

    def build(self, g, sl, i, oh=None):
        g = dict(g)
        e = g.get(sl, "").partition(" + ")[2]
        if sl == "main_hand":
            if self.D.fits(self.D.item[i]) == "staff":
                e = e if e.startswith("enchant_2h") else "enchant_2h_weapon_spellblasting"
                g.pop("off_hand", None)
            else:
                e = "weapon_spell_power"
                if oh:
                    g["off_hand"] = self.D.slug[oh]
        g[sl] = self.D.slug[i] + (f" + {e}" if e else "")
        return g

    def dps(self, g, iters=FULL):
        return self.S.run(g, iters=iters, **self.kw)[0]

    # ---- the search
    def tries(self, g, sl):
        if sl == "main_hand":
            best_oh = max(self.pool.get("off_hand", [None]), key=lambda i: ep(self.D.item[i]) if i else 0)
            return [(i, None) for i in self.pool.get("staff", [])] + [(i, best_oh) for i in self.pool.get("one_hand", [])]
        return [(i, None) for i in self.pool.get(KIND.get(sl, sl), []) if self.ok(g, sl, i)]

    def screen(self, g, locked=()):
        cands = {}
        for sl in ORDER:
            if sl in ("off_hand",) or sl in locked:
                continue
            ts = self.tries(g, sl)
            ds = self.S.many([self.build(g, sl, i, oh) for i, oh in ts], iters=SCREEN, **self.kw)
            res = sorted(((d, i, oh) for d, (i, oh) in zip(ds, ts) if d), reverse=True)
            cands[sl] = res[:KEEP + (2 if sl == "main_hand" else 0)]
            if sl == "main_hand":       # off-hands for the best one-handers
                ones = [i for _, i, oh in res if oh][:3]
                pairs = [(i, o) for i in ones for o in self.pool.get("off_hand", [])]
                ds = self.S.many([self.build(g, sl, i, o) for i, o in pairs], iters=SCREEN, **self.kw)
                cands[sl] += sorted(((d, i, o) for d, (i, o) in zip(ds, pairs) if d), reverse=True)[:3]
            self.log(f"  {sl:9} " + ", ".join(f"{self.D.item[i]['name']} {d:.0f}" for d, i, _ in cands[sl][:4]))
        return cands

    def descend(self, g, cands):
        cur = self.dps(g)
        for rnd in range(5):
            moved = False
            for sl, cs in cands.items():
                opts = [self.build(g, sl, i, oh) for _, i, oh in cs if self.ok(g, sl, i)]
                opts = [o for o in opts if o != g]
                if not opts:
                    continue
                ds = self.S.many(opts, iters=FULL, **self.kw)
                d, o = max(((d, o) for d, o in zip(ds, opts) if d), default=(None, None), key=lambda x: x[0])
                if d and d > cur + NOISE:
                    self.log(f"  round {rnd} {sl}: {cur:.1f} -> {d:.1f}")
                    g, cur, moved = o, d, True
            if not moved:
                break
        return g, cur

    def enchants(self, g):
        """Best enchant per slot, simmed (the few with the most spell power by rough value)."""
        D = self.D
        by_eff = {e["effectId"]: e for e in D.db["enchants"]}
        cur = self.dps(g)
        for sl in ORDER:
            if sl not in g or sl in ("finger1", "finger2", "trinket1", "trinket2", "off_hand"):
                continue
            item, _, now = g[sl].partition(" + ")
            if now:                                    # an enchant that adds nothing (e.g. a resistance) is dropped
                v0 = D.names["enchants"].get(now, {})
                e0 = by_eff.get(v0.get("effectId"), {})
                if ep_stats({str(n): x for n, x in enumerate(e0.get("unitStats", {}).get("stats", [])) if x}, []) <= 0 \
                        and not now.startswith(("arcanum", "enchant_2h", "weapon")):
                    g = {**g, sl: item}; now = ""
                    cur = self.dps(g)
            two = sl == "main_hand" and D.fits(D.item[D.names["items"][item]]) == "staff"
            opts = []
            for slug, v in D.names["enchants"].items():
                s2 = "main_hand" if sl == "main_hand" else sl
                if s2 not in v.get("slots", []) and not (sl == "main_hand" and "two_hand" in v.get("slots", [])):
                    continue
                if sl == "main_hand" and two != slug.startswith(("enchant_2h", "two_hand")) and not slug.startswith("arcanum"):
                    continue
                e = by_eff.get(v["effectId"], {})
                if not D.enchant_ok(e):
                    continue
                val = ep_stats({str(n): x for n, x in enumerate(e.get("unitStats", {}).get("stats", [])) if x}, [])
                if val > 0:
                    opts.append((val, slug))
            opts = [s for _, s in sorted(opts, reverse=True)[:4] if s != now]
            if not opts:
                continue
            gs = [{**g, sl: f"{item} + {s}"} for s in opts]
            ds = self.S.many(gs, iters=FULL, **self.kw)
            d, o = max(((d, x) for d, x in zip(ds, gs) if d), default=(None, None), key=lambda x: x[0])
            if d and d > cur + NOISE:
                self.log(f"  enchant {sl}: {o[sl].partition(' + ')[2]} {cur:.1f} -> {d:.1f}")
                g, cur = o, d
        return g, cur

    def runners_up(self, g, cands, n=3):
        """Per slot: the next best items in the finished set, as DPS vs the pick."""
        out, base = {}, self.dps(g)
        for sl, cs in cands.items():
            here = self.ids(g).get(sl)
            alts = [(i, oh) for _, i, oh in cs if i != here and self.ok(g, sl, i)][:n]
            ds = self.S.many([self.build(g, sl, i, oh) for i, oh in alts], iters=FULL, **self.kw)
            out[sl] = [{"id": i, **({"oh": oh} if oh else {}), "delta": round(d - base, 1)}
                       for (i, oh), d in zip(alts, ds) if d is not None]
        return out

    def run(self, start):
        g = dict(start)
        locked = ()
        if self.tier:
            g, locked = self.best_tier(g)
        cands = self.screen(g, locked)
        g = self.legal(g, cands, locked)
        g, d = self.descend(g, cands)
        g, d = self.enchants(g)
        g, d = self.descend(g, cands)                  # enchants can move the best items
        return {"gear": g, "dps": round(d, 1), "next": self.runners_up(g, cands), "pieces": list(locked)}

    def legal(self, g, cands, locked=()):
        """The start set can hold items this variant doesn't allow (another faction's, a raid drop pre-raid):
        swap each for the slot's best screened item, so the search can't keep them."""
        ok_ids = {i for k, v in self.pool.items() for i in v}
        for sl, cs in cands.items():
            i = self.ids(g).get(sl)
            if sl not in locked and i not in ok_ids and cs:
                _, j, oh = cs[0]
                self.log(f"  {sl}: {self.D.item.get(i, {}).get('name', i)} isn't allowed here -> {self.D.item[j]['name']}")
                g = self.build(g, sl, j, oh)
        if "off_hand" in g and self.ids(g).get("off_hand") not in ok_ids:
            g.pop("off_hand")
        return g

    def best_tier(self, g):
        best = None
        for combo in itertools.combinations(TIER, self.tier):
            t = dict(g)
            for sl in combo:
                t = self.build(t, sl, TIER[sl])
            d = self.dps(t)
            if not best or d > best[0]:
                best = (d, t, combo)
        self.log(f"  best {self.tier}pc: {'+'.join(best[2])} {best[0]:.1f}")
        return best[1], best[2]
