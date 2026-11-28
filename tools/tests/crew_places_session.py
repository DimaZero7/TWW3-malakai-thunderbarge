"""Session «crew_places»: the panel's OTHER crew places in the real game (the guns «Пушки», the bomb bays «Люки», the cupolas «Купола», the
harpoon «Гарпун»; the deck and the pub the old module sets), as a player goes: the opening buildings stand, each place opens in the panel (read from
the drawn components), a kind of each is hired by the panel's own card (gold once, the order waits, it stands next turn), then ONE battle proves
from battle memory that every seat of a place carries what the panel says (row, variant, weapon), that it fires (the ammunition module's counters per
group and per seat; the harpoon by its ability), that the panel's ammunition and range are the battle's, and shows each place at its own shot from
outside the hull. The hull's look (the land unit's mount row: harpoon, patches over missing bays) is read from memory at every state the run passes.

  py -3.14 tools/crew_cycle.py session crew_places --dry-run          everything but the game (the fake game, the real crew module and panel)
  py -3.14 tools/crew_cycle.py session crew_places [--option kinds=a|b|c|d|e] --stash-user-pack --human-flag-ours
                                                                       ONE launch (only with the author's permission), 13-17 min, limit 40 min
  py -3.14 tools/crew_cycle.py session crew_places --dry-run --break place_stock|no_place_weapon|hull_stuck   must FAIL on its step

The machinery is crew_hire's (tools/tests/crew_hire_session.py: the pack built the same way, the helpers of crew_hire_session.lua, the turn with
the treasury's movers watched, the battle of tools/crew_cycle.py Session.battle) and ship_panel's (the launch, the lock, the stash, the shutdown).
Kind sets (KIND_SETS, one launch each; a: the default): a = stock gun, stock bombs, grenades, harpoon; b = organ gun, fire bombs, axes, harpoon;
c, d, e = the clatter gun, the flame cannon, the flaming shells (the rest as a). The buildings stand BY SCRIPT on the idle force (tier gates and
development points would take a dozen turns for the guns' tier IV-V): each kind's cheapest opener and the place's when that one does not open it,
plus «Сборочная линия» (the guns' range bonus: their seats carry the bonus rows), the cargo hold III (ammunition +100 % for every crew) and the
beer hall (the pub). Answers: <run>/crew_places.jsonl, crew_places_summary.txt (the table P.*), cp_*.png, crew_places_*.png, men_crew_places.txt,
stats_crew_places.txt; build/crew_places/last_run.txt.
"""
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
TOOLS = REPO / "tools"
TESTS = TOOLS / "tests"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TESTS))
import port_probe as pp  # noqa: E402
import ship_session as ss  # noqa: E402
import shared_game as sg  # noqa: E402
import crew_hire_session as ch  # noqa: E402

OUT = REPO / "build" / "crew_places"
PACK = OUT / "pack"
CONFIG = OUT / "config.json"
LABEL = "crew_places"
DEFAULT_LIMIT = 2400
PREFIX = pp.PREFIX
PLACES = ["cannons", "bombs", "cupolas", "harpoon"]
ARMED = ["cannons", "bombs", "cupolas"]         # + rifles when the kind set hires them (s5r)
# one launch = one kind per place (the battle has one option a place); «a» is the default
KIND_SETS = {"a": {"cannons": "stock", "bombs": "stock", "cupolas": "stock", "harpoon": "on"},
             "b": {"cannons": "organ", "bombs": "fire", "cupolas": "axes", "harpoon": "on"},
             "c": {"cannons": "clatter", "bombs": "stock", "cupolas": "stock", "harpoon": "on"},
             "d": {"cannons": "flame", "bombs": "stock", "cupolas": "stock", "harpoon": "on"},
             "e": {"cannons": "flaming", "bombs": "stock", "cupolas": "stock", "harpoon": "on"},
             # stage 5 in the battle (docs/design/port-to-game.md 10.5): the bonus buildings stand, the battle gives what the panel draws.
             # s5r: the riflemen (crossbows) with «Тир», «Отсек инженера», «Хранилище»; s5g: the clatter gun with «Орудийная палуба», «Полигон»,
             # «Сборочная линия», the bombs with «Торпедная галерея» and the cargo hatch. Two launches: the riflemen's and the guns' buildings are
             # levels of the same lines (Тир / Полигон, Отсек / Сборочная линия, Хранилище / грузовой люк), one campaign holds one level a line
             "s5r": {"cannons": "stock", "bombs": "stock", "cupolas": "stock", "harpoon": "on", "rifles": "quarrellers"},
             "s5g": {"cannons": "clatter", "bombs": "stock", "cupolas": "stock", "harpoon": "on"}}
# the buildings stood besides the openers, per kind set (ALSO_STAND when not named): one level a line, the highest
STAND_SETS = {"s5r": ["Тир", "Отсек инженера", "Хранилище"],
              "s5g": ["Полигон", "Сборочная линия", "Торпедная галерея", "Упрощенный наружный грузовой люк"]}
# what the panel's rule gives with those buildings (docs/design/port-to-game.md 10.5; the author's examples): the bonus code of a group's rows, the
# ammunition percent of a group in the registry, the battle's start of a group, the numbers of the weapon's projectile row as the unit window draws them
S5_EXPECT = {"s5r": {"item": "S5.1", "rifles": {"code": "a110_r115_t87_d108", "pct": 30, "start": 229}},
             "s5g": {"item": "S5.2", "cannons": {"code": "a115_r110_t87_d105", "range": 143, "reload": 5.2},
                     "bombs": {"item": "S5.3", "pct": 130, "start": 258}}}
# stood with the openers, by name: the guns' range bonus (their seats then carry bonus rows: the battle's range is the panel's in-battle number),
# the ammunition +100 % of every crew (the panel's drawn ammunition against the battle's start)
ALSO_STAND = ["Сборочная линия", "Упрощенный наружный грузовой люк"]
# ordered for real after the stand (its completion is the game's event: the old module sets the pub's five seats then, no_panel; a stand by script
# has no event and the pub would stay empty)
ORDERS = ["Пивной чертог"]
HARPOON_KEY = "wh3_dlc25_unit_abilities_spear_of_grungni"
# the seats each place's fire is watched on (a frame at the seat's own counted shot): both guns, a front and a rear bay on either side, both cupolas
WATCH = {"cannons": [("ap_cannon_left", "place_cannon_left"), ("ap_cannon_right", "place_cannon_right")],
         "bombs": [("ap_bomb_bay_left_front", "place_bay_left_front"), ("ap_bomb_bay_right_rear", "place_bay_right_rear")],
         "cupolas": [("ap_cupola_front", "place_cupola_front"), ("ap_cupola_rear", "place_cupola_rear")],
         # the riflemen (s5r): a crossbowman on the right rail (Malakai stands at the left in this session)
         "rifles": [("ap_crew_right_2", "place_rifles_right")]}
PLACE_FRAMES = [f for seats in WATCH.values() for _, f in seats]
# overview frames at deployment (data/crew_cycle.json cameras): the light's reference (right), the bow with its gun ports (front), the keel with
# the bomb bays (below), the balloon's nose with the harpoon (nose), the cupolas on top (top)
OVERVIEW = ["right", "left", "front", "below", "nose", "top"]
HARPOON_FRAMES = ["nose", "harpoon_side"]
FIGHT_LIMIT = 240       # real seconds at speed 3; the old ammunition battles had every place fire within 190 battle seconds (run 20261103-131208)
ss.BUDGET.update({"bridge": 60, "barge": 90, "turn_barge": ch.TURN, "closed": 90, "openers": 150, "hire": 150, "unit_windows": 150,
                  "turn_hire": ch.TURN + 60, "battle": 1300, "after_battle": 150, "crew_smoke": 60})
RISKY = {"battle": "ONE real battle (tools/crew_cycle.py Session.battle): the campaign Lua restarts after it",
         "turn_barge": "a turn end by script", "turn_hire": "a turn end by script"}
LORD_ACTIVE = set(ch.LORD_BASELINE["active"].split(","))


# the place's words a group without its own takes (web/js/barge_buildings.js RIFLES, src/tww3_mtb_ship.lua)
RIFLE_WORDS = {"at": "у бортов", "stand": "Стоят у бортов", "come": "встанут к бортам", "came": "встали к бортам", "leave": "сойдут с бортов",
               "left": "стрелки сошли с бортов", "nobody": "У бортов никого", "empty_name": "пустые борта", "who": "Стрелки"}


def kind_words(c, g, option):
    """The place's words for a kind (M.crew_words(g, option)): a kind named in the singular (data/crew_options.json ui.gram) takes the place's
    words.one: come and stand in its number, came in its gender."""
    w = dict(c["words"].get(g) or RIFLE_WORDS)
    one = w.pop("one", None) or {}
    gram = ((c["options"].get(g) or {}).get(option) or {}).get("gram")
    if gram:
        for k in ("come", "stand"):
            if one.get(k):
                w[k] = one[k]
        if one.get("came_" + gram):
            w["came"] = one["came_" + gram]
    return w


def clean(text):
    """A drawn text without the game's colour tags."""
    return re.sub(r"\[\[[^\]]*\]\]", "", str(text or "")).strip()


def drawn_is(state, tip, want):
    """The row's drawn line says want: as is, in its tooltip (a line cut to fit), or cut with «…»."""
    s, t = clean(state), clean(tip)
    return s == want or t == want or (s.endswith("…") and want.startswith(s[:-1].rstrip()))


def broken_tag(state):
    """A drawn line cut inside its colour tag (src/tww3_mtb_ship_ui.lua fitLine cuts by characters, tags included): the player reads «[[col…»."""
    return "[[" in clean(state)


def number(text):
    m = re.search(r"\d+", clean(text).replace(" ", "").replace(" ", ""))
    return int(m.group(0)) if m else None


# ---------------------------------------------------------------- the pack and the config ----------------------------------------------------------------

def use_own():
    """crew_hire's and ship_panel's helpers read this session's pack and config (in this process only)."""
    ch.PACK, ch.CONFIG, ch.OUT = PACK, CONFIG, OUT
    ch.use_own_pack()


def kind_set(name):
    if name not in KIND_SETS:
        raise SystemExit(f"--option kinds={name}: one of {sorted(KIND_SETS)}")
    return dict(KIND_SETS[name])


def openers(conf, kinds):
    """The levels to stand: for each place's kind its cheapest opener (ship_config levels' unlocks), and the place's own (its mount, or for the
    harpoon its kind) when the kind's opener does not open it too; one level a chain (a higher level opens what the lower does). -> ([level rows],
    {group: {kind: level row, place: level row}})."""
    by_key = {r["key"]: r for r in conf["levels"]}
    groups = {g["key"]: g for g in conf["groups"]}

    def opens(r, g, o):
        return any(u["group"] == g and u["option"] == o for u in r.get("unlocks") or [])

    def cheapest(g, o):
        rows = [r for r in conf["levels"] if opens(r, g, o)]
        if not rows:
            raise SystemExit(f"crew_places: no building opens {g}:{o} (build/tree/ship_config.json levels' unlocks)")
        return min(rows, key=lambda r: (r["cost"], r["level"]))
    chosen, why = {}, {}
    for g, k in kinds.items():
        mount = groups[g].get("mount")
        kr = cheapest(g, k)
        pr = kr if (not mount or opens(kr, g, mount)) else cheapest(g, mount)
        why[g] = {"kind": kr["name"], "place": pr["name"]}
        for r in (kr, pr):
            have = chosen.get(r["chain"])
            if not have or r["level"] > have["level"]:
                chosen[r["chain"]] = r
    # a higher level of a chain must still open what the lower opened (the tree's levels repeat their lower unlocks)
    for g, k in kinds.items():
        mount = groups[g].get("mount")
        for o in [k] + ([mount] if mount else []):
            if not any(opens(r, g, o) for r in chosen.values()):
                raise SystemExit(f"crew_places: the chosen levels {[r['name'] for r in chosen.values()]} do not open {g}:{o}")
    return [by_key[r["key"]] for r in chosen.values()], why


def make_config(kinds_name="a"):
    use_own()
    cfg = ss.make_config(dict(ss.OPTIONS))
    conf = json.loads((REPO / "build" / "tree" / "ship_config.json").read_text(encoding="utf-8"))
    by_name = {r["name"]: r for r in conf["levels"]}
    kinds = kind_set(kinds_name)
    levels, why = openers(conf, kinds)
    also = [by_name[n] for n in STAND_SETS.get(kinds_name, ALSO_STAND) if n in by_name]
    # one level a line, the highest (a lower level of a line beside a higher would be a second slot of the same building)
    top = {}
    for r in levels + also:
        if r["chain"] not in top or r["level"] > top[r["chain"]]["level"]:
            top[r["chain"]] = r
    stands = [r["key"] for r in top.values()]
    groups = {g["key"]: g for g in conf["groups"]}
    options = {g["key"]: {o["key"]: {"hire": o["hire"], "upkeep": o["upkeep"], "ammo": o.get("ammo"), "name": o.get("name"), "gram": o.get("gram")}
                          for o in g["options"]} for g in conf["groups"]}
    crew = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))
    by_key = {r["key"]: r for r in conf["levels"]}
    parts = {p: k for k in stands for p in by_key[k].get("parts") or []}
    cfg["crew"] = {"plan": {"barge": "Прочный корпус", "side": "left", "hire": ("rifles", "empty"), "kinds": kinds, "set": kinds_name},
                   "keys": {"barge": by_name["Прочный корпус"]["key"], "stands": stands, "orders": [by_name[n]["key"] for n in ORDERS]}, "openers": why,
                   "stand_names": {r["key"]: r["name"] for r in conf["levels"] if r["key"] in stands}, "parts": parts,
                   "options": options, "words": {g: {**RIFLE_WORDS, **(groups[g].get("words") or {})} for g in groups}, "mounts": {g: groups[g].get("mount") for g in groups},
                   "seats": {g: crew["groups"][g]["seats"] for g in crew["groups"]}, "malakai": crew.get("malakai_at_rail"),
                   "rifle_seats": crew["groups"]["rifles"]["seats"], "group_seats": sum(len(g["seats"]) for g in crew["groups"].values()),
                   "harpoon_key": crew["groups"]["harpoon"]["options"]["on"].get("ability", HARPOON_KEY), "incidents": ch.INCIDENTS, "dilemma": ch.DILEMMA,
                   "costs": {r["key"]: r["cost"] for r in conf["levels"]}, "names": {g["key"]: {o["key"]: o.get("name") for o in g["options"]} for g in conf["groups"]},
                   "probe": None, "s5": S5_EXPECT.get(kinds_name)}
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    return cfg


def pack_tables():
    """The session pack's own rows the battle loads (battle_personalities, variants, battle_entity_stats, missile_weapons, projectiles)."""
    import pfh5
    import seat_models
    layouts = json.loads((REPO / "data" / "db_layouts.json").read_text(encoding="utf-8")) | json.loads((REPO / "data" / "weapon_layouts.json").read_text(encoding="utf-8"))
    names = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))["packs"]
    files, _ = pfh5.read_pack((PACK / names["campaign"]).read_bytes())
    return seat_models.pack_tables(files, layouts, ("battle_personalities", "variants", "battle_entity_stats", "missile_weapons", "projectiles"))


def seat_facts(tables):
    """{battle_personalities key: (variant, missile weapon key | '-' none | 'no_missile', the weapon's projectile, its effective_range | None when the
    projectile is the game's own row)}, from the pack's tables: what a man on a seat with that row carries in the battle."""
    pers = {r["key"]: r for r in tables.get("battle_personalities", [])}
    stats = {r["key"]: r for r in tables.get("battle_entity_stats", [])}
    weap = {r["key"]: r for r in tables.get("missile_weapons", [])}
    proj = {r["key"]: r for r in tables.get("projectiles", [])}
    out = {}
    for key, r in pers.items():
        st = r.get("battle_entity_stats")
        w = "-" if not st else ((stats.get(st) or {}).get("primary_missile_weapon") or ("no_missile" if st in stats else "?"))
        p = (weap.get(w) or {}).get("default_projectile")
        out[key] = (r.get("variant"), w, p, (proj.get(p) or {}).get("effective_range") if p else None)
    return out


# ---------------------------------------------------------------- the steps ----------------------------------------------------------------

class CrewPlacesSession(ch.CrewHireSession):
    def __init__(self, cfg, transport, session, run_dir, fake=False, tables=None):
        super().__init__(cfg, transport, session, run_dir, fake)
        self.jsonl = self.dir / "crew_places.jsonl"
        self.kinds = self.c["plan"]["kinds"]
        # the places this kind set hires (the riflemen in s5r) and those of them with a weapon
        self.places = PLACES + (["rifles"] if "rifles" in self.kinds else [])
        self.armed = ARMED + (["rifles"] if "rifles" in self.kinds else [])
        self.tables = tables if tables is not None else pack_tables()
        self.facts = seat_facts(self.tables)
        self.panel = {}            # {group: {ammo, range, range_bonus, texts}} as the unit windows draw them

    def read_places(self, label):
        """Every place as drawn (I.place_read: the rows beside the tree on the buildings tab, then the ship tab's blueprint), a picture of the ship
        tab (cp_places_<label>.png) and one of the rows (cp_places_<label>_rows.png, the rows cut out twice the size). -> the read."""
        read = self.cz("place_read", {"groups": self.places}, 40)
        if not read.get("opened"):
            return read
        self.sleep(0.6)
        self.shoot(f"cp_places_{label}")
        self.cz("show_tab", {"tab": "tree"})
        self.sleep(0.6)
        boxes = [((read.get("places") or {}).get(g) or {}).get("row", {}).get("box") for g in self.places]
        boxes = [b for b in boxes if b]
        crop = None
        if boxes:
            x0, y0 = min(b["x"] for b in boxes), min(b["y"] for b in boxes)
            x1, y1 = max(b["x"] + b["w"] for b in boxes), max(b["y"] + b["h"] for b in boxes)
            crop = {"rows": {"x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0}}
        self.shoot_crops(f"cp_places_{label}_rows", crop)
        return read

    def place_rows(self, read, label, want):
        """The drawn facts of every place against want(g, p) -> (ok, expected text); one table row a place. -> all ok."""
        ok_all = True
        for g in self.places:
            p = (read.get("places") or {}).get(g) or {}
            ok, expected = want(g, p)
            r = p.get("row") or {}
            # a line cut inside its colour tag is what the player reads: a failure in the game; the fake's text measures are not the game's (noted)
            if broken_tag(r.get("state")):
                expected += "; the line not cut inside its colour tag"
                if not self.fake:
                    ok = False
            ok_all = ok_all and ok
            measured = (f"area {p.get('area')}, empty layer {p.get('empty')}, kind layers shown {p.get('layers')}, sketches {p.get('sketches')}, tags {p.get('tags')}; "
                        f"the row: padlock {r.get('padlock')}, waiting {r.get('waiting')}, line «{clean(r.get('state'))}» (tooltip «{clean(r.get('tip'))}», "
                        f"read from {r.get('tip_from')})")
            self.row(f"P.{g} ({label})", expected, measured, "ok" if ok else "FAILED", f"cp_places_{label}.png")
        return ok_all

    def hull_check(self, label, want):
        hull, c = self.cz("hull_read"), self.crew()
        v = self.hull_row(f"Hull ({label})", hull, c, f"cp_places_{label}.png" + (" (the hull is seen in the battle only: crew_places_front/below/nose.png)" if label == "stand" else ""), want)
        return v, hull

    # -- the places before any opener: each locked, the line names its opener; the hull with every patch and no harpoon
    def sclosed(self):
        try:
            self.establish("the places' rows before their buildings")
        except ch.Precondition as e:
            return "failed", str(e), {}
        read = self.read_places("closed")
        if not read.get("opened"):
            return "failed", f"the panel did not open: {read.get('why')}", read

        def want(g, p):
            r = p.get("row") or {}
            pad = (r.get("padlock") or {}).get("own")
            ok = pad is True and (clean(r.get("state")).startswith("Откроет «") or clean(r.get("tip")).startswith("Откроет «")) and not p.get("layers")
            return ok, "locked: the padlock on its row, the line «Откроет «<building>»», no kind drawn on the blueprint"
        ok = self.place_rows(read, "closed", want)
        hv, hull = self.hull_check("closed", "ncb")
        self.cz("close")
        status = "failed" if hv == "FAILED" else ("ok" if ok else "differs")
        return status, (f"places {json.dumps({g: (p.get('row') or {}).get('state') for g, p in (read.get('places') or {}).items()}, ensure_ascii=False)}; parts "
                        f"{read.get('parts')}; hull {hull.get('code')} ({hull.get('from')})"), read

    # -- the openers stood by script on the idle force (no construction in a slot): each place opens in the panel, the bays drawn, the hull follows
    def sopeners(self):
        keys = self.c["keys"]["stands"]
        st = self.cz("stand", {"keys": keys}, 90)
        stood = self.data("state", {"keys": keys})["levels"]
        standing = {k.removeprefix(PREFIX): stood[k].get("standing") for k in keys}
        # then the beer hall by a real order (its completion at the turn end sets the pub: the game's event the old module follows)
        ordered = []
        for k in self.c["keys"].get("orders") or []:
            taken, otext, _ = self.order(k, "pub")
            ordered.append(("taken " if taken else "NOT taken ") + otext)
        self.sleep(1.0)
        read = self.read_places("open")
        c = self.crew()
        words = self.c["words"]

        def want(g, p):
            r = p.get("row") or {}
            nobody = words.get(g, {}).get("nobody") or ""
            pad = (r.get("padlock") or {}).get("own")
            empty = p.get("empty")
            empty_ok = empty == "none" or (isinstance(empty, dict) and empty.get("own") is True)
            ok = pad is False and drawn_is(r.get("state"), r.get("tip"), nobody) and empty_ok and (c["groups"].get(g) or {}).get("place") is True
            return ok, f"open and empty: no padlock, the line «{nobody}», the place's empty layer on the blueprint (where it has one), the model's place true"
        ok = self.place_rows(read, "open", want)
        parts = read.get("parts") or {}
        part_bad = {p: parts.get(p) for p in self.c["parts"] if parts.get(p) != "ink"}
        self.row("P.parts (open)", f"the parts of the stood buildings inked on the blueprint: {sorted(self.c['parts'])}", f"stages {parts}",
                 "ok" if not part_bad else f"FAILED: {part_bad}", "cp_places_open.png")
        hv, hull = self.hull_check("open", "nb")
        self.cz("close")
        all_stood = all(standing.values())
        status = "failed" if hv == "FAILED" or not all_stood else ("ok" if ok and not part_bad else "differs")
        return status, (f"stood by script {[self.c['stand_names'].get(k) for k in keys]} (openers {self.c['openers']}): {st.get('add')}; standing {standing}; "
                        f"ordered {ordered}; the bridge wrote {st.get('wrote')}; places (model) {({g: (c['groups'].get(g) or {}).get('place') for g in self.places})}; parts not inked "
                        f"{part_bad or 'none'}; hull {hull.get('code')} ({hull.get('from')})"), {"stand": st, "read": read}

    # -- each place's kind by the panel's own card: the gold once, the order waits, the seats unchanged; the row says it comes
    def shire(self):
        try:
            self.establish("the hire by the panel's cards")
        except ch.Precondition as e:
            return "failed", str(e), {}
        texts, ok_all, paid_all = [], True, 0
        for g in self.places:
            k = self.kinds[g]
            r = self.cz("pick", {"group": g, "option": k}, 60)
            if r.get("missing"):
                texts.append(f"{g}: no component {r['missing']}")
                ok_all = False
                continue
            b, a = r["before"], r["after"]
            paid = (b.get("gold") or 0) - (a.get("gold") or 0)
            hire = self.hire_of(g, k)
            ga = a["groups"][g]
            ok = paid == hire and ga.get("order") == k and a.get("plan") == b.get("plan")
            ok_all = ok_all and ok
            paid_all += paid
            texts.append(f"{g}: {k} paid {paid} (hire {hire}), order {ga.get('order')}, seats {'unchanged' if a.get('plan') == b.get('plan') else 'CHANGED'}"
                         + ("" if ok else " WRONG"))
        self.sleep(0.8)
        self.shoot("cp_picker")
        read = self.read_places("ordered")
        words, names = self.c["words"], self.c["names"]

        def want(g, p):
            # the row: the whole sentence when it fits, else a shorter wording with the whole sentence in the tooltip the GAME's component holds
            # (src/tww3_mtb_ship_ui.lua fitLine; run 20261128-025605 cut «…встанут в порты в…»)
            r = p.get("row") or {}
            name, come = names[g][self.kinds[g]], kind_words(self.c, g, self.kinds[g])["come"]
            line = f"{name}: {come} в начале хода"
            short = [f"{name}: {come}", f"{name}: в найме"]
            s, t = clean(r.get("state")), clean(r.get("tip"))
            shown_ok = s == line or (s in short and t == line) or (s.endswith("…") and t == line and short[-1].startswith(s[:-1].rstrip()))
            tip_game = r.get("tip_from") == "game" or s == line
            ok = (r.get("waiting") or {}).get("own") is True and shown_ok and (tip_game or self.fake)
            return ok, (f"ordered: the hourglass on its row, the line «{line}» or a shorter one ({' / '.join(short)}) with the whole line in the tooltip "
                        f"of the game's component (read: {r.get('tip_from')})")
        drawn_ok = self.place_rows(read, "ordered", want)
        self.cz("close")
        self.hired_gold = paid_all
        return ("ok" if ok_all and drawn_ok else "differs"), "; ".join(texts) + f"; paid in all {paid_all}", {"read": read}

    # -- each kind's unit window in the picker: the ammunition and the range the panel promises (with its bonus lines), the upkeep line
    def sunit_windows(self):
        texts, ok_all = [], True
        for g in self.armed:
            k = self.kinds[g]
            r = self.cz("unit_window", {"group": g, "option": k}, 60)
            if r.get("opened") is False:
                return "failed", f"the panel did not open: {r.get('why')}", r
            self.sleep(0.8)
            self.shoot_crops(f"cp_unit_{g}", {"window": r.get("window_box"), "upkeep": r.get("upkeep_box")})
            rows = r.get("rows") or {}
            lines = [clean(t) for t in r.get("texts") or []]
            rng = [l for l in lines if l.startswith("Дальность")]
            bonus = sum(int(x) for l in rng if "в бою пока не действует" not in l for x in re.findall(r"Дальность[^+\-−\d]*([+\-−]?\d+)\s*%", l.replace("−", "-")))
            self.panel[g] = {"ammo": number(r.get("ammo_text")), "range": number(rows.get("range")), "range_bonus": bonus, "range_lines": rng,
                             "ammo_text": clean(r.get("ammo_text")), "upkeep_text": clean(r.get("upkeep_text")),
                             # every stat as the window draws it (stage 5: the battle's row against these)
                             "rows": {k: clean(v) for k, v in rows.items()}}
            # the picker's foot: the crew's whole upkeep now and with the orders of this turn (every place's kind is ordered by now)
            want_up = f"со следующего хода {sum(self.upkeep_of(x, self.kinds[x]) for x in self.places)}"
            ok = self.panel[g]["ammo"] is not None and want_up in self.panel[g]["upkeep_text"]
            ok_all = ok_all and ok
            texts.append(f"{g} {k}: window {r.get('window')}, ammunition «{self.panel[g]['ammo_text']}», range «{rows.get('range')}» (its lines {rng}), "
                         f"upkeep «{self.panel[g]['upkeep_text']}» (want «…{want_up}»)")
        self.cz("close")
        return ("ok" if ok_all else "differs"), "; ".join(texts), {"panel": self.panel}

    # -- turn end: the orders stand, the upkeep once; the rows of every place's seats; the drawn rows; the hull with the harpoon and no patch
    def sturn_hire(self):
        upkeep = sum(self.upkeep_of(g, self.kinds[g]) for g in self.places)
        back, once, text, d = self.turn("hire", upkeep)
        c = d["after"]
        plan = c.get("plan") or {}
        bad = []
        for g in self.armed:
            k, tail = self.kinds[g], ch.boost_suffix((c.get("boost") or {}).get(g))
            for s in self.c["seats"][g]:
                want = f"mtb_bp_{k}_{s.removeprefix('ap_')}{tail}"
                if g == "rifles" and str(plan.get(s)).startswith("mtb_bp_malakai_rail"):
                    continue        # Malakai's own seat at the rail
                if plan.get(s) != want:
                    bad.append(f"{s}={plan.get(s)} (want {want})")
        stands = {g: (c["groups"].get(g) or {}).get("standing") for g in self.places}
        barge = self.cz("barge")
        try:
            self.establish("the places' rows after the turn")
        except ch.Precondition as e:
            self.s.log("precondition", e)
        read = self.read_places("stand")
        names = self.c["names"]

        def want(g, p):
            r = p.get("row") or {}
            name = names[g][self.kinds[g]]
            # the kind's own layer on the blueprint, where the art has one (place_read: known_layers), and no other kind's
            layer_ok = (p.get("layers") or []) == ([self.kinds[g]] if self.kinds[g] in (p.get("known_layers") or []) else [])
            ok = (r.get("waiting") or {}).get("own") is False and drawn_is(r.get("state"), r.get("tip"), name) and layer_ok and stands.get(g) == self.kinds[g]
            return ok, f"stands: no hourglass, the line «{name}», the kind's layer on the blueprint (where it has one), the model's standing {self.kinds[g]}"
        drawn_ok = self.place_rows(read, "stand", want)
        # the turn's report names each kind with its verb in its own number and gender («Пушка барки» встала в порты, «Гарпун» встал на нос)
        said = [f"«{names[g][self.kinds[g]]}» {kind_words(self.c, g, self.kinds[g])['came']}" for g in self.places]
        missing = [x for x in said if x not in str(text)]
        self.row("P.came (words)", "the turn's report: " + "; ".join(said), "the panel's foot as read at the turn's end: " + ("all there" if not missing else f"missing {missing}"),
                 "ok" if not missing else "differs", "")
        hv, hull = self.hull_check("stand", "h")
        self.cz("close")
        self.before_battle = c
        off = barge.get("harpoon_off")
        harpoon_ok = off is False or off is None
        self.row("P.harpoon (bundle)", "the harpoon stands: the force's bundle mtb_bundle_harpoon_off is gone (the unit has its ability)",
                 f"has_effect_bundle {off}" + (" (not answered)" if off is None else ""), "not measured" if off is None else ("ok" if off is False else "FAILED"), "")
        ok = back and once and not bad and all(stands[g] == self.kinds[g] for g in self.places) and c.get("status") == "applied"
        status = "failed" if hv == "FAILED" else ("ok" if ok and drawn_ok and harpoon_ok else "differs")
        return status, (f"{text}; the model {stands}; seat rows {'as the kinds with their boost tails' if not bad else bad}; boosts {c.get('boost')}, bonuses "
                        f"{c.get('bonus')}, ammo pct {c.get('ammo_pct')}; crew status {c.get('status')}; harpoon bundle {barge.get('harpoon_off')}; hull "
                        f"{hull.get('code')} ({hull.get('from')})"), d

    # -- ONE battle: memory, fire, numbers, frames
    def men_lines(self, text):
        """{seat: (row, variant, weapon)} from C.men's lines."""
        out = {}
        for line in str(text).splitlines():
            m = re.match(r"^\d+ (\S+) (\S+) var=(\S+) anim=\S+ w=(\S+)", line)
            if m and m.group(1) not in out:
                out[m.group(1)] = (m.group(2), m.group(3), m.group(4))
        return out

    def sbattle(self):
        c0 = self.crew()
        plan = c0.get("plan") or {}
        hull = self.cz("hull_read")
        harpoon_key = self.c["harpoon_key"]
        groups_want = [g for g in self.armed if self.kinds.get(g) not in (None, "empty", "none")] + ["malakai"]
        got = {}
        if self.fake:
            men = self.fake_men(LABEL)
            self.send("return fake_restart_crew()", 20)
        else:
            mk = self.c["malakai"]
            side = c0.get("side") or "left"
            self.s.malakai = {"seat": mk["seats"][side], "row": f"mtb_bp_malakai_rail_{side}", "helm_seat": mk["helm_seat"], "helm_row": mk["helm_crew"], "probe": {}}
            saver = self.s.save_result
            self.s.save_result = lambda result: (got.update(result), saver(result))
            shot_frames = [{"seat": s_, "frames": [f], "burst": 3, "gap": 0.4, "settle": ch.SHOT_SETTLE} for g in groups_want if g in WATCH for s_, f in WATCH[g]]
            # Malakai at the rail at his own shot, one frame (data/crew_cycle.json seat_frames: seat1_left on the left, mal_right on the right)
            shot_frames.append({"seat": mk["seats"][side], "frames": ["seat1_left" if side == "left" else "mal_right"], "burst": 3, "gap": 0.4, "settle": ch.SHOT_SETTLE})
            try:
                # the enemy held still and unkillable (ammo_fight.lua keep_enemy: the distance is ours, the fight lasts while the places need it); the
                # order of the places (places_fight.lua P.order: a standoff at 70 m for the guns, the cupolas and the rail, over the enemy for the
                # bombs); done when every wanted group counted a shot and the harpoon is out (P.done), then 12 s; each watched seat's frames at its
                # own counted shot; the harpoon by the controller once the crew fired, its frames at once
                self.s.battle({"label": LABEL, "from_game": True, "ammo_report": True, "fight": FIGHT_LIMIT, "lord_after": True, "after_fire": 12,
                               "shots": OVERVIEW, "seat_shots": PLACE_FRAMES, "fight_cam": "right", "seat_report": True, "groups_watch": True,
                               "prelude": ["ammo_fight.lua", "places_fight.lua"],
                               "prelude_code": (f"local k = _G.mtb_ammo_t.keep_enemy(); return k .. '; ' .. _G.mtb_places.setup('{','.join(groups_want)}', "
                                                f"'{harpoon_key if self.kinds.get('harpoon') == 'on' else ''}')"),
                               "order_code": "_G.mtb_places.order()", "until_code": "_G.mtb_places.done()",
                               "end_code": "return _G.mtb_ammo_t.release_enemy()",
                               "shot_frames": shot_frames,
                               "harpoon": ({"after_fire": 5, "max_range": 280, "frames": HARPOON_FRAMES} if self.kinds.get("harpoon") == "on" else None)})
            finally:
                self.s.save_result = saver
                self.s.malakai = None
            path = self.dir / f"men_{LABEL}.txt"
            men = path.read_text(encoding="utf-8") if path.exists() else ""
        lines = self.men_lines(men)
        report = str(got.get("ammo_report") or "")
        seats = {} if self.fake else ch.parse_seat_report(got.get("seat_report"))
        first = got.get("group_first") or {}
        status, texts = "ok", []
        # memory: every seat of every place (and the deck, the pub) carries the row the crew module planned for the panel's kind, with the
        # pack's variant and weapon of that row
        for g in self.armed + ["deck", "pub"]:
            facts = []
            for s in self.c["seats"][g]:
                row = plan.get(s)
                want_var, want_w, _, _ = self.facts.get(row, ("?", "?", None, None))
                seen = lines.get(s)
                ok = bool(seen) and seen[0] == row and seen[1] == want_var and seen[2] == want_w
                if g in self.kinds and self.kinds[g] not in ("empty", "none") and want_w in ("-", "no_missile", "?"):
                    ok = False      # an armed kind's seat must carry a missile weapon
                if g in ("deck", "pub") and not str(row).startswith("mtb_bp_stock_"):
                    ok = False      # the deck's crew always, the pub's regulars with the beer hall standing
                facts.append((s, ok, f"{'ok' if ok else 'FAIL'} {s}: {seen} (want {row}, var {want_var}, w {want_w})"))
            g_ok = bool(lines) and all(f[1] for f in facts)
            what = (f"the panel's kind «{self.c['names'][g].get(self.kinds[g])}»" if g in self.kinds else
                    ("the deck's crew (always, no panel)" if g == "deck" else "the pub's regulars (the beer hall, no panel)"))
            self.row(f"P.{g} (memory)", f"every seat carries {what}: the planned row, its variant and weapon (battle memory C.men; the pack's tables)",
                     "; ".join(f[2] for f in facts) + (" [fake: the seats as the last write left them]" if self.fake else ""),
                     "ok" if g_ok else "FAILED", f"men_{LABEL}.txt")
            if not g_ok:
                status = "failed"
            texts.append(f"{g} memory {'ok' if g_ok else 'FAILED'}")
        # fire: each group's own counted shots (the ammunition module: projectiles of its weapon's own record shot by its men), per seat, the
        # distance at its first counted shot
        for g in self.armed:
            k = self.kinds[g]
            m = re.search(rf"{g} {k} (\d+)/(\d+) shots (\d+)", report)
            per = {s: (seats.get(s) or (None, None))[1] for s in self.c["seats"][g]}
            if self.fake:
                verdict, measured = "not measured", "fake: no battle"
            elif not m:
                verdict, measured = "not measured", f"no part «{g} {k} …» in the report «{report[:200]}»"
            else:
                shots = int(m.group(3))
                silent = [s for s, n in per.items() if not n]
                # the group's count and its seats' come from one call (Session.battle: tww3_mtb_ammo.snapshot): they must add up
                summed = sum(n or 0 for n in per.values())
                verdict = ("FAILED: no shot" if shots == 0 else f"differs: the seats add up to {summed}, the group counted {shots}" if summed != shots
                           else "ok" if not silent else f"partial: silent {silent}")
                measured = f"{g} {k} shots {shots}; per seat {per} (one moment, the sum {summed}); first counted at {first.get(g)} (near = the nearest enemy then, m)"
                if (shots == 0 or summed != shots) and status == "ok":
                    status = "differs"
            how = {"cannons": "the standoff at 45-95 m, over the target for a moment if silent 40 s", "bombs": "the barge over the enemy (attack_unit)",
                   "cupolas": "the standoff at 45-95 m", "rifles": "the standoff at 45-95 m"}[g]
            self.row(f"P.{g} (fire)", f"every seat fires its own weapon ({how}); frames at its own shot from outside the hull",
                     measured, verdict, ", ".join(f"{LABEL}_firing_{f}__<camera>_burst2/3.png" for _, f in WATCH[g]))
            # ammunition: the battle's start of the group = the panel's drawn number
            start = int(m.group(2)) if m else None
            pa = (self.panel.get(g) or {}).get("ammo")
            av = "not measured" if start is None or pa is None else ("ok" if start == pa else "differs")
            self.row(f"P.{g} (ammunition)", "the battle's start of the group = the ammunition the kind's unit window draws",
                     f"battle {start}, panel «{(self.panel.get(g) or {}).get('ammo_text')}»", av, f"cp_unit_{g}_window.png")
            if av == "differs" and status == "ok":
                status = "differs"
            # range: the projectile of the weapon the seat's man carries (memory w= -> the pack's projectile row, the data the battle loads) = the
            # panel's number with its in-battle range bonus
            s0 = self.c["seats"][g][0]
            seen = lines.get(s0)
            fact = self.facts.get(seen[0]) if seen else None
            battle_range = fact[3] if fact else None
            p = self.panel.get(g) or {}
            if k in ("stock", "fire") and g == "bombs":
                rv, rm = "not measured", "the bombs fall under the barge: the panel draws no range number («под баркой»)"
            elif battle_range is None:
                rv, rm = "not measured", (f"the seat's weapon {fact[1] if fact else '?'} fires the game's own projectile {fact[2] if fact else '?'} (not in the pack; its "
                                          f"range is not read in the battle); the panel draws «{p.get('range')}», lines {p.get('range_lines')}")
            else:
                with_bonus = round((p.get("range") or 0) * (100 + (p.get("range_bonus") or 0)) / 100)
                rv = "not measured" if p.get("range") is None else ("ok" if battle_range in (p.get("range"), with_bonus) else "differs")
                rm = (f"battle: {seen[2]} -> {fact[2]} effective_range {battle_range}; panel: drawn {p.get('range')}, in-battle range bonus "
                      f"{p.get('range_bonus')} % -> {with_bonus}; lines {p.get('range_lines')}")
            self.row(f"P.{g} (range)", "the range the man's weapon has in the battle = the panel's number (with its in-battle bonus; the bonuses marked «в бою "
                     "пока не действует» left out)", rm, rv, f"cp_unit_{g}_window.png")
        if self.c.get("s5"):
            self.s5_failed = None
            if self.s5_rows(c0, lines, got, first) and status == "ok":
                status = "differs"
            if self.s5_failed:
                status = "failed"
                texts.append(self.s5_failed)
        # the harpoon: the unit has the ability in the battle (battle_read.lua: the lord's active abilities), fired once by the controller,
        # can_perform before true, after false
        lord = self.lord_read(self.dir / f"read_{LABEL}.txt")
        active = set(str(lord.get("active") or "").split(",")) - {""}
        if self.fake:
            hv, hm = "not measured", "fake: no battle"
        elif self.kinds.get("harpoon") != "on":
            hv, hm = "not measured", "no harpoon in this kind set"
        else:
            # the throw by the game's facts (places_fight.lua P.harpoon_state): a projectile that left a man of the lord's unit after the call and
            # is not a crew group's own shot (the ammunition module's unit_shots, the record's key), the ability's button in the HUD before and
            # after. can_perform_special_ability only says the unit has the ability (true before and after: run 20261128-025605), not a verdict
            use = got.get("harpoon_use") or {}
            has = harpoon_key in active
            own = {f[2] for f in self.facts.values() if f[2]}
            thrown, why = harpoon_thrown(use.get("after"), own) if use.get("fired") else (None, f"not called: {use.get('tries')}")
            hv = ("FAILED: no ability in the battle" if not has else "ok" if thrown is True else "FAILED: not thrown" if thrown is False
                  else "not measured")
            hm = f"{why}; the lord's active abilities {sorted(active)}; the call {use.get('fired')}; the game after {use.get('after')}"
            if not has or thrown is False:
                status = "failed"
        self.row("P.harpoon (battle)", f"{harpoon_key} among the unit's abilities; once by the controller (the player's click) on the nearest enemy within "
                 "280 m once the crew fired; the throw by the game's facts: a projectile leaves the unit after the call (its record's key), the ability's "
                 "button; frames from the call (the nose: before, then every 0.4 s at half speed)", hm, hv,
                 f"{LABEL}_harpoon_{HARPOON_FRAMES[0]}_before.png, {LABEL}_harpoon_{HARPOON_FRAMES[0]}_call00..07.png, {LABEL}_harpoon_{HARPOON_FRAMES[1]}(_burst2/3).png")
        # the lord: as in crew_hire's run with the harpoon's ability added
        if not self.fake:
            dep = lord
            want_active = LORD_ACTIVE | ({harpoon_key} if self.kinds.get("harpoon") == "on" else set())
            l_ok = dep.get("type") == ch.LORD_BASELINE["type"] and dep.get("commanding") == "true" and active == want_active
            self.row("L (lord)", f"the lord's unit at deployment: {ch.LORD_BASELINE['type']}, commanding, abilities {sorted(want_active)}",
                     f"type {dep.get('type')}, commanding {dep.get('commanding')}, active {sorted(active)}, HP {dep.get('hp')}/{dep.get('hpmax')}",
                     "ok" if l_ok else "differs", f"read_{LABEL}.txt")
        self.row("P.look", "each place at its own shot from outside the hull (the guns' muzzle, the bombs leaving the bays, the cupolas' throw); the hull at "
                 "deployment: the gun ports with barrels, the bomb bays open, the harpoon on the balloon's nose, no patch",
                 "pictures only (judged by eye)" if not self.fake else "not measured (fake)", "see pictures" if not self.fake else "not measured",
                 ", ".join(f"{LABEL}_{n}.png" for n in OVERVIEW))
        texts.append(f"hull before the battle {hull.get('code')} ({hull.get('from')}); the report {report[:400]}; seats {got.get('seat_report')}; first shots {first}; "
                     f"harpoon {got.get('harpoon_use')}; until {got.get('until_done_after')} s ({got.get('until_last')}); fight {got.get('fight_seconds')} s; back on the map "
                     f"{got.get('back_on_map')}")
        return status, "; ".join(texts), {**got, "men": lines}

    def s5_rows(self, c0, lines, got, first):
        """Stage 5 in the battle (S5_EXPECT of the kind set): with the bonus buildings standing, the battle gives what the panel draws. Per group:
        the bonus code of its rows (the crew module) and on every seat in memory; the projectile row of the weapon a man carries (memory -> the
        pack's tables) against the numbers the unit window draws; the battle's ammunition start and the registry's percent; and as behaviour, the
        time between a seat's counted shots against the reload, the distance at the group's first counted shot against the range. -> any differs."""
        exp, bad = self.c["s5"], False
        proj = {r["key"]: r for r in self.tables.get("projectiles", [])}
        times = {}
        for part in str(got.get("seat_times") or "").split():
            seat, _, ts = part.partition("@")
            times[seat] = [float(x) for x in ts.split("/") if x]
        boost, pct_text = c0.get("boost") or {}, str(c0.get("ammo_pct") or "")
        report = str(got.get("ammo_report") or "")
        for g in self.armed:
            e = exp.get(g)
            if not e:
                continue
            item = e.get("item") or exp["item"]
            k = self.kinds[g]
            p = self.panel.get(g) or {}
            drawn = p.get("rows") or {}
            if e.get("code"):
                code = boost.get(g)
                seats = [s for s in self.c["seats"][g] if not str((lines.get(s) or ("",))[0]).startswith("mtb_bp_malakai")]
                wrong = [f"{s}={(lines.get(s) or ('-',))[0]}" for s in seats if not str((lines.get(s) or ("",))[0]).endswith("_" + e["code"])]
                v = "ok" if code == e["code"] and not wrong and seats else "FAILED"
                self.row(f"{item} {g} (code)", f"boost_code('{g}') = {e['code']}; every seat of the group carries mtb_bp_{k}_<seat>_{e['code']} (battle memory)",
                         f"the crew module {code}; seats {len(seats)}, not that code: {wrong or 'none'}" + (" [fake: the seats as its write left them]" if self.fake else ""),
                         v, f"men_{LABEL}.txt")
                if v == "FAILED":
                    self.s5_failed = f"S5 seats not boosted: {g} {wrong[:3]}"
                # the weapon's projectile row the man carries (memory w= -> the pack's tables) against the unit window's numbers
                seen = lines.get(seats[0]) if seats else None
                fact = self.facts.get(seen[0]) if seen else None
                row = proj.get(fact[2]) if fact else None
                if row:
                    shots_k = (row.get("projectile_number") or 1) * (row.get("shots_per_volley") or 1)
                    battle = {"range": row.get("effective_range"), "reload": row.get("base_reload_time"),
                              "damage": ((row.get("damage") or 0) + (row.get("ap_damage") or 0)) * shots_k, "ap": (row.get("ap_damage") or 0) * shots_k}
                    panel_n = {kk: (float(str(drawn.get(kk)).replace(",", ".")) if re.fullmatch(r"\d+(?:[.,]\d)?", str(drawn.get(kk) or "")) else None)
                               for kk in ("range", "reload", "damage", "ap")}
                    diff = {kk: (battle[kk], panel_n[kk]) for kk in battle
                            if panel_n[kk] is None or battle[kk] is None or abs(float(battle[kk]) - panel_n[kk]) > 0.051}
                    for kk in ("range", "reload"):
                        if e.get(kk) is not None and panel_n.get(kk) is not None and abs(panel_n[kk] - e[kk]) > 0.051:
                            diff[kk + " (the author's number)"] = (e[kk], panel_n[kk])
                    v = "ok" if not diff else "differs"
                    self.row(f"{item} {g} (numbers)", "the projectile row of the weapon the man carries (memory -> the pack's projectiles: effective_range, "
                             "base_reload_time, (damage + ap_damage) x projectile_number x shots_per_volley, ap) = the unit window's drawn numbers"
                             + (f"; the author's range {e.get('range')}, reload {e.get('reload')}" if e.get("range") else "")
                             + ". This proves the row the battle loads, not how the engine uses it",
                             f"weapon {seen[2] if seen else '?'} -> projectile {fact[2] if fact else '?'}: {battle}; the window draws {drawn}; differing {diff or 'none'}",
                             v, f"cp_unit_{g}_window.png")
                    bad = bad or v == "differs"
                else:
                    self.row(f"{item} {g} (numbers)", "the projectile row of the weapon the man carries = the unit window's numbers",
                             f"no projectile row of ours for {seen} (fact {fact})", "not measured", f"men_{LABEL}.txt")
                # behaviour: a seat's counted shots apart at least about the reload; the group's first counted shot within its range
                reload = None
                try:
                    reload = float(str(drawn.get("reload")).replace(",", "."))
                except (TypeError, ValueError):
                    pass
                gaps = sorted(b - a for s in self.c["seats"][g] for a, b in zip(times.get(s, []), times.get(s, [])[1:]))
                if self.fake or not gaps or reload is None:
                    v, m = "not measured", f"intervals {gaps[:12]} (a seat fired at most once?), reload drawn {drawn.get('reload')}"
                else:
                    med = gaps[len(gaps) // 2]
                    v = "ok" if gaps[0] >= 0.9 * reload and med <= 2.5 * reload else "differs"
                    m = f"between a seat's counted shots: shortest {gaps[0]:.1f} s, median {med:.1f} s over {len(gaps)} intervals; reload drawn {reload} s"
                self.row(f"S5.4 {g} (reload in fire)", "no seat fires again sooner than 0.9 x the reload the panel draws; the median interval at most 2.5 x it "
                         "(aiming and turning add to it)", m, v, f"stats_{LABEL}.txt")
                bad = bad or v == "differs"
                near = (first.get(g) or {}).get("near")
                rng = p.get("range")
                if self.fake or near is None or rng is None:
                    v, m = "not measured", f"first counted {first.get(g)}, range drawn {rng}"
                else:
                    v = "ok" if near <= rng * 1.1 + 5 else "differs"
                    m = f"the nearest enemy at the poll of the group's first counted shot {near} m (within 5 s of it); range drawn {rng}"
                self.row(f"S5.4 {g} (range in fire)", "the group's first counted shot is not from beyond the range the panel draws (the poll's distance, "
                         "within 5 s; the barge flies in from 120 m)", m, v, f"stats_{LABEL}.txt")
                bad = bad or v == "differs"
            if e.get("pct") is not None or e.get("start") is not None:
                m = re.search(rf"{g} {k} (\d+)/(\d+) shots", report)
                start = int(m.group(2)) if m else None
                pct = re.search(rf"{g}=(-?\d+)", pct_text)
                pct = int(pct.group(1)) if pct else None
                ok = start == e.get("start") and pct == e.get("pct") and start == p.get("ammo")
                v = "not measured" if self.fake or start is None else ("ok" if ok else "differs")
                self.row(f"{item} {g} (ammunition)", f"the registry's percent {g}={e.get('pct')} (mtb_crew_ammo_pct); the battle's start {e.get('start')} = the "
                         "unit window's number", f"registry «{pct_text}»; battle start {start}; the window «{p.get('ammo_text')}»", v, f"cp_unit_{g}_window.png")
                bad = bad or v == "differs"
        return bad

    def safter_battle(self):
        d = self.data("load", {}, 120)
        c = self.crew()
        barge = self.cz("barge")
        b = getattr(self, "before_battle", {}) or {}
        same = c.get("old") == b.get("old") and c.get("plan") == b.get("plan")
        wounded, has_force = barge.get("wounded"), barge.get("has_force")
        l_ok = self.fake or (wounded is False and has_force is True)
        self.row("L (campaign)", "after the battle Malakai is not wounded, still leads his force; the crew as before; the harpoon's bundle still off",
                 f"wounded {wounded}, force {has_force}, crew {'as before' if same else 'CHANGED'}, harpoon_off {barge.get('harpoon_off')}" + (" [fake]" if self.fake else ""),
                 "ok" if l_ok and same else "differs", "")
        return ("ok" if same and l_ok and c["bridge"]["attached"] else "differs"), (f"screen by {d.get('how')}; bridge {c['bridge']['attached']}; crew "
                                                                                   f"{'as before' if same else 'CHANGED: ' + str(c.get('old'))}; strength {barge.get('strength')}"), {"crew": c}

    def run(self):
        order = [("census", "Lua environment census", self.icensus),
                 ("smoke", "ship_panel's helpers once each, a canary after each", self.ssmoke),
                 ("crew_smoke", "this session's helpers once each", self.screw_smoke),
                 ("load", "the panel's modules by the switch", self.sload),
                 ("configure", "the probe's answers as options", self.sconfigure),
                 ("bridge", "the crew module attached to the screen's model", self.sbridge),
                 ("barge", "the barge's hull ordered by the model (a real order)", self.sbarge),
                 ("turn_barge", "turn end 1: the barge built, Malakai on it", self.sturn_barge),
                 ("closed", "the places before their buildings: locked rows, the hull «ncb» from memory", self.sclosed),
                 ("openers", "the openers stood by script: each place open and empty in the panel, the bays inked, the hull «nb»", self.sopeners),
                 ("hire", "each place's kind by the panel's own card: the gold once, the order waits, the row says it comes", self.shire),
                 ("unit_windows", "each kind's unit window: the ammunition and range the panel promises", self.sunit_windows),
                 ("turn_hire", "turn end 2: the kinds stand, the upkeep once, every seat's row, the hull «h» with the harpoon", self.sturn_hire),
                 ("battle", "ONE battle: every place's seats from memory, its fire (per group and seat), ammunition and range against the panel, the harpoon, "
                  "frames at each place's own shot", self.sbattle),
                 ("after_battle", "the campaign Lua again: the crew as before, Malakai not wounded", self.safter_battle),
                 ("save_final", "saved and read back at the end", self.ssave("at the end"))]
        how = "completed"
        try:
            for no, title, fn in order:
                if no in RISKY and not self.healthy:
                    rec = {"step": no, "title": title, "status": "skipped", "answer": "the game's bindings were not healthy after the previous step"}
                    self.write(rec)
                    self.results[no] = rec
                    continue
                rec = self.item(no, title, fn)
                if no == "smoke" and self.smoke_broken:
                    raise pp.SessionAbort(f"the game's bindings broke during the smoke: {str(rec.get('answer'))[:600]}")
                if no in ("load", "bridge", "crew_smoke") and rec["status"] in ("failed", "timeout"):
                    raise pp.SessionAbort(f"step {no} {rec['status']}: {str(rec.get('answer'))[:800]}")
                if no == "turn_hire" and "turn NOT back" in str(rec.get("answer")):
                    raise pp.SessionAbort("the hire's turn did not come back: no battle on an unknown crew")
        except pp.SessionAbort as e:
            how = f"aborted early: {e}"
            self.write({"step": "abort", "status": "aborted", "answer": str(e)})
            self.s.log("ABORT", e)
        except TimeoutError as e:
            how = f"hard limit: {e}"
        except Exception as e:
            how = f"error: {type(e).__name__}: {e}"
        (self.dir / "crew_places_money.json").write_text(json.dumps(self.money_log, ensure_ascii=False, indent=1), encoding="utf-8")
        return how

    def summary(self, how, analysis=None):
        k = self.kinds
        lines = [f"crew places session {datetime.now():%d.%m.%Y %H:%M}, ended: {how}",
                 f"kind set «{self.c['plan']['set']}»: {k}; stood by script {list(self.c['stand_names'].values())} (openers {self.c['openers']})"]
        if self.gifts:
            lines.append("given by script (points and gold short for an order): " + "; ".join(
                f"{g['step']} {g['key'].removeprefix(PREFIX)}: points {g['before'].get('points')} -> {g['after'].get('points')}, gold {g['before'].get('gold')} -> {g['after'].get('gold')}" for g in self.gifts))
        for no, r in self.results.items():
            lines.append(f"[{no}] {r['status']:<12} {r['title']}: {r['answer']}")
        table = [r for r in self.table if r["item"] != "G"]
        n = self.g_row()
        if self.table and self.table[-1]["item"] == "G":
            table.append(self.table[-1])
        lines.append("")
        lines.append(f"playable map at {n if n is not None else 'not measured'} s")
        frames = {f: v for f, v in ((analysis or {}).get("frames") or {}).items() if not f.startswith("_")}
        if frames and not self.fake:
            lines.append("place frames: " + "; ".join(f"{f}: {v['verdict']}" + (f" ({v['chosen']})" if v.get("chosen") else "") for f, v in frames.items()))
        if getattr(self, "camera_lines", None):
            lines.append("cameras: " + "; ".join(f"{a}: {b}" for a, b in self.camera_lines.items()))
        unproven = [f"{g}:{o}" for g in self.places for o in self.c["options"][g] if o not in ("empty", "none", k.get(g)) and o in self.c["names"][g]
                    and o != "brimstone"]
        lines.append(f"kinds NOT in this run's battle (other kind sets: --option kinds=…): {unproven}")
        lines.append("")
        lines.append("| item | expected | measured | verdict | picture |")
        lines.append("|---|---|---|---|---|")
        for r in table:
            def cell(s):
                return str(s).replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['item']} | {cell(r['expected'])} | {cell(r['measured'])} | {r['verdict']} | {r['picture']} |")
        text = "\n".join(lines)
        (self.dir / "crew_places_summary.txt").write_text(text + "\n", encoding="utf-8")
        self.table = [r for r in self.table if r["item"] != "G"]
        return text


# ---------------------------------------------------------------- the fake game ----------------------------------------------------------------

# --break: the mod broken on purpose in the fake; the dry run must FAIL the step named here, saying the text of BREAK_SAYS
BREAKS = {
    # the crew module's write skips the bomb bays' seats: they stay as the first write left them (the bare hull's mtb_bp_empty), whatever the
    # panel hired: the battle's memory must fail on them (the plan, the mod's own word, still says the kind)
    "place_stock": ("battle", "fake_skip_seats = {ap_bomb_bay_left_front = true, ap_bomb_bay_left_rear = true, ap_bomb_bay_right_front = true, "
                              "ap_bomb_bay_right_rear = true}\n"),
    # the hired gun kind's rows lose their weapon in the pack's tables (battle_entity_stats none, every name kept): the battle's memory must fail on
    # the weapon its men carry
    "no_place_weapon": ("battle", None),
    # the hull's mount row is never rewritten after the first write (the bare hull «ncb» stays): the openers' hull «nb» must fail from memory
    "hull_stuck": ("openers", "fake_hull_stuck = true\n"),
    # stage 5 (with --option kinds=s5r or s5g): the write puts every seat on its row WITHOUT the bonus code while the bonus buildings stand (the
    # battle would fire the unboosted weapon the panel does not show): the S5 code row must fail on the seats from memory
    "s5_unboosted": ("battle", "fake_unboost = true\n"),
}
BREAK_SAYS = {"place_stock": "bombs memory FAILED", "no_place_weapon": "cannons memory FAILED", "hull_stuck": "hull ncb", "s5_unboosted": "S5 seats not boosted"}


# the battle's side of the places (tools/tests/places_fight.lua) against a stub of the battle: an enemy 150 m ahead, the barge's orders recorded,
# the ammunition module's groups firing as the orders bring them (the standoff: the guns and the cupolas, over the enemy: the bombs), the harpoon's
# ability ready until used; P.done must come
PLACES_STUB = r"""
local t, orders, used, enemy_at = 0, {}, false, 150
bm = {time_elapsed_ms = function() return t * 1000 end}
battle_vector = {new = function() local v = {x = 0, y = 0, z = 0}; function v:set_x(a) self.x = a end; function v:set_y(a) self.y = a end; function v:set_z(a) self.z = a end; return v end}
local function pos(x, z) return {get_x = function() return x end, get_y = function() return 0 end, get_z = function() return z end} end
local enemy = {number_of_men_alive = function() return 60 end, position = function() return pos(0, enemy_at) end, type = function() return 'stub_enemy' end}
_G.mtb_crew_enemy = {armies = function() return {count = function() return 1 end, item = function() return {units = function() return {count = function() return 1 end, item = function() return enemy end} end} end} end}
local lord = {position = function() return pos(0, 0) end, can_perform_special_ability = function(_, k) return not used end}
C = {lord_unit = function() return lord end}
local shots = {cannons = 0, bombs = 0, cupolas = 0, malakai = 0}
tww3_mtb_ammo = {read = function() local r = {}; for g, n in pairs(shots) do r[g] = {shots = n} end; return r end, unit_shots = {}}
_G.mtb_crew_uc = {
  goto_location = function(_, p) orders[#orders + 1] = 'goto'; enemy_at = 70 end,
  attack_unit = function() orders[#orders + 1] = 'attack'; shots.bombs = shots.bombs + 1 end,
  perform_special_ability = function() used = true; tww3_mtb_ammo.unit_shots[1] = {t = t + 0.3, seat = 'ap_harpoon', key = 'stub_harpoon_projectile'} end}
function places_stub_step(dt)
  t = t + dt
  local o = _G.mtb_places.order()
  if enemy_at <= 95 then shots.cannons, shots.cupolas, shots.malakai = shots.cannons + 1, shots.cupolas + 1, shots.malakai + 1 end
  return o
end
"""


def harpoon_thrown(state, own_keys=()):
    """places_fight.lua P.harpoon_state's line -> (True | False | None, why): True when a projectile left a man of the lord's unit within 5 s of
    the call and is not a crew group's own shot (src/tww3_mtb_ammo.lua unit_shots); False when none did and the ability's button (when the HUD
    shows one) is as before; None when it cannot say."""
    m = re.search(r"unit projectiles since the call \[([^\]]*)\]", str(state or ""))
    if not m:
        return None, "no answer of P.harpoon_state"
    shots = [s.split(":", 2) for s in m.group(1).split() if s.count(":") >= 2]
    near = [s for s in shots if s[0].endswith("s") and -0.5 <= float(s[0][:-1]) <= 5 and s[2] not in own_keys]
    if near:
        return True, f"a projectile {near[0][2]} left {near[0][1]} {near[0][0]} after the call"
    ui = re.search(r"ui before \{([^}]*)\} now \{([^}]*)\}", str(state))
    if ui and "no component" not in ui.group(1) and ui.group(1) != ui.group(2):
        return None, f"no projectile seen, the ability's button changed: {ui.group(1)} -> {ui.group(2)}"
    if ui and "no component" not in ui.group(1):
        return False, f"no projectile left the unit within 5 s and the ability's button is as before ({ui.group(2)})"
    return None, "no projectile of the unit seen within 5 s (the harpoon may leave from the hull, not a man); the HUD shows no button of the ability"


def places_stub_check():
    """places_fight.lua's setup, order, harpoon and done against PLACES_STUB (py -3.10, lupa). -> (ok, lines)."""
    from lupa import lua51
    rt = lua51.LuaRuntime(unpack_returned_tuples=True)
    lines = []
    try:
        rt.execute(PLACES_STUB)
        lines.append(str(rt.execute((TESTS / "places_fight.lua").read_text(encoding="utf-8"))))
        lines.append(str(rt.execute("return _G.mtb_places.setup('cannons,bombs,cupolas,malakai', 'wh3_dlc25_unit_abilities_spear_of_grungni')")))
        seen = []
        for _ in range(8):
            seen.append(str(rt.execute("return places_stub_step(5)")))
        lines.append("orders " + " | ".join(seen))
        lines.append("before the harpoon: " + str(rt.execute("return _G.mtb_places.done()")))
        lines.append(str(rt.execute("return _G.mtb_places.harpoon(280)")))
        lines.append(str(rt.execute("return _G.mtb_places.harpoon_state()")))
        done = str(rt.execute("return _G.mtb_places.done()"))
        lines.append("done: " + done)
        thrown = harpoon_thrown(lines[-2])
        ok = done == "done" and any(s.startswith("over") for s in seen) and any(s.startswith(("to 70", "holding")) for s in seen) and thrown[0] is True
    except Exception as e:      # a Lua error of the helpers is the check's answer
        lines.append(f"ERROR {e}")
        ok = False
    return ok, lines


def fake_main(config_path, broken=None):
    import game_lua_env as genv
    from lupa import lua51
    use_own()
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    stub_ok, stub_lines = places_stub_check()
    print("places_fight.lua against a stub of the battle:", "ok" if stub_ok else "FAILED")
    for line in stub_lines:
        print("   ", line[:400])
    if not stub_ok:
        return 2
    rt = lua51.LuaRuntime(unpack_returned_tuples=True)
    load = rt.eval("function(s, name) local f, err = loadstring(s, name); return f ~= nil, err end")
    for name, text in (("the sent chunk", ch.ch_lib() + "\nreturn 1"), ("fake game", pp.FAKE_GAME), ("fake campaign", ss.FAKE_CAMPAIGN), ("fake crew", ch.FAKE_CREW),
                       ("places_fight.lua", (TESTS / "places_fight.lua").read_text(encoding="utf-8"))):
        ok, err = load(text, name)
        print(f"syntax {name}: {'ok' if ok else err}")
        if not ok:
            return 2
    rt.execute(pp.FAKE_GAME)
    rt.execute(ss.FAKE_CAMPAIGN)
    rt.execute(ch.FAKE_CREW)
    files = ss.pack_files_now()
    for n in ss.ALL_MODULES:
        rt.globals().fake_files[f"script/campaign/tww3_mtb/{n}.lua"] = files[ss.FOLDER + n + ".lua"].decode("utf-8")
    for key in cfg["crew"]["incidents"]:
        rt.globals().fake_incidents[key] = True
    for key, cost in cfg["crew"]["costs"].items():
        rt.globals().fake_costs[key] = cost
    if broken:
        step, lua = BREAKS[broken]
        if lua:
            rt.execute(lua)
        print(f"fake BROKEN on purpose: {broken} (the step that must fail: {step})")
    removed, lacks = genv.apply(rt)
    print(f"the game's Lua emulated (tools/game_lua_env.py): UTF-8 string.find/sub/len, removed {removed or 'nothing'}")
    conf = rt.execute(files[ss.FOLDER + "tww3_mtb_ship_config.lua"].decode("utf-8"))
    rt.globals().fake_set_levels(conf.levels)
    print("the HUD's panel module, switch:", rt.globals().fake_load_ui(files[ss.CREW_UI].decode("utf-8")))
    print("first tick, the crew module:", rt.globals().fake_load_crew(files[ch.CREW].decode("utf-8")), "| the HUD's panel started:", rt.globals().fake_start_ui())
    tables = pack_tables()
    kinds = cfg["crew"]["plan"]["kinds"]
    if broken == "no_place_weapon":
        prefix = f"mtb_bp_{kinds['cannons']}_cannon_"
        for r in tables["battle_personalities"]:
            if r["key"].startswith(prefix):
                r["battle_entity_stats"] = None
        print(f"BROKEN on purpose: the rows {prefix}* without a weapon")

    def transport(code, wait):
        try:
            return {"ok": True, "result": rt.execute(code)}
        except Exception as e:
            return {"ok": False, "result": str(e)}
    run_dir = OUT / ("fake_run" + (f"_broken_{broken}" if broken else ""))
    shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True)
    session = ss.FakeSession(time.time() + 600)
    session.safe_end_turn = lambda: transport("return fake_end_turn()", 10).get("ok") is True
    s = CrewPlacesSession(cfg, transport, session, run_dir, fake=True, tables=tables)
    s.fake_variants = {key: f[0] for key, f in s.facts.items()}
    s.fake_weapons = {key: f[1] for key, f in s.facts.items()}
    how = s.run()
    log = rt.globals().fake_log
    (run_dir / "tww3_mtb_log.txt").write_text("\n".join(str(log[i]) for i in range(1, len(log) + 1)) + "\n", encoding="utf-8")
    print(s.summary(how, None))
    bad = [no for no, r in s.results.items() if r["status"] in ("failed", "timeout")]
    differs = [no for no, r in s.results.items() if r["status"] == "differs"]
    print("fake run:", how, "| steps failed:", bad or "none", "| differ:", differs or "none", "| folder", run_dir)
    if broken:
        step = BREAKS[broken][0]
        rec = s.results.get(step, {})
        says = BREAK_SAYS[broken] in str(rec.get("answer"))
        caught = rec.get("status") == "failed" and says
        print(f"broken {broken}: " + (f"the dry run FAILS as it must: step {step} failed, it says «{BREAK_SAYS[broken]}»" if caught else
                                      f"NOT CAUGHT: step {step} is {rec.get('status')} (says «{BREAK_SAYS[broken]}»: {says}): the dry run would pass a broken mod"))
        return 1 if caught else 0
    return 1 if bad or differs or how != "completed" else 0


# ---------------------------------------------------------------- the launch ----------------------------------------------------------------

def plan_text(args, cfg, limit):
    k = cfg["crew"]["plan"]["kinds"]
    names = cfg["crew"]["names"]
    res = "1280x720" if args.small else "1920x1080"
    return "\n".join([
        "launch plan:",
        f"  1. tools/run_game.py (as crew_hire): lock {sg.LOCK} = «mtb, начало HH:MM»; packs from {PACK} (the switch on); our mod list; used_mods.txt",
        f"     only read; low graphics, windowed {res}, Normal difficulty, RTX checked; no focus, under other windows; the user's folders put back.",
        "  2. main menu -> new campaign wh3_dlc25_dwf_malakai, peace with everyone, events accepted.",
        pp.skip_intro_plan(getattr(args, "skip_intro", True)),
        "  3. census, smoke, this session's helpers; the screen by the switch; the bridge attached (else ABORT); the hull II ordered (points and gold",
        "     by script when short); turn end 1;",
        "     closed: each place's row on the panel locked (the padlock, «Откроет «…»»), the hull's mount row from memory «ncb»;",
        f"     openers BY SCRIPT on the idle force: {list(cfg['crew']['stand_names'].values())} (tier gates and points would take a dozen turns);",
        "     open: no padlock, «<nobody>» line, the bays inked, the hull «nb»;",
        "     hire by the panel's own cards: " + ", ".join(f"{g} «{names[g][o]}»" for g, o in k.items()) + " (gold once, orders wait, the rows say they come);",
        "     the unit windows: the ammunition and range drawn; turn end 2: the kinds stand, the upkeep once, every seat's row, the hull «h»;",
        "     ONE battle: the enemy held still and unkillable; the barge at a 70 m standoff (guns, cupolas, the rail), over the enemy for the bombs, the",
        "     harpoon by the controller once the crew fired (280 m); until every wanted group counted a shot and the harpoon is out (+12 s, at most",
        f"     {FIGHT_LIMIT} s); memory: every seat's row/variant/weapon; fire per group and seat; the battle's ammunition and range against the",
        "     panel's; frames: hull overviews, each watched seat at its own shot (a burst of three at a tenth of the speed), the harpoon's throw;",
        "     after the battle: the crew as before, Malakai not wounded; save.",
        "  4. STOP -> run_game.py closes only the game it started, waits until tasklist has no Warhammer3.exe, removes the lock; the analysis.",
        f"  hard limit {limit} s (~{limit // 60} min); expected 13-17 min (two turn ends, one battle of 6-8 min).",
    ])


def run(args):
    use_own()
    built = ch.build_pack(False)
    print(f"session pack {PACK}: {built['campaign']} {built['bytes']} bytes, {built['files']} files; switch on; the screen's modules from src/ "
          f"(differing from build/campaign/pack): {built['replaced_from_src'] or 'none'}")
    cfg = make_config(args.kinds)
    print(f"config {CONFIG}: kinds {cfg['crew']['plan']['kinds']}; stands {list(cfg['crew']['stand_names'].values())}; openers {cfg['crew']['openers']}")
    print("checks before a launch (CLAUDE.md):")
    sg.human_flag_ours(getattr(args, "human_flag_ours", False))
    rows = ch.checks()
    for what, ok, blocking, detail in rows:
        print(f"  [{'ok' if ok else ('STOP' if blocking else 'note')}] {what}: {detail}")
    blockers = [r for r in rows if r[2] and not r[1]]
    stash_blocked = [r for r in blockers if r[0].startswith("data/") and "author's" in r[0]]
    other = [r for r in blockers if r not in stash_blocked]
    broken = getattr(args, "broken", None)
    fake = subprocess.run(["py", "-3.10", str(Path(__file__).resolve()), "_fake", str(CONFIG)] + (["--break", broken] if broken else []),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("the session against the fake game (py -3.10, lupa, the game's emulated Lua, the real crew module and HUD panel):")
    print("\n".join("  " + l for l in (fake.stdout + fake.stderr).strip().splitlines()[-70:]))
    print(plan_text(args, cfg, args.limit))
    skip_ok, skip_lines = pp.skip_intro_check()
    print("skip_intro.lua against a stub of the game's Esc stack:", "ok" if skip_ok else "FAILED")
    if broken:
        print(f"dry run with the mod broken on purpose ({broken}):", "FAILED, as it must" if fake.returncode != 0 else "PASSED: the session did not catch the break")
        return 1 if fake.returncode != 0 else 0
    if args.dry_run:
        print("\n".join(sg.describe()))
        state = "would launch" if not blockers else ("would STOP: " + "; ".join(r[0] for r in blockers))
        if stash_blocked and not other:
            state += " (with --stash-user-pack and the author's yes it would launch)"
        print("dry run:", state, "| fake game:", "ok" if fake.returncode == 0 else f"FAILED ({fake.returncode})", "| skip_intro:", "ok" if skip_ok else "FAILED")
        return 0 if fake.returncode == 0 and skip_ok else 1
    if fake.returncode != 0 or (args.skip_intro and not skip_ok):
        print("not launching: the session failed against the fake game" if fake.returncode != 0 else "not launching: skip_intro.lua failed its check")
        return 1
    if other or (stash_blocked and not args.stash_user_pack):
        print("not launching:", "; ".join(r[0] for r in blockers))
        return 3
    return launch(args, cfg, args.limit)


def launch(args, cfg, limit):
    import crew_cycle as cc
    import rc
    rg = cc.rg
    stashed, mt = None, None
    if args.stash_user_pack:
        import modular_test as mt
        if not mt.restore_user_pack(print):
            print("not launching: an earlier stash could not go back, see", mt.STASH)
            return 3
    started = time.time()
    session = cc.Session(LABEL, started + limit)
    session.skip_intro = args.skip_intro
    session.current = {}
    movies = ch.boot_movies()
    cmd = [sys.executable, str(Path(__file__).resolve()), "_session", "--label", LABEL, "--timeout", str(limit + 120)] + (["--human-flag-ours"] if args.human_flag_ours else []) + [
           "--packs", "harness", "campaign", "--user-mods", "memreader_plus.pack"]
    if not args.small:
        cmd += ["--set", "x_res=1920", "y_res=1080"]
    OUT.mkdir(parents=True, exist_ok=True)
    proc, how, s = None, "not started", None
    try:
        if args.stash_user_pack:
            stashed = mt.stash_user_pack(print)
        proc = subprocess.Popen(cmd, stdout=(OUT / "session.log").open("w", encoding="utf-8"), stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        end = time.time() + 60
        while not rg.STATE.exists():
            if proc.poll() is not None or time.time() > end:
                raise RuntimeError(f"the session did not start, see {OUT / 'session.log'}")
            time.sleep(1)
        session.dir = Path(rc.state()["run"])
        (OUT / "last_run.txt").write_text(str(session.dir), encoding="utf-8")
        shutil.copy2(CONFIG, session.dir / "crew_places_config.json")
        session.log("run", session.dir)
        session.launch_started = rc.state().get("started")
        session.mark("launch (run_game.py)")
        session.new_campaign(pp.FACTION_KEY)
        session.shot("cp_map")
        session.log("peace", session.prog("return P.peace()")["result"])
        accept = ('local n = 0; for _ = 1, 4 do local e = mtb.find("events", true); local b = e and mtb.find("button_accept", true, e); '
                  'if b then b:SimulateLClick(); n = n + 1 end end; return n')
        for _ in range(2):
            session.log("events", session.plain(accept, 10)["result"])
            time.sleep(2)
        session.log("blockers", session.script("dismiss_blockers.lua")["result"])
        s = CrewPlacesSession(cfg, rc.send, session, session.dir)
        how = s.run()
    except Exception as e:      # the game must be closed in every case
        how = f"error before or between steps: {type(e).__name__}: {e}"
        session.log("ERROR", how)
    finally:
        session.mark("stop asked")
        if proc is not None and proc.poll() is None:
            rg.STOP.write_text("stop")
        if proc is not None:
            try:
                proc.wait(240)
            except subprocess.TimeoutExpired:
                session.log("run_game.py did not end in 240 s: it keeps the lock while a game is in tasklist")
        gone = not cc.rg.rb.game_running()
        session.mark("game gone" if gone else "a game is still in tasklist")
        session.finish_timeline(f"skip_intro {'on' if session.skip_intro else 'off'}; boot movies {movies}")
        status = {}
        if session.dir and (session.dir / "status.json").exists():
            status = json.loads((session.dir / "status.json").read_text(encoding="utf-8"))
        restored = mt.restore_user_pack(print) if stashed else None
        final = {"step": "end", "finished": True, "how": how, "seconds": round(time.time() - started), "game_gone": gone,
                 "lock_removed": not sg.OUR_LOCK.match(sg.read_lock() or ""), "run_game": status, "user_pack_restored": restored}
        analysis = None
        if session.dir:
            try:
                subprocess.run(["py", "-3.10", str(Path(__file__).resolve()), "_analyse", str(session.dir)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300)
                path = session.dir / "analysis.json"
                analysis = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            except Exception as e:
                analysis = {"error": f"{type(e).__name__}: {e}"}
        if s:
            s.write(final)
            print(s.summary(how, analysis))
        elif session.dir:
            with (session.dir / "crew_places.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(final, ensure_ascii=False) + "\n")
        print("finished:", json.dumps(final, ensure_ascii=False))
    return 0 if how == "completed" and gone else 1


def session_main(argv):
    """tools/run_game.py over this session's pack folder (as crew_hire's: docker containers do not stop a campaign run)."""
    import run_game as rg
    rb = rg.rb
    busy = rb.busy_reasons
    rb.busy_reasons = lambda: [r for r in busy() if r != "docker containers are running"]
    rg.PACK_DIR = PACK
    return rg.main(argv)


def main(argv=None):
    import argparse
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "_session":
        return session_main(argv[1:])
    if argv and argv[0] == "_fake":
        broken = argv[argv.index("--break") + 1] if "--break" in argv else None
        rest = [a for a in argv[1:] if a not in ("--break", broken)]
        if broken and broken not in BREAKS:
            raise SystemExit(f"--break {broken}: one of {sorted(BREAKS)}")
        return fake_main(rest[0] if rest else CONFIG, broken)
    if argv and argv[0] == "_analyse":
        out = ch.analyse(argv[1], LABEL, PLACE_FRAMES)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--small", action="store_true")
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    ap.add_argument("--stash-user-pack", action="store_true")
    ap.add_argument("--human-flag-ours", action="store_true")
    ap.add_argument("--option", action="append", default=[], metavar="skip_intro=0|1 | kinds=a|b|c|d|e")
    ap.add_argument("--break", dest="broken", choices=sorted(BREAKS), default=None)
    args = ap.parse_args(argv)
    if args.broken:
        args.dry_run = True
    args.kinds, rest = "a", []
    for item in args.option:
        name, _, value = item.partition("=")
        if name.strip() == "kinds":
            args.kinds = value.strip()
            kind_set(args.kinds)
        else:
            rest.append(item)
    args.skip_intro = pp.skip_intro_args(rest)
    return run(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
