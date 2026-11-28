"""Session «crew_hire»: the new panel's hire drives the old mod's crew mechanics in the real game (docs/design/port-to-game.md 8.6). ONE unattended
game, five turn ends, ONE battle: buildings by real orders, a kind hired through the panel's own handlers, the order changed within the turn, the turn
start puts it in, the seats read back through the old module and in the battle, the gold and the upkeep taken once, Malakai at the rail of his side,
then the opening building demolished and the crew gone from the seats and the panel.

  py -3.14 tools/crew_cycle.py session crew_hire --dry-run     everything but the game: the session pack, the checks of CLAUDE.md, every step
                                                               against the fake game with the REAL packed crew module (py -3.10, lupa, the game's
                                                               emulated Lua), the plan
  py -3.14 tools/crew_cycle.py session crew_hire               the run (only with the author's permission, CLAUDE.md «Общая игра»)
      --small, --limit N, --stash-user-pack                    as the session ship_panel

The panel is on FOR THE SESSION ONLY: build/crew_hire/pack/tww3_mtb_campaign.pack is build/campaign/pack's with tww3_mtb_crew_ui.lua's switch true
and the panel's modules from src/ (tools/tests/ship_session.py session_files). The machinery is ship_panel's and the probe's: the launch, the lock,
the stash, the shutdown (tools/run_game.py, tools/shared_game.py), the smoke, the isolation of every step, the early abort; the battle is
tools/crew_cycle.py's (Session.battle: the men of the battle read from memory, the seats checked, the ammunition's report).
Answers: <run>/crew_hire.jsonl (a line per step), crew_hire_summary.txt, ch_*.png, men_crew_hire.txt, stats_crew_hire.txt; build/crew_hire/last_run.txt.
Since run 20261115-065150 (its «ok» rested on names and the mod's own words): every verdict rests on a fact read from the game (its components' texts,
tooltips and visibility, the treasury, the men in battle memory) and the summary ends with the table A-G (docs/tools-and-work-plan.md, crew_hire):
A Malakai and the helm from memory + close frames, B the panel against the game's moments, C the turn's report, D the demolish refund, E the panel's
ammunition against the battle's, F the drawn wording and its glyphs, G the start's speed. --break swap_models|panel_stays|event_stays|stale_blocker:
the dry run must fail (event_stays: «moment» says it could not dismiss the message and the later steps say «precondition failed»; stale_blocker:
«moment» says «MOD: stale blocker»). Since run 20261115-091818: the game's messages are answered only by a component visible from the root (the
panel holds several hidden button_accept / choice_button; the first by name is hidden), ONE incident is fired, each step after «moment»
establishes its own precondition, the seats' close frames are placed from the men's positions with candidates and a check for the rigging.
Since commit 9b344ba (27.11.2026): H Malakai fires his own rifle (memory: his man's weapon; the ammunition module's own part; the fight waits for
his first shot); B.2 is the dilemma only, the plain message is S4.4 (the panel opens over it and hides it), B.3 became S4.5 (the panel stays, the
message hidden); stage 4 S4.1-S4.3, S4.6, S4.8 (simulated) and the bindings' canary (docs/design/port-to-game.md 9.3). More breaks:
no_rail_weapon (battle: H from memory), tab_back (tab: the stock horde tab comes back). --human-flag-ours: launch with the neighbour's
state/HUMAN_PLAYING present (tools/shared_game.py).
Since run 20261127-215653 (his man carried his rifle, 0 shots; the crossbows beside him 38): the rail probe (PROBE, --option rail_probe=0 off).
Since run 20261127-225138 (every man with his rifle on the lower deck stood with it docked): his seat carries the shipped candidate (his bullet at
145), the probe the alternative (his own row at 160, ap_crew_left_3) and the diagnostic (his on-foot rifle at 180 on a crossbowman,
ap_crew_left_2), each seat's firing frames at ITS OWN counted shot in a burst; a frame without detail (fog) is «empty»; a large incident is
answered by its footer's button_ok / text_button; the fake fires the game's events-panel events.
Since run 20261128-000326 (16 counted shots, his body in the crew table's stand pose, never aiming): his seat carries the shipped volley of 1 at
his on-foot 180; the probe is on the RIGHT side only, one difference per seat (PROBE_TAGS: b his body with the crossbow, g a crossbowman with his
on-foot rifle, bg his body with it and the hero flag off, bt his body with the thunderers' rifle; the right control on the upper deck), the barge
keeps the enemy abeam on the right at 90 m (C.order_side, counted per poll); each seat's two frames (deck_aft, far_out) at its own counted shot;
the table seat -> variant -> weapon -> shots -> frames in the summary and probe_table.json; the cause (probe_verdict) once probe_look.json holds
the eye's «aim» / «stand» per seat.
Since run 20261128-004857 (his own row, hero flag ON, volley 1, stood with empty fists on the rail; his body with his on-foot rifle and bullet,
volley 3, flag OFF, aimed on ap_crew_right_3; the volley and the body refuted): the mod ships that aiming configuration on his rail rows (his on-foot
rifle copy with his on-foot bullet, the flag off: data/crew_options.json malakai_at_rail._hero). The probe now separates the flag from the seat
with ONE probe seat: his own seat ap_crew_right_1 the new shipped row; ap_crew_right_3 «h» the OLD row, the flag ON with the new weapon (the
flag its only difference from his seat's row); the right control a plain crossbowman on the same lower deck (ap_crew_right_2); no other Malakai
body. Each frame of a seat's shot after a settle of SHOT_SETTLE s (the first frame often caught the camera still moving), judged from _burst2 /
_burst3. Since the same run: the lord's state is read at deployment AND after the fight (L: tools/tests/battle_read.lua: the unit alive,
commanding, a character, its HP, its abilities against the run with the flag, LORD_BASELINE), Malakai's wounds and his force after the battle
(the campaign), and two frames of the barge's centre (centre_high, centre_side: the unit's own man, «vector 180» of men_crew_hire.txt, at the
unit's origin) for the upright bare-chested Malakai seen there.
Since run 20261128-013250 (he aims and fires at the rail): the rail probe is OFF by default (--option rail_probe=1 puts it back), the battle has ONE
Malakai body and attacks; his frames at his own shot (judged from _burst2 / _burst3); the hull's mount row read from memory before the battle
against the places (row «Hull», frames front / below). The panel's other places: tools/tests/crew_places_session.py (session crew_places).
"""
import argparse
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

OUT = REPO / "build" / "crew_hire"
PACK = OUT / "pack"
CONFIG = OUT / "config.json"
LUA_FILE = TESTS / "crew_hire_session.lua"
SEP = chr(92)
CREW = f"script{SEP}campaign{SEP}mod{SEP}tww3_mtb_crew.lua"
DEFAULT_LIMIT = 3600
PREFIX = pp.PREFIX
OWNED = ["rifles", "cannons", "bombs", "cupolas", "harpoon"]
# the buildings, by the names of the author's tree (build/tree/ship_config.json): the barge and the beer hall (pirates) by real orders (their
# completions are the game's events); the dummies (crossbows and the riflemen's boost: they need «Склад оружия» first) and the gun ports (the bay:
# tier IV and two workshops) stood by script on the idle force BEFORE any construction is in a slot (port-to-game.md 3.4: a script's add lands in a
# slot under construction otherwise); the kind hired, the one ordered instead, the side Malakai is moved to, the building demolished for the loss
PLAN = {"barge": "Прочный корпус", "orders": ["Пивной чертог"], "stands": ["Манекен для учебной стрельбы", "Орудийные порты"], "hire": ("rifles", "quarrellers"),
        "other": ("rifles", "pirates"), "side": "right", "demolish": "Манекен для учебной стрельбы"}
STAND_TOO = ("mtb_cargo_hold_3",)      # stood by script with the openers, by key (F, E: the ammunition bonus)
TURN = ss.END_TURN_LIMIT + 120
ss.BUDGET.update({"bridge": 60, "barge": 90, "turn_barge": TURN, "openers": 150, "turn_openers": TURN, "hire": 90, "changes": 120, "side": 60,
                  "turn_hire": TURN, "battle": 1000, "after_battle": 150, "demolish": 120, "turn_lose": TURN + 60, "lost": 90, "crew_smoke": 60,
                  "unit_window": 90, "moment": 150, "incident": 90, "refund_two": 90, "turn_refund2": TURN, "dilemma": 90, "tab": 60, "tab_selected": 45,
                  "tab_turns": 60, "fixed": 60, "recruit": 60})
# stock incidents for the game's moment by script: in the game's data they have no payload and no option rows (db.pack incidents_tables minus
# cdir_events_incident_payloads_tables and cdir_events_incident_option_junctions_tables, 15.11): a message, nothing changes
INCIDENTS = ["wh3_main_incident_rifts_close_soon", "wh3_main_incident_rifts_close_imminent", "wh3_main_ie_incident_endgame_grudge_too_far_early_warning"]
# the stock HUD buttons whose stock full-screen panels the session opens over the game's event message (B.2, a fact for the author: are the game's
# own panels held back by a plain message?), by the game's own paths (wh3_prologue_kislev_expedition_interventions.lua), closed again by
# CampaignUI.ClosePanel (as the game's scripts close objectives_screen); diplomacy is left out (the mod's blocker counts it a modal panel)
STOCK_PANELS = [("technology", ["hud_campaign", "faction_buttons_docker", "button_technology"], "technology_panel"),
                ("missions", ["hud_campaign", "faction_buttons_docker", "button_group_management", "button_missions"], "objectives_screen")]
RISKY = {"battle": "ONE real battle (tools/crew_cycle.py Session.battle): the campaign Lua restarts after it",
         "turn_barge": "a turn end by script", "turn_openers": "a turn end by script", "turn_hire": "a turn end by script (the new turn's moments left up)",
         "turn_lose": "a turn end by script", "turn_refund2": "a turn end by script", "moment": "a stock incident by script when no moment came",
         "incident": "a stock incident by script", "dilemma": "a dilemma by script (its choices change nothing)",
         "tab_selected": "the stock horde tab clicked open (run 20261104-191037: hiding it while open broke the bindings; the watch selects the army's tab first)",
         "recruit": "a unit recruited through the game's own window"}


def ch_lib():
    mine = LUA_FILE.read_text(encoding="utf-8").rsplit("return 'ready'", 1)[0]
    return ss.ss_lib() + "\n;(function()\n" + mine + "\nend)()\n"


# ---------------------------------------------------------------- the session's pack and config ----------------------------------------------------------------

# rail_probe (on by default for this session, --option rail_probe=0 off). Run 20261128-004857 (the decisive probe on the right side, the barge
# keeping the enemy abeam on the right): his own row mtb_bp_malakai_rail_right (his body, volley 1, hero flag ON) STOOD with empty fists on the
# rail at its own shots; his body with his on-foot rifle and bullet (volley 3) and the flag OFF (bg, ap_crew_right_3) AIMED, his body with the
# thunderers' rifle (volley 1, flag off, bt) aimed, his body with the crossbow (b) aimed: neither the volley nor the body. His standing row and the
# aiming bg row differed only in the flag and the weapon (the stats only in the weapon, the weapon only in the bullet, the bullet only in its
# volley); the seat right_1 against right_3 is the other unknown. The mod now ships bg's configuration (data/crew_options.json malakai_at_rail
# _hero, weapon._copy). This probe: his own seat carries the new shipped row; ONE probe seat on the same lower deck carries the OLD row (his body,
# the flag ON) with the NEW weapon, so the flag is its only difference from his seat's row; the controls are plain crossbowmen; no other body of his.
PROBE = {"ap_crew_right_3": "h"}
# body: his rail variant instead of the crossbowman's; gun: «ship» = his shipped rail stats (his on-foot rifle copy, his on-foot bullet: volley 3,
# 180); hero: the row's autonomous_rider_hero (the hired kind's rows carry it off)
PROBE_TAGS = {"h": {"body": True, "gun": "ship", "hero": True,
                    "about": "the OLD row: his body, the hero flag ON, the new shipped rifle (his on-foot bullet, volley 3 at 180) (lower deck)"}}
SHIP_ABOUT = "his shipped row: his body, his on-foot rifle copy with his on-foot bullet (volley 3 at 180), the hero flag OFF"
# the right side's control (a plain crossbowman on the same lower deck, between his seat and the probe's) and the left's (the enemy is kept on the
# right: the left ones show only that the side was out)
PROBE_CONTROLS = ["ap_crew_right_2", "ap_crew_left_0", "ap_crew_left_2", "ap_crew_left_3"]
PROBE_FILE = f"db{SEP}battle_personalities_tables{SEP}!tww3_mtb_rail_probe"
PROBE_TABLES = ("projectiles", "missile_weapons", "battle_entity_stats")
AMMO_LUA = f"script{SEP}battle{SEP}mod{SEP}tww3_mtb_ammo.lua"
# his group's start in the probe battle: two men share it (his seat and h), none may run dry inside the fight (his own 90 is checked by the
# default session)
PROBE_AMMO = 600
# the barge keeps the nearest enemy on this side of it at this distance (tools/tests/crew_lib.lua C.order_side), inside every probe gun's range
ORDER_SIDE = {"side": "right", "dist": 90}
# the frames of each seat at its own shot (tools/crew_cycle.py Session.battle shot_frames): from the deck behind him (deck_aft) and from far out
# (far_out), the two cameras that showed him in runs 20261128-000326 and -004857; his own seat also the aft_tent frame
SHOT_FRAMES = {"ap_crew_right_1": ["mal_right_from_deck", "mal_right_from_right", "mal_right"],
               **{seat: [f"probe_{tag}_from_deck", f"probe_{tag}_from_right"] for seat, tag in PROBE.items()},
               PROBE_CONTROLS[0]: ["probe_ctl_from_deck", "probe_ctl_from_right"]}
# the wait after a firing frame's camera moves, before its first picture (run 20261128-004857: the first of a burst often showed the camera still
# moving; the battle runs at a tenth meanwhile); the look is judged from _burst2 / _burst3
SHOT_SETTLE = 1.2
# L: the lord's unit at deployment in run 20261128-004857 (his rail row with the hero flag ON; <run>/read_crew_hire.txt, tools/tests/battle_read.lua):
# without any hero flag on his rail rows these must stay (data/crew_options.json malakai_at_rail._hero)
LORD_BASELINE = {"type": "mtb_dwf_cha_malakai_thunderbarge", "commanding": "true", "general_is_lord": "true", "cco_is_character": "true",
                 "cco_is_general": "true", "category": "Лорд", "class": "com", "men0": "29", "hpmax": "12580",
                 "active": "wh3_dlc25_lord_abilities_deranged_munitions,wh3_dlc25_unit_abilities_thunderburner",
                 "passive": "wh_main_lord_passive_deathblow,wh3_main_unit_passive_single_entity"}
# the overview cameras at the barge's centre (data/crew_cycle.json cameras): where the unit's own man stands (men_crew_hire.txt «vector 180»)
CENTRE_SHOTS = ["centre_high", "centre_side"]
# the hull's look (the mount row: the harpoon, patches over the gun ports and the bomb niches) at deployment: the bow from ahead (the gun ports, the
# harpoon) and the keel from below (the bomb niches); data/crew_cycle.json cameras «front», «below»
HULL_SHOTS = ["front", "below"]


def probe_option(items):
    """--option rail_probe=0|1 (default 0 since run 20261128-013250: the probe has done its job, the default battle has ONE Malakai body) out of
    the list; the rest for the other options."""
    on, rest = False, []
    for item in items:
        name, _, value = item.partition("=")
        if name.strip() == "rail_probe":
            if value.strip() not in ("0", "1"):
                raise SystemExit("--option rail_probe=0|1")
            on = value.strip() == "1"
        else:
            rest.append(item)
    return on, rest


PROBE_GUNS = ()     # the probe's own weapons (PROBE_TAGS gun other than «ship»), each <his weapon key>_<gun>; none since run 20261128-004857


def boost_suffix(b):
    """The tail of a seat row's key for a group's boost as the crew module names it (I.crew boost): the bonus code since stage 5 ('a105_r105_t95'
    -> '_a105_r105_t95', '' -> ''), the level before it (1 -> '_b1', 0 -> '')."""
    if isinstance(b, str):
        return f"_{b}" if b else ""
    return f"_b{b}" if b else ""


BOOST_TAIL = r"(_b\d+|(_[a-z]\d+)+)"     # a seat row's boost tail, either naming


def probe_hired_rows(pers, seat):
    """The hired kind's rows of one seat in the pack (mtb_bp_<kind>_crew_<seat> and its boost rows: _b<n>, or the bonus codes since stage 5)."""
    base = f"mtb_bp_{PLAN['hire'][1]}_{seat.removeprefix('ap_')}"
    return [r for r in pers if r["key"] == base or re.fullmatch(re.escape(base) + BOOST_TAIL, r["key"])]


def probe_tables(files):
    """The probe's rows (py -3.10 safe): {table: rows} for the session pack's own table files, from the pack's rows, and the layouts. Rows: each
    probe seat's hired rows (every boost level) with PROBE_TAGS' body (his rail variant), gun («ship»: his shipped rail stats, the same weapon his own
    seat fires) and hero flag. Keys: tools/seat_models.py probe_key(tag, row). Tables without rows are left out by build_pack."""
    import seat_models
    layouts = json.loads((REPO / "data" / "db_layouts.json").read_text(encoding="utf-8")) | json.loads((REPO / "data" / "weapon_layouts.json").read_text(encoding="utf-8"))
    t = seat_models.pack_tables(files, layouts, ("battle_personalities",) + PROBE_TABLES)
    spec = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))["malakai_at_rail"]
    gun = spec["weapon"]
    if gun["stats"] not in {r["key"] for r in t.get("battle_entity_stats", [])}:
        raise SystemExit(f"rail_probe: no {gun['stats']} in the pack")
    pers = t.get("battle_personalities", [])
    ship = next((r for r in pers if r["key"] == "mtb_bp_malakai_rail_right"), None)
    if not ship or ship.get("autonomous_rider_hero"):
        raise SystemExit("rail_probe: the pack's mtb_bp_malakai_rail_right is missing or carries the hero flag: py -3.14 tools/build.py")
    out = {table: [] for table in ("battle_personalities",) + PROBE_TABLES}
    for seat, tag in PROBE.items():
        how = PROBE_TAGS[tag]
        for r in probe_hired_rows(pers, seat):
            new = dict(r, key=seat_models.probe_key(tag, r["key"]))
            if how["body"]:
                new["variant"] = spec["rail_variant"]
            if how["gun"] == "ship":
                new["battle_entity_stats"] = gun["stats"]
            elif how["gun"]:
                new["battle_entity_stats"] = f"{gun['stats']}_{how['gun']}"
            if "hero" in how:
                new["autonomous_rider_hero"] = how["hero"]
            out["battle_personalities"].append(new)
    return out, layouts


def probe_ammo(text):
    """The session pack's ammunition module: his group counts the probe's own guns too (PROBE_GUNS; none now: the probe seat fires his shipped
    weapon, counted in his group on the seats the session names, src/tww3_mtb_ammo.lua mtb_ammo_probe_seats)."""
    gun = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))["malakai_at_rail"]["weapon"]
    m = re.search(r'(\["malakai"\] = \{\["options"\] = \{\["rail"\] = \{[^{]*\["rows"\] = \{\{\["key"\] = "' + gun["key"] + r'", \["per_shot"\] = 1, \["secondary"\] = (true|false)\})', text)
    if not m:
        raise SystemExit("rail_probe: his group's rows not found in the packed tww3_mtb_ammo.lua")
    extra = "".join(f', {{["key"] = "{gun["key"]}_{name}", ["per_shot"] = 1, ["secondary"] = {m.group(2)}}}' for name in PROBE_GUNS)
    return text[:m.end()] + extra + text[m.end():]


def build_pack(probe=True):
    """build/crew_hire/pack: ship_panel's session pack (the switch on, the screen's modules from src/) with the crew module as built; the crew module
    of build/campaign/pack must be the one of src/ (its data is generated: py -3.14 tools/build.py). probe: the rail probe's rows (PROBE) in a table
    file of their own."""
    import pfh5
    import dbtable
    files, deps, manifest, replaced = ss.session_files()
    probe_count = 0
    if probe:
        tables, layouts = probe_tables(files)
        have = {seat for seat, tag in PROBE.items() if any(r["key"].startswith(f"mtb_bp_p{tag}_") and seat.removeprefix("ap_") in r["key"]
                                                            for r in tables["battle_personalities"])}
        if have != set(PROBE):
            raise SystemExit(f"rail_probe: no rows of {PLAN['hire'][1]} in the pack for the probe's seats {sorted(set(PROBE) - have)}")
        for table, rows in tables.items():
            if not rows:
                continue
            name = PROBE_FILE if table == "battle_personalities" else f"db{SEP}{table}_tables{SEP}!tww3_mtb_rail_probe"
            lay = layouts[table]
            files[name] = dbtable.encode(rows, [tuple(f) for f in lay["fields"]], lay["version"], table)
        files[AMMO_LUA] = probe_ammo(files[AMMO_LUA].decode("utf-8")).encode("utf-8")
        probe_count = len(tables["battle_personalities"])
    packed = files[CREW].decode("utf-8")
    src = (REPO / "src" / "tww3_mtb_crew.lua").read_text(encoding="utf-8")
    head, _, tail = src.partition("local CONFIG = {} --@CONFIG@")
    if not packed.startswith(head) or not packed.endswith(tail):
        raise SystemExit("the packed tww3_mtb_crew.lua is not src/'s: py -3.14 tools/build.py")
    remote = (REPO / "src" / "tww3_mtb_remote.lua").read_bytes()
    harness = {f"script{SEP}{m}{SEP}mod{SEP}tww3_mtb_remote.lua": remote for m in ("frontend", "campaign", "battle")}
    PACK.mkdir(parents=True, exist_ok=True)
    names = manifest["packs"]
    (PACK / names["harness"]).write_bytes(pfh5.pack_files(harness))
    blob = pfh5.pack_files(files, deps)
    back, _ = pfh5.read_pack(blob)
    if ss.SWITCH_ON not in back[ss.CREW_UI].decode("utf-8"):
        raise SystemExit("the session pack does not read back with the switch on")
    (PACK / names["campaign"]).write_bytes(blob)
    (PACK / "manifest.json").write_text(json.dumps({"packs": names}, indent=1), encoding="utf-8")
    return {"campaign": names["campaign"], "bytes": len(blob), "files": len(files), "replaced_from_src": replaced, "probe_rows": probe_count}


def use_own_pack():
    """ship_panel's helpers read this session's pack and config (in this process only)."""
    ss.PACK, ss.CONFIG, ss.OUT = PACK, CONFIG, OUT


def make_config(probe=True):
    use_own_pack()
    cfg = ss.make_config(dict(ss.OPTIONS))
    conf = json.loads((REPO / "build" / "tree" / "ship_config.json").read_text(encoding="utf-8"))
    by_name = {r["name"]: r for r in conf["levels"]}
    keys = {"barge": by_name[PLAN["barge"]]["key"], "orders": [by_name[n]["key"] for n in PLAN["orders"]], "stands": [by_name[n]["key"] for n in PLAN["stands"]],
            "demolish": by_name[PLAN["demolish"]]["key"]}
    # F, E: the cargo hold III stood with the openers: its ammunition x2 for every crew (the battle applies it) gives the crossbows' unit window
    # its bonus line «… с N до M» and the battle the ammunition the panel promises (run 20261115-065150 had neither)
    keys["stands"] += [r["key"] for r in conf["levels"] if r["key"].endswith(STAND_TOO)]
    options = {g["key"]: {o["key"]: {"hire": o["hire"], "upkeep": o["upkeep"], "ammo": o.get("ammo")} for o in g["options"]} for g in conf["groups"]}
    crew = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))
    dem = by_name[PLAN["demolish"]]
    level2 = next(r for r in conf["levels"] if r["chain"] == dem["chain"] and r["level"] == dem["level"] + 1)
    keys["level2"] = level2["key"]
    names = {g["key"]: {o["key"]: o.get("name") for o in g["options"]} for g in conf["groups"]}
    costs = {r["key"]: r["cost"] for r in conf["levels"]}
    cfg["crew"] = {"plan": PLAN, "keys": keys, "options": options, "names": names, "costs": costs, "incidents": INCIDENTS, "dilemma": DILEMMA, "malakai": crew.get("malakai_at_rail"),
                   "rifle_seats": crew["groups"]["rifles"]["seats"], "group_seats": sum(len(g["seats"]) for g in crew["groups"].values()),
                   "probe": ({"seats": PROBE, "tags": PROBE_TAGS, "controls": PROBE_CONTROLS, "ammo": PROBE_AMMO, "order_side": ORDER_SIDE} if probe else None)}
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    return cfg


def checks():
    old = pp.PACK
    pp.PACK = PACK
    try:
        return pp.checks()
    finally:
        pp.PACK = old


# ---------------------------------------------------------------- the steps ----------------------------------------------------------------

class Precondition(Exception):
    """A step's own precondition could not be established (a game window in the way, the panel not opening): the step says so and stops, instead
    of failing deep inside a click (run 20261115-091818: one event message left up failed B.3, D and C in turn)."""


class CrewHireSession(ss.ShipSession):
    def __init__(self, cfg, transport, session, run_dir, fake=False):
        super().__init__(cfg, transport, session, run_dir, fake)
        self.lib = ch_lib()
        self.jsonl = self.dir / "crew_hire.jsonl"
        self.c = cfg["crew"]
        self.money_log = []
        self.table = []            # the rows of the summary's table (A-G): expected, measured, verdict, picture
        self.reasons = {}          # every refusal text the player reads, by where it was read
        self.fake_variants = {}    # the fake's battle: battle_personalities key -> variant (the session pack's tables)
        self.fake_weapons = {}     # and -> the missile weapon its man carries

    def cz(self, name, args=None, wait=20):
        self.s.check_time()
        if self.item_end and time.time() > self.item_end:
            raise pp.ItemTimeout(f"step time over before {name}")
        row = self.send(self.lib + f"\nreturn _G.mtb_ch.run({pp.lua_literal(name)}, {pp.lua_literal(args or {})})", wait)
        if not row.get("ok"):
            raise RuntimeError(f"{name}: {str(row.get('result'))[:3000]}")
        r = json.loads(row["result"])
        if not r.get("ok"):
            self.last_fail = r
            raise RuntimeError(f"{name}: {r.get('err')}")
        return r.get("data") or {}

    def crew(self):
        return self.cz("crew")

    def hire_of(self, group, option):
        return (self.c["options"].get(group, {}).get(option) or {}).get("hire") or 0

    def upkeep_of(self, group, option):
        return (self.c["options"].get(group, {}).get(option) or {}).get("upkeep") or 0

    # -- the bridge attached at the campaign's start: the crew module reads the model, Malakai at the rail of the default side
    def sbridge(self):
        c = self.crew()
        mk = self.c["malakai"]
        plan = c.get("plan") or {}
        rail = plan.get(mk["seats"]["left"]), plan.get(mk["helm_seat"])
        ok = c.get("new_panel") and c["bridge"]["attached"] and rail == ("mtb_bp_malakai_rail_left", mk["helm_crew"])
        answer = (f"switch {c.get('new_panel')}; bridge attached {c['bridge']['attached']} (writes {c['bridge']['writes']}); crew status {c.get('status')}; the old "
                  f"module's choice {c.get('old')}; Malakai {c.get('malakai')}; seat {mk['seats']['left']} -> {rail[0]}, helm -> {rail[1]}; gold {c.get('gold')}")
        if not (c.get("new_panel") and c["bridge"]["attached"]):
            raise pp.SessionAbort("the bridge did not attach to the new screen: " + answer)
        return ("ok" if ok else "differs"), answer, c

    # -- a building by a real order of the model (points and gold by script when short, as ship_panel's orders)
    def order(self, key, label):
        gates, gtext = self.ensure(key, label)
        before = self.crew()
        r = self.cz("order", {"key": key})
        self.sleep(2.0)
        st = self.data("state", {"keys": [key]})
        lv = st["levels"][key]
        taken = lv["status"].get("state") == "building" or lv.get("under_construction") is not None
        return taken, f"{key.removeprefix(PREFIX)}: {gtext}; the model's answer {r.get('result')}; now {lv['status'].get('state')}, construction {lv.get('construction')}", \
            {"gates": gates, "before": before, "order": r, "state": lv}

    def sbarge(self):
        k = self.c["keys"]["barge"]
        taken, text, d = self.order(k, "barge")
        return ("ok" if taken else "failed"), text, d

    def sopeners(self):
        keys = self.c["keys"]["stands"]
        st = self.cz("stand", {"keys": keys}, 60)
        stood = self.data("state", {"keys": keys})["levels"]
        texts = [f"stood by script {[k.removeprefix(PREFIX) for k in keys]}: {st.get('add')}; standing now "
                 f"{ {k.removeprefix(PREFIX): stood[k].get('standing') for k in keys} }; the bridge wrote at once {st.get('wrote')}"]
        out, all_taken = {"stand": st}, all(stood[k].get("standing") for k in keys)
        for k in self.c["keys"]["orders"]:
            taken, text, d = self.order(k, "opener")
            out[k], all_taken = d, all_taken and taken
            texts.append(("taken " if taken else "NOT taken ") + text)
        return ("ok" if all_taken else "differs"), "; ".join(texts), out

    # -- a turn end with the treasury's movers watched (ship_panel's money wrapper: every cm:treasury_mod with its stack, the old pay_upkeep's delta)
    def turn(self, label, expect_upkeep, **kw):
        before = self.crew()
        self.data("money_on")
        mark = time.time()
        try:
            back = self.end_turn(**kw)
        finally:
            money = self.data("money_read")
            self.data("money_off")
        self.sleep(2.0)
        after = self.crew()
        calls = money.get("calls") or []
        model = [c.get("amount") for c in calls if c.get("what") == "cm:treasury_mod" and "tww3_mtb_game" in str(c.get("stack"))]
        old_tm = [c.get("amount") for c in calls if c.get("what") == "cm:treasury_mod" and "tww3_mtb_crew" in str(c.get("stack")) and "tww3_mtb_game" not in str(c.get("stack"))]
        old_pay = [c.get("delta") for c in calls if c.get("what") == "tww3_mtb_crew.pay_upkeep" and c.get("delta")]
        self.money_log.append({"turn": label, "model": model, "old_tm": old_tm, "old_pay": old_pay})
        once = (model == ([-expect_upkeep] if expect_upkeep else [])) and not old_tm and not old_pay
        text = (f"turn {'came back' if back else 'NOT back'} in {round(time.time() - mark)} s; the treasury moved by the model {model} (expected "
                f"{[-expect_upkeep] if expect_upkeep else 'none'}), by the old module {old_tm or 'nothing'}, the old pay_upkeep {old_pay or 'nothing'}; "
                f"gold {before.get('gold')} -> {after.get('gold')} (the game's income in it); model upkeep now {after.get('model_upkeep')}; the panel says «{after.get('message')}»")
        return back, once, text, {"before": before, "after": after, "money": money}

    def sturn_barge(self):
        back, once, text, d = self.turn("barge", 0)
        c = d["after"]
        k = self.c["keys"]["barge"]
        st = self.data("state", {"keys": [k]})["levels"][k]
        on = c.get("paying")
        return ("ok" if back and st["status"].get("state") == "built" and on and once else "differs"), \
            f"{text}; {k.removeprefix(PREFIX)} {st['status'].get('state')}; on the barge (the old module's paying) {on}; crew_pays {c.get('crew_pays')}", d

    def sturn_openers(self):
        back, once, text, d = self.turn("openers", 0)
        c = d["after"]
        g = c.get("groups") or {}
        places = {x: (g.get(x) or {}).get("place") for x in OWNED}
        # the riflemen's boost of the dummy: level 1 before stage 5, a bonus code since (accuracy from the dummy: 'a105…')
        rb = (c.get("boost") or {}).get("rifles")
        ok = back and places.get("rifles") and places.get("cannons") and (c.get("old") or {}).get("cannons") == "empty" and rb not in (None, 0, "")
        return ("ok" if ok and once else "differs"), (f"{text}; places {places}; the old module: cannons {(c.get('old') or {}).get('cannons')} (the bare bay: "
                                                     f"expected empty), rifles boost {rb!r} (expected one: level 1 or a bonus code), the percents "
                                                     f"{(c.get('bonus') or {}).get('rifles')}; rifles open {g.get('rifles', {}).get('options')}"), d

    # -- the hire through the panel's own handlers: the area, the card; the gold once, the order waits, the seats unchanged
    def shire(self):
        g, o = self.c["plan"]["hire"]
        r = self.cz("pick", {"group": g, "option": o}, 60)
        if r.get("missing"):
            return "failed", f"no component {r['missing']} on the panel", r
        self.sleep(0.8)
        self.shoot("ch_picker")
        b, a = r["before"], r["after"]
        hire = self.hire_of(g, o)
        paid = (b.get("gold") or 0) - (a.get("gold") or 0)
        ga = a["groups"][g]
        ok = paid == hire and ga.get("order") == o and (a.get("old") or {}).get(g) == (b.get("old") or {}).get(g) and a.get("plan") == b.get("plan")
        self.start_gold = b.get("gold")
        return ("ok" if ok else "differs"), (f"{g}: {o} by the card's click: paid {paid} (the hire {hire}); the model {ga.get('standing')} -> order {ga.get('order')}; the note "
                                             f"«{ga.get('note')}»; the old module still {(a.get('old') or {}).get(g)}; seats {'unchanged' if a.get('plan') == b.get('plan') else 'CHANGED'}"), r

    def schanges(self):
        g, o = self.c["plan"]["hire"]
        _, other = self.c["plan"]["other"]
        start = getattr(self, "start_gold", None)
        steps, ok = [], True
        for opt, want_paid in ((other, self.hire_of(g, other)), (o, self.hire_of(g, o)), ("empty", 0), (o, self.hire_of(g, o))):
            r = self.cz("pick", {"group": g, "option": opt}, 60)
            if r.get("missing"):
                steps.append(f"{opt}: no card"); ok = False
                continue
            a = r["after"]
            held = (start or 0) - (a.get("gold") or 0)
            order = a["groups"][g].get("order")
            good = held == want_paid and order == (None if opt == "empty" else opt)
            ok = ok and good
            steps.append(f"{opt}: order {order}, held {held} (expected {want_paid}){'' if good else ' WRONG'}")
        return ("ok" if ok else "differs"), "the gold is the hire of the order that waits, after each click: " + "; ".join(steps), {"steps": steps}

    def sside(self):
        side = self.c["plan"]["side"]
        r = self.cz("side", {"side": side})
        if r.get("missing"):
            return "differs", f"no mark {r['missing']} on the plan", r
        c = r["crew"]
        mk = self.c["malakai"]
        plan = c.get("plan") or {}
        ok = c.get("side") == side and plan.get(mk["seats"][side]) == f"mtb_bp_malakai_rail_{side}" and plan.get(mk["helm_seat"]) == mk["helm_crew"]
        self.shoot("ch_side")
        return ("ok" if ok else "differs"), (f"side {c.get('side')}; {mk['seats'][side]} -> {plan.get(mk['seats'][side])}; {mk['seats']['left']} -> {plan.get(mk['seats']['left'])}; "
                                             f"helm -> {plan.get(mk['helm_seat'])}; bridge writes {c['bridge']['writes']}"), r

    # -- the turn end of the session (Probe.end_turn with two more ways: a picture while the AI's turn runs, the new turn's moments left up)
    def end_turn(self, after_end=None, keep_events=False):
        if self.fake:
            back = self.s.safe_end_turn()
            if after_end:
                after_end()
            return back
        self.s.prog("return P.peace()")
        try:
            self.s.safe_end_turn(limit=pp.END_TURN_LIMIT, keep_events=keep_events, after_end=after_end)
            return True
        except TimeoutError as e:
            if "hard limit" in str(e):
                raise
            self.s.log("turn end not back in time:", e)
            return False

    def row(self, item, expected, measured, verdict, picture=""):
        """One row of the table at the end of the summary (A-G): what was expected, what was MEASURED (a fact read from the game), the verdict."""
        self.table.append({"item": item, "expected": expected, "measured": measured, "verdict": verdict, "picture": picture})

    def shoot_crops(self, name, crops=None, quick=False):
        """A picture; crops {suffix: box in root units} are cut by the analysis (<name>_<suffix>.png, twice the size). quick: no read of the root first
        (the root of the last picture is used): a picture right after a call, when its moment matters (C: the foot within 0.5 s)."""
        if quick and self.shots:
            last = dict(list(self.shots.values())[-1])
            last.pop("crops", None)
            last["time"] = time.strftime("%H:%M:%S")
            self.shots[name] = last
            self.shot(name)
        else:
            self.shoot(name)
        if crops:
            self.shots[name]["crops"] = {k: v for k, v in crops.items() if v}
        (self.dir / "shots.json").write_text(json.dumps(self.shots, ensure_ascii=False, indent=1), encoding="utf-8")

    # -- E, F: the hired kind's unit window (its ammunition, its bonus line) and the picker's upkeep line, read back from the game's components
    def sunit_window(self):
        g, o = self.c["plan"]["hire"]
        r = self.cz("unit_window", {"group": g, "option": o}, 60)
        if r.get("opened") is False:
            return "failed", f"the panel did not open: {r.get('why')}", r
        self.sleep(0.8)
        bonus = (r.get("bonus_lines") or [{}])[0]
        self.shoot_crops("ch_unit_window", {"window": r.get("window_box"), "upkeep": r.get("upkeep_box"), "bonus": bonus.get("box")})
        import glyph_check
        ammo_text = r.get("ammo_text")
        self.panel_ammo = int(re.sub(r"\[\[[^\]]*\]\]", "", ammo_text or "").replace(" ", "").replace(" ", "") or 0) if re.search(r"\d", ammo_text or "") else None
        upkeep = self.upkeep_of(g, o)
        up_text = r.get("upkeep_text") or ""
        want_up = f"со следующего хода {upkeep}"
        bonus_text = bonus.get("text") or ""
        b_ok = bool(re.search(r"с \d+ до \d+", re.sub(r"\[\[[^\]]*\]\]", "", bonus_text)))
        bad = {t: glyph_check.bad_chars(t) for t in (up_text, bonus_text, r.get("ammo_note") or "") if t and glyph_check.bad_chars(t)}
        f_ok = want_up in up_text and b_ok and not bad
        e_measured = self.panel_ammo is not None
        self.row("F", f"upkeep line «…{want_up}», the bonus line «с N до M», only glyphs proven in the game's fonts (tools/glyph_check.py)",
                 f"upkeep «{up_text}»; bonus «{bonus_text}»; glyphs outside the proven set {bad or 'none'}", "ok" if f_ok else "differs",
                 "ch_unit_window_upkeep.png, ch_unit_window_bonus.png")
        answer = (f"unit window of {o}: {r.get('window')}, the card hovered {r.get('hovered')}; ammunition drawn «{ammo_text}» (note «{r.get('ammo_note')}»), the panel's "
                  f"numbers {r.get('ammo_model')}; rows {r.get('rows')}; bonus lines {[x.get('text') for x in r.get('bonus_lines') or []]}; the picker's upkeep line «{up_text}» "
                  f"(expected «…{want_up}»); glyphs outside the proven set {bad or 'none'}")
        return ("ok" if f_ok and e_measured else "differs"), answer, r

    # -- B.1 the turn end with the panel AND the crew's picker open: a moment later nothing of ours on the screen, the log says why
    def sturn_hire(self):
        g, o = self.c["plan"]["hire"]
        pre = self.cz("open_picker", {"group": g})
        self.sleep(0.5)
        open_before = pre.get("look") or {}
        self.shoot("ch_before_turn_end")
        self.cz("turn_watch_on")
        self.cz("log_mark")
        mid = {}

        def during():           # the AI's turn: what the player sees then (the real game only; the fake's turn is one call)
            time.sleep(2.0)
            mid["look"] = self.cz("look")
            self.shoot("ch_turn_end")
        back, once, text, d = self.turn("hire", self.upkeep_of(g, o), after_end=None if self.fake else during, keep_events=True)
        watch = self.cz("turn_watch_read")
        logs = (self.cz("log_since", {"has": "[ship screen]"}).get("lines")) or []
        snaps = watch.get("snaps") or []
        late = next((s["look"] for s in reversed(snaps) if s.get("at", "").startswith("0.6")), None)
        seen = mid.get("look") or late
        closed_lines = [l for l in logs if "] closed" in l]
        why = closed_lines[0].split("] closed", 1)[1].strip(": ") if closed_lines else None
        if seen is None:
            b1_verdict, b1_measured = "not measured", "no look at the screen during the AI's turn (the turn end event was not heard)"
        else:
            root = seen.get("root") or {}
            # gone: the screen closed, its holder hidden, our top-most layer off (a window flagged shown under the hidden holder is listed: it is
            # drawn only if top-most drew over a hidden holder, and the layer is off)
            gone = not seen.get("is_open") and not seen.get("topmost_on") and isinstance(root, dict) and root.get("own") is False
            b1_verdict = "ok" if gone and why else ("differs" if gone else "FAILED")
            b1_measured = (f"before: open {open_before.get('is_open')}, pickers {open_before.get('pickers')}; during the AI's turn (turn {seen.get('turn')}, local turn "
                           f"{seen.get('local_turn')}): open {seen.get('is_open')}, holder {root}, windows still flagged shown under it {seen.get('windows')}, pickers {seen.get('pickers')}, "
                           f"top-most layer {seen.get('topmost_on')}; the log: {closed_lines or 'NO «closed» line'}")
        self.row("B.1", "end turn with the panel and the picker open: everything of ours gone during the AI's turn; the log says it closed and why",
                 b1_measured, b1_verdict, "ch_before_turn_end.png, ch_turn_end.png")
        c = d["after"]
        plan = c.get("plan") or {}
        mk, side = self.c["malakai"], self.c["plan"]["side"]
        rifles = [s for s in self.c["rifle_seats"] if s != mk["seats"][side]]
        rows = {s: plan.get(s) for s in rifles}
        tail = boost_suffix((c.get("boost") or {}).get(g))
        boosted = bool(tail) and all(str(v) == f"mtb_bp_{o}_{s.removeprefix('ap_')}{tail}" for s, v in rows.items())
        ok = back and c["groups"][g].get("standing") == o and (c.get("old") or {}).get(g) == o and boosted and plan.get(mk["seats"][side]) == f"mtb_bp_malakai_rail_{side}" \
            and plan.get(mk["helm_seat"]) == mk["helm_crew"] and c.get("status") == "applied"
        self.before_battle = c
        status = "failed" if b1_verdict == "FAILED" else ("ok" if ok and once and b1_verdict == "ok" else "differs")
        return status, (f"B.1: {b1_measured} (reason «{why}»); {text}; the model {g} {c['groups'][g].get('standing')}, the old module {(c.get('old') or {}).get(g)}; "
                        f"the 11 rifle seats {'all ' + o + ' with the boost tail ' + tail if boosted else rows}; Malakai {mk['seats'][side]} -> {plan.get(mk['seats'][side])}, helm -> "
                        f"{plan.get(mk['helm_seat'])}; crew status {c.get('status')}; bridge writes {c['bridge']['writes']}; cargo {c.get('cargo')} "
                        f"(the battle's {c.get('cargo_battle')})"), {**d, "watch": watch, "mid": mid, "log": logs}

    # -- the game's windows: answered by the visible path, a step's precondition established, ONE incident fired, the stock panels probed

    def answer_events(self, limit=8):
        """The game's event messages on the screen answered as the turn end answers them (I.answer_one: a dilemma's first visible choice, a message's
        visible tick, never a hidden component), one a call with a wait for the next queued one. -> (the paths clicked, the game's windows after)."""
        clicks = []
        for _ in range(limit):
            r = self.cz("answer_one")
            if not r.get("up"):
                break
            if not r.get("clicked"):
                clicks.append(f"nothing clicked: {r.get('why') or r.get('err')}")
                break
            clicks.append(r.get("how"))
            self.sleep(1.2)
        self.sleep(0.5)
        return clicks, self.cz("game_windows")

    def establish(self, what):
        """A step's precondition: no game window on the screen (event messages answered by the visible path, the stock panels this session opened
        closed by the game's call). Raises Precondition naming the window still in the way, or the mod's blocker that stays with nothing up."""
        w = self.cz("game_windows")
        closed = []
        for name in w.get("stock_up") or []:
            self.cz("stock_close", {"panel": name})
            closed.append(name)
        clicks = []
        if w.get("events_up") or closed:
            if closed:
                self.sleep(1.0)
            clicks, w = self.answer_events()
        if w.get("up"):
            raise Precondition(f"precondition failed ({what}): the game's window in the way: {'; '.join(w['up'])}; answered {len(clicks)} times by the visible "
                               f"path {clicks[-2:]}; the mod's blocker {w.get('blocker')}")
        b = w.get("blocker")
        if b not in (None, "none"):
            raise Precondition(f"precondition failed ({what}): MOD: stale blocker: no game window is up (events panel {w.get('events')}, the ui manager's "
                               f"event flag {w.get('ui_manager_event_panel')}, dilemma waits {w.get('dilemma_waits')}), yet G.blocker() says «{b}»")
        return {"answered": clicks, "closed": closed, "windows": w}

    def fire_incident(self):
        """ONE stock incident by script: a key, then up to 5 s for the game's IncidentOccuredEvent; the next key only when nothing was heard.
        -> (the key heard or None, [(key, the call's answer, heard)], the read after)."""
        tried = []
        for key in self.c["incidents"]:
            r = self.cz("incident", {"key": key}, 30)
            heard = r.get("heard") or []
            for _ in range(5):
                if heard:
                    break
                self.sleep(1.0)
                heard = self.cz("incident_read", {"keep": True}).get("heard") or []
            tried.append((key, r.get("call"), bool(heard)))
            if heard:
                self.sleep(1.0)         # the message is drawn a moment after the event
                return key, tried, self.cz("incident_read")
        return None, tried, self.cz("incident_read")

    def stock_probe(self, label):
        """B.2's fact for the author: with the game's own message up, do the stock HUD buttons open their stock full-screen panels? Each clicked as
        the player's click arrives, read from the game's components 1.5 s later, shot, closed again by CampaignUI.ClosePanel (its button again if not)."""
        rows = []
        for short, path, panel in STOCK_PANELS:
            c = self.cz("stock_click", {"path": path, "panel": panel})
            row = {"panel": panel, "button": c.get("path"), "found": c.get("found"), "state": c.get("state"), "clicked": c.get("clicked"),
                   "events_before": c.get("events_before"), "opened": None}
            if c.get("clicked") == "sent":
                self.sleep(1.5)
                r = self.cz("stock_read", {"panel": panel})
                self.shoot(f"ch_stock_{label}_{short}")
                self.cz("stock_close", {"panel": panel})
                self.sleep(1.0)
                r2 = self.cz("stock_read", {"panel": panel})
                how = "CampaignUI.ClosePanel"
                if r2.get("panel_up"):
                    self.cz("stock_click", {"path": path, "panel": panel})
                    self.sleep(1.0)
                    r2 = self.cz("stock_read", {"panel": panel})
                    how = "its HUD button again"
                row.update(opened=bool(r.get("panel_up")), message_stayed=bool(r.get("events_up")), blocker=r.get("blocker"), ui_manager_open=r.get("ui_manager_panel_open"),
                           closed=not r2.get("panel_up"), closed_by=how, message_after=bool(r2.get("events_up")), picture=f"ch_stock_{label}_{short}.png")
            rows.append(row)
        return rows

    @staticmethod
    def stock_text(rows):
        parts = []
        for r in rows:
            if r.get("opened") is None:
                parts.append(f"{r['panel']}: button {r.get('button')} found {r.get('found')}, state {r.get('state')}, {r.get('clicked')}: not measured")
            else:
                parts.append(f"{r['panel']} by {r['button']} (state {r.get('state')}): opened {r['opened']}, the message stayed {r['message_stayed']}, the mod's blocker "
                             f"{r.get('blocker')}; closed again {r['closed']} ({r['closed_by']}), the message still up {r['message_after']}")
        return "; ".join(parts)

    @staticmethod
    def stock_fact(rows):
        measured = [r for r in rows if r.get("opened") is not None]
        if not measured:
            return "not measured"
        return "yes" if any(r["opened"] for r in measured) else "no"

    # -- B.2 / S4.4 a turn start with the game's moment up (a dilemma or an event; ONE incident by script when none came). Since 27.11.2026
    # (docs/design/port-to-game.md 9.1, Р1) the two differ: a DILEMMA still holds the panel back (B.2 as before: the HUD button inactive with the
    # reason, its click and S.open refused, nothing of ours over it); a plain EVENT message does not (S4.4: the button active, the panel opens over
    # it, the message hidden while it is open and back when the cross closes it). The stock panels over the message are a fact (B.2 stock).
    def smoment(self):
        g, _ = self.c["plan"]["hire"]
        b0 = self.cz("blocker")
        for _ in range(4):          # a dilemma of the turn start may come a moment after the end turn button is free
            if b0.get("adapter") not in ("none", None):
                break
            self.sleep(1.0)
            b0 = self.cz("blocker")
        source, fired = "came by itself at the turn start", None
        if b0.get("adapter") in ("none", None):
            fired, tried, r = self.fire_incident()
            b0 = r["blocker"]
            source = f"none came by itself: ONE incident by script {fired}, tried {tried}, heard {r.get('heard')}"
        kind = b0.get("adapter")
        if kind in ("none", None):
            self.row("B.2", "a dilemma at the turn start: the HUD button inactive with the reason; click and S.open refused; nothing of ours over it",
                     f"no moment: {source}", "not measured")
            self.row("S4.4", "an event message up: the HUD button active, the panel opens over it, the message hidden while it is open, back after the cross",
                     f"no message: {source}", "not measured")
            return "not_measured", f"no game moment to test against: {source}; blocker {b0}", {"blocker": b0}
        self.shoot("ch_moment")
        ev = self.cz("events_read")         # which components the game's message holds: the evidence for the tick
        out = {"before": b0, "events": ev}
        status_b2 = None
        if kind == "dilemma":
            status_b2, text_b2, d = self.dilemma_holds(b0, source, "B.2", "ch_hud_inactive")
            out["dilemma"] = d
            # the plain message after it: ONE incident, for S4.4
            fired, tried, r = self.fire_incident()
            source = f"after the dilemma: ONE incident by script {fired}, tried {tried}"
            if not fired:
                self.row("S4.4", "an event message up: the HUD button active, the panel opens over it, hidden while open, back after the cross",
                         f"no message: {source}", "not measured")
                return status_b2, text_b2, out
        else:
            self.row("B.2", "a dilemma at the turn start holds the panel back (inactive button with the reason, click and S.open refused)",
                     f"no dilemma came by itself ({source}); the dilemma by script with the panel open is S4.6", "not measured")
        # the game's own panels over the game's own message (the mod's rule is not changed: a fact for the author)
        stock = self.stock_probe("event")
        out["stock"] = stock
        self.row("B.2 stock", "a fact for the author: do the game's own HUD buttons open their full-screen panels over the game's message?",
                 f"stock panels open over an event message: {self.stock_fact(stock)}; {self.stock_text(stock)}", "fact",
                 ", ".join(r["picture"] for r in stock if r.get("picture")))
        status, text, d = self.event_under(source)
        out["event_under"] = d
        if status_b2 == "failed" or status == "failed":
            status = "failed"
        elif status_b2 not in (None, "ok") and status == "ok":
            status = status_b2
        return status, (text_b2 + "; " if status_b2 else "") + text, out

    def dilemma_holds(self, b0, source, item, picture):
        """B.2 / S4.6 with a dilemma up: the HUD button inactive with the dilemma's reason (the game's tooltip), its click and S.open refused, nothing
        of ours on the screen; answered by its visible choice; the game's components show nothing up, the mod's blocker then none."""
        hud = self.cz("hud", {"refresh": True, "hover": True})
        self.sleep(0.8)
        hb = hud.get("box") or {}
        crop = {"x": hb["x"] - 420, "y": hb["y"] - 260, "w": (hb.get("w") or 60) + 520, "h": (hb.get("h") or 60) + 320, "units": "game"} if hb.get("x") is not None else None
        self.shoot_crops(picture, {"hud": crop})
        click = self.cz("hud_click", {"direct": True})
        tried = self.cz("try_open")
        self.sleep(0.6)
        self.shoot(picture + "_refused")
        during = tried.get("look") or {}
        clicks, w = self.answer_events()
        why = (b0.get("can_open") or {}).get("why") if isinstance(b0.get("can_open"), dict) else None
        tip_text = (hud.get("tooltip") or {}).get("text") or ""
        tip_game = (hud.get("tooltip") or {}).get("from") == "game"
        self.reasons[f"{item} HUD tooltip ({(hud.get('tooltip') or {}).get('from')})"] = tip_text
        self.reasons[f"{item} S.open"] = tried.get("why")
        root = during.get("root") or {}
        ok_hud = hud.get("state") == "inactive" and (not tip_game or (bool(why) and why in tip_text))
        ok_refused = not click.get("after_simulated") and not click.get("after_direct") and tried.get("ok") is False and bool(tried.get("why"))
        ok_nothing = not during.get("is_open") and not during.get("topmost_on") and not (isinstance(root, dict) and root.get("from_root"))
        up = w.get("up") or []
        stale = not up and w.get("blocker") not in (None, "none")
        measured = (f"{source}: blocker {b0.get('adapter')} (dilemma waits {b0.get('dilemma_waits')}); HUD button {hud.get('state')}, tooltip «{tip_text}» "
                    f"({'as the game holds it' if tip_game else 'NOT readable from the game'}; the model's reason «{why}»); SimulateLClick -> open "
                    f"{click.get('after_simulated')}, the handler -> open {click.get('after_direct')}; S.open -> {tried.get('ok')} «{tried.get('why')}»; on the "
                    f"screen: open {during.get('is_open')}, holder {root}; answered {clicks}; windows after {up or 'none'}, blocker after {w.get('blocker')}")
        if up:
            verdict, status = f"FAILED: the session could not dismiss the dilemma ({'; '.join(up)})", "failed"
        elif stale:
            verdict, status = "MOD: stale blocker", "failed"
        else:
            verdict = "ok" if ok_hud and ok_refused and ok_nothing else "differs"
            status = verdict
        self.row(item, "a dilemma up: the HUD button inactive with the dilemma's reason; its click and S.open refused; nothing of ours over it; answered by "
                 "its visible choice, then no window and no blocker", measured, verdict, f"{picture}_hud.png, {picture}_refused.png")
        return status, f"{item} {verdict}: {measured}", {"hud": hud, "click": click, "tried": tried, "answered": clicks, "after": w}

    def event_under(self, source):
        """S4.4: a plain event message up (no answer asked): the HUD button active, the panel opens by the HUD (its click, then its handler), the
        game's events panel hidden while the panel is open (Visible false, read from the game's component), the panel closed by its own cross: the
        message on the screen again; answered by its visible tick, then no window and no blocker."""
        expected = ("an event message up: the HUD button active; the panel opens over it by the HUD; the game's events panel not shown while it is open; "
                    "the cross closes it and the message is back; answered by its tick")
        m0 = self.cz("message_read")
        up0 = (m0.get("events") or {}).get("from_root") is True
        if not up0:
            self.row("S4.4", expected, f"precondition failed (S4.4): no event message on the screen ({source}; events {m0.get('events')})", "precondition failed")
            return "failed", f"S4.4 precondition failed: no event message on the screen ({m0.get('events')})", {"before": m0}
        hud = self.cz("hud", {"refresh": True, "hover": True})
        self.sleep(0.6)
        hb = hud.get("box") or {}
        crop = {"x": hb["x"] - 420, "y": hb["y"] - 260, "w": (hb.get("w") or 60) + 520, "h": (hb.get("h") or 60) + 320, "units": "game"} if hb.get("x") is not None else None
        self.shoot_crops("s4_event_hud", {"hud": crop})
        self.cz("log_mark")
        self.cz("events_watch", {"on": True})
        hc = self.cz("hud_click", {"direct": True})
        opened = bool(hc.get("after_simulated") or hc.get("after_direct"))
        self.sleep(0.6)
        m1 = self.cz("message_read")
        hide_events = self.cz("events_watch", {})
        self.shoot("s4_event_under")
        cr = self.cz("cross")
        self.sleep(0.6)
        m2 = self.cz("message_read")
        all_events = self.cz("events_watch", {"off": True})
        ui_lines = (self.cz("log_since", {"has": "[ship ui]"}).get("lines")) or []
        self.shoot("s4_event_back")
        clicks, w = self.answer_events()
        tip_text = (hud.get("tooltip") or {}).get("text") or ""
        self.reasons["S4.4 HUD tooltip with the message up"] = tip_text
        e1, e2 = m1.get("events") or {}, m2.get("events") or {}
        hidden = m1.get("is_open") is True and e1.get("from_root") is False
        back = m2.get("is_open") is False and e2.get("from_root") is True and cr.get("open") is False
        up = w.get("up") or []
        stale = not up and w.get("blocker") not in (None, "none")
        measured = (f"{source}; before: events {m0.get('events')}, layouts {m0.get('layouts')}, blocker {(m0.get('blocker') or {}).get('adapter')}; HUD button "
                    f"{hud.get('state')}, tooltip «{tip_text}»; opened by the HUD's click {hc.get('after_simulated')}, by its handler {hc.get('after_direct')}; "
                    f"while open: panel {m1.get('is_open')}, events {e1}; after the cross: panel {m2.get('is_open')}, events {e2}, layouts {m2.get('layouts')}; "
                    f"answered {clicks}; windows after {up or 'none'}, blocker after {w.get('blocker')}; the game's events-panel events while the panel hid "
                    f"the message (PanelClosedCampaign 'events' after the hide: {self.closed_after_hide(hide_events)}) {hide_events.get('seen')}, through the "
                    f"cross {all_events.get('seen')}; the mod's [ship ui] lines {ui_lines[:8]}")
        if up:
            verdict = f"FAILED: the session could not dismiss the message ({'; '.join(up)})"
            status = "failed"
        elif stale:
            verdict, status = "MOD: stale blocker", "failed"
        elif not opened:
            verdict, status = "FAILED: the panel did not open over the message", "failed"
        else:
            verdict = "ok" if hud.get("state") != "inactive" and hidden and back else "differs"
            status = verdict
        self.row("S4.4", expected, measured, verdict, "s4_event_hud_hud.png, s4_event_under.png, s4_event_back.png")
        return status, f"S4.4 {verdict}: {measured}", {"hud": hud, "click": hc, "open": m1, "cross": cr, "after_cross": m2, "answered": clicks, "after": w,
                                                         "events_seen": all_events, "ship_ui": ui_lines}

    @staticmethod
    def closed_after_hide(watch):
        """From an events_watch read: «yes (at N ms)» when the game sent PanelClosedCampaign 'events' while the message was hidden under the panel."""
        hits = [e for e in (watch or {}).get("seen") or [] if str(e).startswith("closed")]
        return f"yes ({', '.join(hits)})" if hits else "no"

    # -- S4.5 (was B.3) ONE incident by script while the panel and the picker are open in the player's turn: the panel STAYS open (since 27.11.2026
    # an incident no longer closes it), the game's message is hidden under it within 0.5 s (read by the game's timer 500 ms after the game heard the
    # incident), the cross closes the panel and the message is back; answered by its tick
    def sincident(self):
        g, _ = self.c["plan"]["hire"]
        expected = ("incident by script with the panel and the picker open: the panel stays open, the message hidden within 0.5 s; the cross closes it and "
                    "the message is back")
        try:
            pre = self.establish("S4.5")
            op = self.cz("open_picker", {"group": g})
            self.sleep(0.5)
            before = op.get("look") or {}
            if not op.get("opened") or not before.get("is_open"):
                raise Precondition(f"precondition failed (S4.5): the panel did not open by S.open: «{op.get('why')}», blocker {before.get('blocker')}")
        except Precondition as e:
            self.row("S4.5", expected, str(e), "precondition failed", "")
            return "failed", str(e), {}
        self.cz("log_mark")
        self.cz("events_watch", {"on": True})
        key, tried = None, []
        for k in self.c["incidents"]:
            r = self.cz("incident_open", {"key": k}, 30)
            heard = r.get("heard") or []
            for _ in range(5):
                if heard:
                    break
                self.sleep(1.0)
                heard = self.cz("late_read").get("heard") or []
            tried.append((k, r.get("call"), bool(heard)))
            if heard:
                key = k
                break
        if not key:
            self.cz("close")
            self.row("S4.5", expected, f"no incident issued: {tried}", "not measured", "")
            return "not_measured", f"no incident was issued by the game: {tried}", {"tried": tried}
        self.sleep(1.0)             # the game's timer reads 0.5 s after the game heard it
        lr = self.cz("late_read")
        self.shoot("s4_event_later")
        late, now = lr.get("late") or {}, lr.get("now") or {}
        logs = (self.cz("log_since", {"has": "[ship screen]"}).get("lines")) or []
        ui_lines = (self.cz("log_since", {"has": "[ship ui]"}).get("lines")) or []
        hide_events = self.cz("events_watch", {})
        cr = self.cz("cross")
        self.sleep(0.6)
        m2 = self.cz("message_read")
        self.shoot("s4_event_later_back")
        clicks, w = self.answer_events()
        le, ne, e2 = late.get("events") or {}, now.get("events") or {}, m2.get("events") or {}
        stayed = late.get("is_open") is True and now.get("is_open") is True
        hidden = le.get("from_root") is False and ne.get("from_root") is False
        back = m2.get("is_open") is False and e2.get("from_root") is True
        closed_lines = [l for l in logs if "] closed" in l]
        up = w.get("up") or []
        stale = not up and w.get("blocker") not in (None, "none")
        measured = (f"before: open {before.get('is_open')}, pickers {before.get('pickers')} (precondition: answered {pre['answered']}); ONE incident {key} (tried {tried}); "
                    f"0.5 s after the game heard it: panel {late.get('is_open')}, events {le}; 1 s after: panel {now.get('is_open')}, events {ne}, pickers "
                    f"{(now.get('look') or {}).get('pickers')}; the log {[l for l in logs if 'incident' in l or 'message' in l or '] closed' in l][:4]}; after the cross: "
                    f"panel {m2.get('is_open')}, events {e2}; answered {clicks}; windows after {up or 'none'}, blocker after {w.get('blocker')}; the game's "
                    f"events-panel events from the incident to the cross {hide_events.get('seen')} (PanelClosedCampaign 'events' while the message was hidden: "
                    f"{self.closed_after_hide(hide_events)}); the mod's [ship ui] lines {ui_lines[:8]}")
        self.cz("events_watch", {"off": True})
        if up:
            verdict, status = f"FAILED: the session could not dismiss the message ({'; '.join(up)})", "failed"
        elif stale:
            verdict, status = "MOD: stale blocker", "failed"
        elif not stayed or closed_lines:
            verdict, status = "FAILED: the panel closed when the incident came", "failed"
        else:
            verdict = "ok" if hidden and back else "differs"
            status = verdict
        self.row("S4.5", expected, measured, verdict, "s4_event_later.png, s4_event_later_back.png")
        return status, measured, {"tried": tried, "late": lr, "log": logs, "after_cross": m2, "after": w, "events_seen": hide_events, "ship_ui": ui_lines}

    # -- S4.6 ONE dilemma by script (both choices change nothing) while the panel and the picker are open: the panel closes, the HUD button inactive
    # with the dilemma's reason; answered by its visible choice
    def sdilemma(self):
        g, _ = self.c["plan"]["hire"]
        expected = "a dilemma with the panel open: the panel closes (the log says why), the HUD button inactive with the dilemma's reason; answered by its choice"
        try:
            pre = self.establish("S4.6")
            op = self.cz("open_picker", {"group": g})
            self.sleep(0.5)
            if not op.get("opened") or not (op.get("look") or {}).get("is_open"):
                raise Precondition(f"precondition failed (S4.6): the panel did not open by S.open: «{op.get('why')}»")
        except Precondition as e:
            self.row("S4.6", expected, str(e), "precondition failed", "")
            return "failed", str(e), {}
        self.cz("log_mark")
        d = self.cz("dilemma", {"key": self.c["dilemma"]}, 30)
        heard = d.get("heard") or []
        for _ in range(6):
            if heard:
                break
            self.sleep(1.0)
            heard = self.cz("dilemma_read").get("heard") or []
        if not heard:
            self.cz("close")
            clicks, w = self.answer_events()
            self.row("S4.6", expected, f"no dilemma issued: {d.get('call')}; answered {clicks}", "not measured", "")
            return "not_measured", f"the game issued no dilemma ({d.get('call')})", {"dilemma": d}
        self.sleep(1.0)
        dr = self.cz("dilemma_read")
        logs = (self.cz("log_since", {"has": "[ship screen]"}).get("lines")) or []
        b = dr.get("blocker") or {}
        status, text, h = self.dilemma_holds(b, f"ONE dilemma by script {self.c['dilemma']} (heard {heard})", "S4.6", "s4_dilemma")
        closed = [l for l in logs if "] closed" in l]
        look = dr.get("look") or {}
        if look.get("is_open") or not closed:
            for r in self.table:
                if r["item"] == "S4.6":
                    r["verdict"] = "FAILED: the panel stayed open over the dilemma" if look.get("is_open") else "differs: no «closed» line in the log"
                    r["measured"] += f"; the panel after the dilemma: open {look.get('is_open')}, the log {closed or 'NO «closed» line'}"
            status = "failed" if look.get("is_open") else ("differs" if status == "ok" else status)
        else:
            for r in self.table:
                if r["item"] == "S4.6":
                    r["measured"] += f"; the panel closed: the log {closed[:2]}"
        return status, f"{text}; closed {closed[:2]}", {"dilemma": d, "read": dr, "log": logs, **h}

    # -- S4.1 / S4.2 the stock horde tab hidden while the panel works; the army's tab stays the game's
    TAB_RULE = "tab_horde_buildings not shown (own flag or from the root), the horde's slots not on the screen, the bindings answer"

    def tab_ok(self, r):
        t = r.get("tab") or {}
        hidden = r.get("tab") == "none" or t.get("own") is False or t.get("from_root") is False
        return hidden and not r.get("slots_on_screen") and r.get("bindings") is True

    def tab_reads(self, label):
        """Malakai selected three times, his army's tab clicked, the panel opened and closed: the tab read 300 ms after each."""
        reads = []

        def read(what):
            self.sleep(0.3)
            r = self.cz("tab_read")
            reads.append((what, r))
        for i in range(3):
            self.cz("select_malakai")
            read(f"select {i + 1}")
        self.cz("tab_click", {"tab": "army"})
        read("the army tab clicked")
        op = self.cz("open_picker", {"group": self.c["plan"]["hire"][0]})
        self.cz("close")
        self.cz("select_malakai")
        read(f"the panel opened ({op.get('opened')}) and closed, selected again")
        return reads

    def tab_row(self, item, label, reads, picture):
        on_screen = [w for w, r in reads if (r.get("units_panel") or {}).get("from_root")]
        bad = [w for w, r in reads if not self.tab_ok(r)]
        text = "; ".join(f"{w}: tab_horde_buildings {r.get('tab')} {r.get('tab_state')}, tab_army {r.get('army')} {r.get('army_state')}, slots on screen {r.get('slots_on_screen')}, bindings "
                         f"{r.get('bindings')}, units panel {r.get('units_panel')}, the mod's watch {r.get('mod_says')}" for w, r in reads)
        if not on_screen:
            verdict = "not measured: the units panel was never on the screen (Malakai's selection did not show it)"
        else:
            verdict = "ok" if not bad else f"FAILED: the tab back after {bad}"
        self.row(item, f"{label}: {self.TAB_RULE}", text, verdict, picture)
        return verdict

    def stab(self):
        try:
            self.establish("S4.1")
        except Precondition as e:
            self.row("S4.1 (select)", self.TAB_RULE, str(e), "precondition failed", "")
            return "failed", str(e), {}
        reads = self.tab_reads("select")
        self.shoot("s4_tab_after_select")
        v = self.tab_row("S4.1 (select)", "after three selections of Malakai, his army's tab, the panel open/closed", reads, "s4_tab_after_select.png")
        return ("ok" if v == "ok" else "not_measured" if v.startswith("not measured") else "failed"), v, {"reads": reads}

    def stab_selected(self):
        expected = "the watch off, the stock tab selected by its own click (its slots on the screen), the watch on: the army's tab selected, no slots on the screen"
        self.cz("tab_watch", {"on": False})
        try:
            self.cz("select_malakai")
            self.sleep(0.5)
            self.cz("tab_click", {"tab": "horde"})
            self.sleep(0.8)
            r0 = self.cz("tab_read")
            self.shoot("s4_tab_selected_before")
        finally:
            self.cz("log_mark")
            self.cz("tab_watch", {"on": True})
        self.sleep(0.8)
        r1 = self.cz("tab_read")
        self.shoot("s4_tab_was_selected")
        # the watch clicks the army's tab only while the hidden tab is still the selected one: a click every 100 ms that never takes would show
        # here as many lines «the stock horde tab: hidden, the army tab selected» (9b344ba logs each one that is not a plain «hidden»)
        self.sleep(1.0)
        lines = [l for l in (self.cz("log_since", {"has": "the stock horde tab"}).get("lines") or [])]
        r1["log"] = lines[:6]
        r1["army_clicks_logged"] = sum(1 for l in lines if "army tab selected" in l)
        pre = "selected" in str(r0.get("tab_state")) and r0.get("slots_on_screen")
        army = "selected" in str(r1.get("army_state"))
        text = (f"with the watch off: tab_horde_buildings {r0.get('tab')} {r0.get('tab_state')}, tab_army {r0.get('army')} {r0.get('army_state')}, slots on screen "
                f"{r0.get('slots_on_screen')}; the watch on, 0.8 s later: tab_horde_buildings {r1.get('tab')} {r1.get('tab_state')}, tab_army {r1.get('army')} "
                f"{r1.get('army_state')}, slots on screen {r1.get('slots_on_screen')}, bindings {r1.get('bindings')}, the mod "
                f"{r1.get('mod_says')}; the mod's log in the 1.8 s after the watch came on: {r1['army_clicks_logged']} army-tab clicks, {r1['log']}")
        if not pre:
            verdict = "not measured: the stock tab did not open by its click with the watch off (precondition)"
        else:
            verdict = "ok" if self.tab_ok(r1) and army and r1["army_clicks_logged"] <= 2 else "differs"
        self.row("S4.2", expected, text, verdict, "s4_tab_selected_before.png, s4_tab_was_selected.png")
        return ("ok" if verdict == "ok" else "not_measured" if verdict.startswith("not measured") else "differs"), text, {"before": r0, "after": r1}

    def stab_turns(self):
        """S4.1 after the battle and five turn ends, and the bindings' canary after the tab's watch ran all of them."""
        reads = self.tab_reads("turns")
        self.shoot("s4_tab_after_turns")
        v = self.tab_row("S4.1 (turns)", "after the battle and five turn ends", reads, "s4_tab_after_turns.png")
        c = self.cz("canary")
        bad = [k for k, x in c.items() if k not in ("watch", "hidden", "turn") and x is not True]
        self.row("S4 canary", "the bindings after the tab's watch ran for the whole session (5 turn ends, a battle): the game's strings, the root, the turn, "
                 "the tab's Id", f"turn {c.get('turn')}; the watch {c.get('watch')}, it hid the tab {c.get('hidden')} times; broken {bad or 'none'}; {c}",
                 "ok" if not bad else "FAILED", "")
        status = "failed" if bad or v.startswith("FAILED") else ("ok" if v == "ok" else "not_measured" if v.startswith("not measured") else "differs")
        return status, f"{v}; canary broken {bad or 'none'}", {"reads": reads, "canary": c}

    # -- S4.8 without memreader Plus, simulated by the crew module's own state (status «stock: …»): the hire refused, the gold untouched, the picker's
    # foot = M.CREW_FIXED_FOOT, the HUD's tooltip with the reason; the status put back after
    def sfixed(self):
        g, _ = self.c["plan"]["hire"]
        _, other = self.c["plan"]["other"]
        expected = ("the crew module unable to write the seats (status «stock: …»; NOT a launch without memreader): the HUD button active with the reason in "
                    "its tooltip; the picker's foot «Экипаж не меняется: нужен мод memreader Plus.»; a kind's click refused, the gold untouched, no order")
        try:
            self.establish("S4.8")
        except Precondition as e:
            self.row("S4.8", expected, str(e), "precondition failed", "")
            return "failed", str(e), {}
        st = self.cz("crew_stock", {"on": True})
        try:
            r = self.cz("pick_fixed", {"group": g, "option": other}, 60)
            self.sleep(0.6)
            self.shoot("s4_no_memreader_pick")
            self.cz("close")
            hud = self.cz("hud", {"refresh": True})
        finally:
            back = self.cz("crew_stock", {"on": False})
        tip_text = (hud.get("tooltip") or {}).get("text") or ""
        self.reasons["S4.8 the HUD tooltip without memreader"] = tip_text
        self.reasons["S4.8 the picker's foot"] = r.get("picker_foot")
        paid = (r.get("gold_before") or 0) - (r.get("gold_after") or 0)
        ok = (r.get("picker_foot") == r.get("want_foot") and paid == 0 and r.get("order") is None and hud.get("state") != "inactive"
              and "memreader" in tip_text)
        text = (f"status {st.get('status')}; the picker's foot «{r.get('picker_foot')}» (its tooltip «{r.get('picker_tip')}»; want «{r.get('want_foot')}»); the click "
                f"on {other}: gold {r.get('gold_before')} -> {r.get('gold_after')}, the model's order {r.get('order')}, the panel's foot «{r.get('foot')}»; the HUD "
                f"button {hud.get('state')}, tooltip «{tip_text}»; the status put back: {back.get('status')}")
        self.row("S4.8 (simulated)", expected, text, "ok" if ok else "differs", "s4_no_memreader_pick.png")
        return ("ok" if ok else "differs"), text, {"pick": r, "hud": hud}

    # -- S4.3 the army's own recruitment, the game's window (В7 (а)): last, it spends gold
    def srecruit(self):
        expected = "the army's recruitment button active, its window opens, a unit queued for gold (the treasury down)"
        try:
            self.establish("S4.3")
        except Precondition as e:
            self.row("S4.3", expected, str(e), "precondition failed", "")
            return "failed", str(e), {}
        self.cz("select_malakai")
        self.sleep(0.8)
        o = self.cz("recruit_open")
        self.sleep(1.5)
        r1 = self.cz("recruit_read", {"click": True})
        self.sleep(1.2)
        r2 = self.cz("recruit_read")
        self.shoot("s4_recruit")
        self.cz("recruit_close")
        spent = (r1.get("gold") or 0) - (r2.get("gold") or 0)
        text = (f"button_recruitment {o.get('button')} state {o.get('state')}, {o.get('clicked')}; the panels {r1.get('panels')} (shown: {r1.get('panel')}); the "
                f"first recruitable card {r1.get('card')} {r1.get('card_clicked')}; gold {r1.get('gold')} -> {r2.get('gold')} (spent {spent}); units in the force "
                f"{r1.get('units')} -> {r2.get('units')}")
        if not r1.get("panel"):
            verdict = "differs: no recruitment window on the screen" if o.get("clicked") == "sent" else "not measured: the recruitment button not on the screen"
        elif not r1.get("card") or r1.get("card") == "none shown":
            verdict = "not measured: the window opened, no recruitable card found by name (…_recruitable)"
        else:
            verdict = "ok" if spent > 0 and o.get("state") != "inactive" else "differs"
        self.row("S4.3", expected, text, verdict, "s4_recruit.png")
        return ("ok" if verdict == "ok" else "not_measured" if verdict.startswith("not measured") else "differs"), text, {"open": o, "read": r1, "after": r2}

    # -- A: the men of the battle read from memory: Malakai's own variant at his rail, the crew dwarf at the helm, nobody else his
    def malakai_check(self, text):
        mk, side = self.c["malakai"], self.c["plan"]["side"]
        other = "left" if side == "right" else "right"
        seats = {}
        for line in str(text).splitlines():
            m = re.match(r"^\d+ (\S+) (\S+) var=(\S+)", line)
            if m:
                seats[m.group(1)] = (m.group(2), m.group(3))
        rail, helm = mk["rail_variant"], mk["helm_variant"]
        seat, oseat = mk["seats"][side], mk["seats"][other]
        neighbour = re.sub(r"_1$", "_0", oseat)
        checks = []

        def chk(what, ok, got):
            checks.append({"check": what, "ok": bool(ok), "got": got})
        chk(f"{seat}: var={rail}", (seats.get(seat) or (None, None))[1] == rail, seats.get(seat))
        chk(f"{mk['helm_seat']}: row {mk['helm_crew']}, var={helm}", seats.get(mk["helm_seat"]) == (mk["helm_crew"], helm), seats.get(mk["helm_seat"]))
        probe = getattr(self, "probe_rows", None) or {}
        n = sum(1 for s_, r in seats.items() if r[1] == rail and s_ not in probe)
        chk(f"exactly one line var={rail}" + (" (the rail probe's seats aside)" if probe else ""), n == 1, n)
        own = [s for s, r in seats.items() if r[1] == "mtb_dwf_malakai_captain"]
        chk("no line var=mtb_dwf_malakai_captain (Malakai at the wheel)", not own, own)
        o_var, n_var = (seats.get(oseat) or (None, None))[1], (seats.get(neighbour) or (None, None))[1]
        chk(f"{oseat} (the other side's seat 1): the hired kind's man, as {neighbour}", o_var is not None and o_var == n_var and o_var != rail, (seats.get(oseat), seats.get(neighbour)))
        return checks, len(seats)

    @staticmethod
    def men_weapons(text):
        """{seat: missile weapon of its man} from the men read in battle memory (C.men: «i seat row var=… anim=… w=<weapon key | no_missile | ->»)."""
        out = {}
        for line in str(text).splitlines():
            m = re.match(r"^\d+ (\S+) (\S+) var=\S+ anim=\S+ w=(\S+)", line)
            if m and m.group(1) not in out:
                out[m.group(1)] = m.group(3)
        return out

    def rail_fire(self, men, got, panel):
        """H: Malakai fires his own rifle at the rail (9b344ba). Memory: his seat's man carries mtb_w_malakai_rail, nobody else does, the helm's man no
        missile weapon. The ammunition module (src/tww3_mtb_ammo.lua report, read in the battle): a part «malakai rail <left>/<start> shots N» with
        start = his own 90 (data: malakai_at_rail.weapon.ammo) and N > 0 (a shot counts only as a projectile of his weapon's own record, the stock
        wh3_dlc25_dwf_malakai_rifle_bullet, shot by his man); the riflemen's part starts at the panel's number (E) and holds none of his shots.
        -> (status for the step, rows text) and the table's rows."""
        mk, side = self.c["malakai"], self.c["plan"]["side"]
        gun = mk.get("weapon") or {}
        seat, helm = mk["seats"][side], mk["helm_seat"]
        w = self.men_weapons(men)
        facts = []

        def fact(what, ok, saw):
            facts.append((what, bool(ok), saw))
        fact(f"{seat}: his man carries {gun.get('key')}", w.get(seat) == gun.get("key"), w.get(seat))
        probe = getattr(self, "probe_rows", None) or {}
        others = sorted(s for s, k in w.items() if k == gun.get("key") and s != seat and s not in probe)
        fact(f"nobody else carries {gun.get('key')}" + (" (the rail probe's seats aside)" if probe else ""), not others, others or "none")
        fact(f"{helm}: the engineer at the wheel, no missile weapon", w.get(helm) in ("-", "no_missile"), w.get(helm))
        memory_ok = bool(w) and all(ok for _, ok, _ in facts)
        report = str(got.get("ammo_report") or "")
        m = re.search(r"malakai rail (\d+)/(\d+) shots (\d+)", report)
        g, o = self.c["plan"]["hire"]
        rm = re.search(rf"{g} {o} (\d+)/(\d+) shots (\d+)", report)
        if self.fake:
            ammo_verdict, ammo_text = "not measured", "fake: no battle, no ammunition module"
        elif not m:
            ammo_verdict, ammo_text = "differs", f"no part «malakai rail …» in the report «{report[:200]}»"
        else:
            left, start, shots = (int(x) for x in m.groups())
            want = gun.get("ammo")
            if probe and got.get("ammo_set"):
                want = (self.c.get("probe") or {}).get("ammo")     # the probe battle: his group's start raised for its three men (PROBE_AMMO)
            rifles = f"riflemen {rm.group(1)}/{rm.group(2)} shots {rm.group(3)} (the panel's {panel})" if rm else "no riflemen's part"
            r_ok = bool(rm) and (panel is None or int(rm.group(2)) == panel)
            seat_shots = parse_seat_report(got.get("seat_report"))
            own = f"; his seat {seat} alone {seat_shots[seat][1]}" if seat in seat_shots else ""
            if probe and seat in seat_shots:
                shots = seat_shots[seat][1]      # the probe's seats share his group: his own seat's count decides
            ammo_ok = start == want and shots > 0 and r_ok
            ammo_verdict = "ok" if ammo_ok else ("differs: he did not fire" if shots == 0 else "differs")
            ammo_text = (f"malakai rail {left}/{start}{own} shots {shots} (want start {want}, shots > 0; the fight waited for his first shot: "
                         f"{got.get('group_fired_after')} s, his firing frames at his counted shot {((got.get('shot_frames') or {}).get(seat) or {}).get('at_count')}); {rifles}")
        mem_text = "; ".join(f"{'ok' if ok else 'FAIL'} {what} (saw {saw})" for what, ok, saw in facts) if w else "no men read"
        self.row("H (memory)", f"his seat's man carries {gun.get('key')} (battle memory, C.men w=), nobody else, the helm none",
                 mem_text + (" [fake: from the seat plan and the pack's tables]" if self.fake else ""), "ok" if memory_ok else "FAILED", "men_crew_hire.txt")
        self.row("H (fire)", f"the ammunition report's own part «malakai rail <left>/<start> shots N»: start {gun.get('ammo')}, N > 0; the riflemen's part "
                 "starts at the panel's number and holds none of his shots", ammo_text, ammo_verdict, "stats_crew_hire.txt")
        # judged from the burst's second and third pictures (the first often caught the camera still moving: run 20261128-004857)
        frames = ", ".join(f"crew_hire_{n}.png; at his shot crew_hire_firing_{n}__<camera>_burst2.png, _burst3.png" for n in ("mal_right_from_right", "mal_right_from_deck", "mal_right"))
        self.row("H (look)", "at deployment and at his own shot: the rifle in his hands over the rail, aimed outward, the flash or the raised rifle in one of "
                 "the burst; not the table's non-shooting pose (the rifle docked, empty fists on the rail: run 20261127-225138); his body at the "
                 "neighbours' depth", "pictures only (judged by eye)" if not self.fake else "not measured (fake)",
                 "see pictures" if not self.fake else "not measured", frames)
        status = "failed" if not memory_ok else ("ok" if ammo_verdict in ("ok", "not measured" if self.fake else "ok") else "differs")
        return status, f"H: memory {mem_text}; fire {ammo_verdict}: {ammo_text}"

    def probe_rows_check(self, men, got):
        """The rail probe (PROBE, PROBE_TAGS): memory, each probe seat's man as its tag wants him (his rail variant where the tag says body, the
        tag's gun <his weapon>_<gun> or the hired crossbow); the counted shots of his seat (the shipped volley 1), of each probe seat and of the
        controls; the table seat -> what differs -> variant -> weapon -> shots -> frames at its own shot, also <run>/probe_table.json for the
        verdict (probe_verdict: the shots and the look of the frames, <run>/probe_look.json). -> (status: failed | ok | None without the probe, text)."""
        pr = self.c.get("probe")
        if not pr:
            return None, ""
        mk, side = self.c["malakai"], self.c["plan"]["side"]
        seat = mk["seats"][side]
        gun = (mk.get("weapon") or {}).get("key")
        tags = pr.get("tags") or PROBE_TAGS
        rows = getattr(self, "probe_rows", None) or {}
        lines = {}
        for line in str(men).splitlines():
            m = re.match(r"^\d+ (\S+) (\S+) var=(\S+) anim=\S+ w=(\S+)", line)
            if m and m.group(1) not in lines:
                lines[m.group(1)] = (m.group(2), m.group(3), m.group(4))
        hired_w = (lines.get(pr["controls"][0]) or (None, None, None))[2]
        facts = []
        for s_, tag in pr["seats"].items():
            got_ = lines.get(s_)
            how = tags[tag]
            want_w = gun if how["gun"] == "ship" else (f"{gun}_{how['gun']}" if how["gun"] else hired_w)
            ok = bool(rows.get(s_) and got_ and got_[0] == rows[s_] and (got_[1] == mk["rail_variant"]) == how["body"] and got_[2] == want_w)
            facts.append(f"{'ok' if ok else 'FAIL'} {s_} {tag}: {got_} (want {'his body' if how['body'] else 'the crossbowman'}, {want_w})")
        mem_ok = all(f.startswith("ok") for f in facts)
        note = f" ({self.probe_note})" if getattr(self, "probe_note", None) else ""
        self.row("H (probe memory)", "each probe seat's man (C.men) as its tag wants him: " + "; ".join(f"{s_} {t}: {tags[t]['about']}" for s_, t in pr["seats"].items()),
                 "; ".join(facts) + note + (" [fake: from the seat plan]" if self.fake else ""), "ok" if mem_ok else "FAILED", "men_crew_hire.txt")
        shots = {} if self.fake else parse_seat_report(got.get("seat_report"))
        frames = got.get("shot_frames") or {}

        def n(s_):
            return (shots.get(s_) or (None, None))[1]
        order = [(seat, "ship", SHIP_ABOUT)] + \
                [(s_, t, tags[t]["about"]) for s_, t in pr["seats"].items()] + [(pr["controls"][0], "ctl", "the right side's control: a plain crossbowman (lower deck)")]
        table = []
        for s_, tag, about in order:
            got_ = lines.get(s_) or (None, None, None)
            fr = frames.get(s_) or {}
            names = [f"crew_hire_firing_{name}.png" for name in SHOT_FRAMES.get(s_, [])]
            table.append({"seat": s_, "tag": tag, "differs": about, "variant": got_[1], "weapon": got_[2], "shots": n(s_),
                          "frames_at_count": fr.get("at_count"), "frames_note": fr.get("note"), "frames": names})
        if not self.fake:
            (self.dir / "probe_table.json").write_text(json.dumps({"rows": table, "left_controls": {c: n(c) for c in pr["controls"][1:]},
                                                                   "order_side": got.get("order_side")}, ensure_ascii=False, indent=1), encoding="utf-8")
        text = " | ".join(f"{r['seat']} [{r['tag']}] {r['variant']} / {r['weapon']}: shots {r['shots']}, frames at count {r['frames_at_count']}"
                          + (f" ({r['frames_note']})" if r["frames_note"] else "") + f": {', '.join(r['frames'])}" for r in table)
        text += "; left controls " + ", ".join(f"{c}={n(c)}" for c in pr["controls"][1:]) + f"; the enemy on the right: {got.get('order_side') or 'not read'}"
        if self.fake:
            self.row("H (probe)", "seat -> what differs -> variant -> weapon -> shots -> frames at its own shot", f"{text} [fake: no battle, no shots]",
                     "not measured", "stats_crew_hire.txt")
            return ("ok" if mem_ok else "failed"), f"probe memory {'ok' if mem_ok else 'FAILED'}"
        self.row("H (probe)", "seat -> what differs -> variant -> weapon -> shots -> frames at its own shot; the cause: py -3.10 "
                 "tools/tests/crew_hire_session.py _analyse <run> after <run>/probe_look.json {seat: aim|stand} is written from the frames "
                 "(probe_verdict: hero flag / seat / both / neither; judge each seat from its _burst2 / _burst3 frames)", text, "see pictures", "probe_table.json")
        return ("ok" if mem_ok else "failed"), f"probe memory {'ok' if mem_ok else 'FAILED'}; {text}"

    @staticmethod
    def lord_read(path):
        """tools/tests/battle_read.lua's dump (mtb.dump: «{lord={k=v, ...}, ...}») -> {field: text} of the lord, or {} without one."""
        if not path.exists():
            return {}
        text = path.read_text(encoding="utf-8")
        m = re.search(r"lord=\{(.*?)\}, phase=", text)
        if not m:
            return {}
        body = re.sub(r"pos=\{[^}]*\}, ", "", m.group(1))
        out = {}
        for part in re.finditer(r"(\w+)=((?:[^,=]|,(?!\s*\w+=))*)", body):
            out[part.group(1)] = part.group(2).strip()
        return out

    def lord_rows(self):
        """L: without any hero flag on his rail rows the lord's unit is still the unit of the character (data/crew_options.json malakai_at_rail._hero).
        At deployment (<run>/read_crew_hire.txt) against LORD_BASELINE (run 20261128-004857, his row with the flag): the type, commanding, a
        character and the general, category «Лорд», 29 men, HP max 12580, the same active and passive abilities; full HP at deployment. After the
        fight (read_crew_hire_after.txt): the unit alive (men > 0), still commanding and a character, its abilities still there; its HP is what the
        enemy took (reported). The campaign side (Malakai not wounded, still with his force) is safter_battle's. -> (status, text)."""
        if self.fake:
            self.row("L (lord)", "the lord's unit at deployment and after the fight against the run with the hero flag", "not measured (fake: no battle)",
                     "not measured", "read_crew_hire.txt")
            return "ok", "L: not measured (fake)"
        dep, after = self.lord_read(self.dir / "read_crew_hire.txt"), self.lord_read(self.dir / "read_crew_hire_after.txt")
        facts = []
        for k, want in LORD_BASELINE.items():
            facts.append((f"deployment {k} = {want}", dep.get(k) == want, dep.get(k)))
        facts.append(("deployment hp = hpmax", bool(dep) and dep.get("hp") == dep.get("hpmax"), f"{dep.get('hp')}/{dep.get('hpmax')}"))
        try:
            alive = int(after.get("men", "0")) > 0
        except ValueError:
            alive = False
        facts.append(("after the fight: alive (men > 0)", alive, after.get("men")))
        for k in ("type", "commanding", "cco_is_character", "general_is_lord", "active", "passive"):
            facts.append((f"after the fight {k} as at deployment", bool(after) and after.get(k) == dep.get(k), after.get(k)))
        ok = all(f[1] for f in facts)
        text = "; ".join(f"{'ok' if f[1] else 'FAIL'} {f[0]} (saw {f[2]})" for f in facts) + f"; HP after the fight {after.get('hp')}/{after.get('hpmax')} (the enemy's fire)"
        self.row("L (lord)", "no hero flag on his rail rows and the lord's unit is still the character's: at deployment as in run 20261128-004857 "
                 "(LORD_BASELINE), after the fight alive, commanding, a character, the same abilities", text, "ok" if ok else "FAILED",
                 "read_crew_hire.txt, read_crew_hire_after.txt")
        return ("ok" if ok else "failed"), "L: " + ("ok" if ok else "FAILED " + "; ".join(f[0] for f in facts if not f[1]))

    def fake_men(self, label="crew_hire"):
        """The fake has no battle: the men a battle would read, from what the crew module's last write put on the seats (the fake's recorder of
        apply: tww3_mtb_crew.last_plan; its seat plan before any write) and the pack's rows (their variants, their weapons)."""
        plan = {}
        written = self.send("return fake_last_plan", 5).get("result")
        try:
            plan = {str(k): str(v) for k, v in written.items()} if written is not None else {}
        except AttributeError:
            plan = {}
        plan = plan or (self.crew().get("plan") or {})
        lines = ["script (fake: the seats as the crew module's last write left them, the pack's battle_personalities -> variants)"]
        for i, (seat, row) in enumerate(sorted(plan.items())):
            lines.append(f"{i} {seat} {row} var={self.fake_variants.get(row, '?')} anim=- w={self.fake_weapons.get(row, '?')} at 0 0 0")
        text = "\n".join(lines)
        (self.dir / f"men_{label}.txt").write_text(text, encoding="utf-8")
        return text

    @staticmethod
    def hull_expect(c):
        """The hull's code (src/tww3_mtb_crew.lua write_mounts, CONFIG.hull_mounts) the places of the panel's model call for: h / n the harpoon
        standing or not, c the gun ports' place closed (a patch over the ports), b the bomb bays' place closed or bare (a patch over the niches)."""
        g = c.get("groups") or {}

        def st(x):
            return g.get(x) or {}
        return (("h" if st("harpoon").get("standing") == "on" else "n") + ("" if st("cannons").get("place") else "c")
                + ("b" if not st("bombs").get("place") or st("bombs").get("standing") in ("empty", None) else ""))

    def hull_row(self, item, hull, c, frames, want=None):
        """A row of the table: the land unit's mount row as the game holds it (I.hull_read: memory; the fake's recorder) against the hull the places
        call for (hull_expect over the model's state as the panel draws it, or want). -> verdict."""
        want = want or self.hull_expect(c)
        mounts = hull.get("mounts") or {}
        got = hull.get("code")
        verdict = "not measured" if got is None else ("ok" if got == want else "FAILED")
        self.row(item, f"the land unit's mount row = the hull the places call for: code «{want}» ({mounts.get(want)})",
                 f"read from {hull.get('from')}: code «{got}» ({hull.get('row')}), offset {hull.get('offset')}" + (f", {hull['err']}" if hull.get("err") else "")
                 + f"; the mod's own code over its get() «{hull.get('mod_code')}»", verdict, frames)
        return verdict

    # -- ONE battle by tools/crew_cycle.py: the men read from memory, every seat against the old module's choice, Malakai's two seats by the hook
    def probe_on(self):
        """The rail probe's rows on their seats for this battle (PROBE): each from the row the plan has there now (the hired kind at its boost level)
        with the tag's change (PROBE_TAGS). -> {seat: row} written, or {} (no probe; a seat not as wanted named in self.probe_note)."""
        pr = self.c.get("probe")
        self.probe_rows, self.probe_note = {}, None
        if not pr:
            return {}
        import seat_models
        plan = self.crew().get("plan") or {}
        kind = self.c["plan"]["hire"][1]
        rows, bad = {}, []
        for seat, tag in pr["seats"].items():
            now = plan.get(seat)
            if not (isinstance(now, str) and now.startswith(f"mtb_bp_{kind}_crew_")):
                bad.append(f"{seat}={now}")
                continue
            rows[seat] = seat_models.probe_key(tag, now)
        if bad:
            self.probe_note = f"the probe's seats not of the hired kind {kind}: {bad}"
        if not rows:
            return {}
        r = self.cz("rail_probe", {"rows": rows, "ammo_seats": ",".join(sorted(rows))}, 30)
        written = r.get("plan") or {}
        self.probe_rows = {seat: row for seat, row in rows.items() if written.get(seat) == row}
        if len(self.probe_rows) != len(rows):
            self.probe_note = (self.probe_note or "") + f"; the plan after the write lacks {sorted(set(rows) - set(self.probe_rows))}"
        return self.probe_rows

    def sbattle(self):
        g, o = self.c["plan"]["hire"]
        pr = self.c.get("probe")
        # the hull before the battle (the game reads the land unit's mount when it creates the unit): memory against the places of the model
        hull, hull_crew = self.cz("hull_read"), self.crew()
        if self.fake:
            restart = self.send("return fake_restart_crew()", 20)
            self.probe_on()     # the battle's seats: the fake has no battle, the plan read after the write stands for them
            got = {"seats_ok": None, "fake": True}
            men = self.fake_men()
            if self.probe_rows:     # the game's campaign Lua restarts after the battle and forgets them: the fake's does not
                self.cz("rail_probe", {"off": True}, 20)
        else:
            mk, side = self.c["malakai"], self.c["plan"]["side"]
            probe = self.probe_on()
            self.s.malakai = {"seat": mk["seats"][side], "row": f"mtb_bp_malakai_rail_{side}", "helm_seat": mk["helm_seat"], "helm_row": mk["helm_crew"],
                              "probe": probe}
            got = {}
            saver = self.s.save_result
            self.s.save_result = lambda result: (got.update(result), saver(result))
            # the rail probe: a fixed window of fire after the crew's first shot (every seat the same chance), the frames at the crew's first fire,
            # his group's start raised for the six men who share it, every armed seat's shots
            seat = mk["seats"][side]
            shot_frames = [{"seat": s_, "frames": fr, "burst": 3, "gap": 0.4, "settle": SHOT_SETTLE} for s_, fr in SHOT_FRAMES.items()
                           if s_ == seat or s_ in probe or (probe and s_ in pr["controls"])]
            # the probe: the barge keeps the enemy on its right at 90 m (C.order_side) instead of attacking it, the frames of every probe seat and of
            # the right side's control at their own shots
            extra = ({"until_shots": None, "fire_window": PROBE_WINDOW, "fight": FIGHT_LIMIT + PROBE_WINDOW, "ammo_set": {"malakai": pr["ammo"]},
                      "seat_report": True, "shot_frames": shot_frames, "order_side": pr.get("order_side")} if probe
                     else {"until_shots": "malakai", "seat_report": True, "shot_frames": shot_frames})
            try:
                # the overview frames first (crew_hire_right is the analysis' reference of the battle's light), then the seats' close frames placed from
                # the men's own positions (Session.seat_shots: every candidate shot, the analysis keeps the first the rigging does not block); the same
                # four again 3 s into the crew's fire, the battle slowed to a tenth meanwhile
                # H: the fight lasts until Malakai's own rifle has fired (the ammunition module's group «malakai»: projectiles of his weapon's record
                # shot by his man), then 12 s more, at most FIGHT_LIMIT s; C.order flies the barge to within 120 m of the nearest enemy and attacks it,
                # inside his rifle's range of 180 m (the crew's crossbows reach as far); the fire frames are taken at HIS first counted shot (else 30 s
                # into the crew's fire)
                # centre_high / centre_side: the barge's centre where the unit's own man stands (the upright Malakai of run 20261128-004857);
                # lord_after: the lord's unit read again after the fight (L)
                self.s.battle({"label": "crew_hire", "from_game": True, "ammo_report": True, "fight": FIGHT_LIMIT, "lord_after": True,
                               "shots": ["right", "left", "wheel_30", "deck", "helm_close"] + CENTRE_SHOTS + HULL_SHOTS,
                               "seat_shots": [f for f in SEAT_FRAMES if probe or not f.startswith("probe_")], "fight_cam": "right", **extra})
            finally:
                self.s.save_result = saver
                self.s.malakai = None
                if probe:       # the campaign Lua restarted with the map: its rows are gone; the ammunition's seat list cleared too
                    try:
                        self.cz("rail_probe", {"off": True}, 20)
                    except Exception as e:
                        self.s.log("rail probe off", e)
            path = self.dir / "men_crew_hire.txt"
            men = path.read_text(encoding="utf-8") if path.exists() else ""
        checks, n = self.malakai_check(men)
        a_ok = n > 0 and all(c["ok"] for c in checks)
        self.row("A (memory)", "the men read from memory: his rail var=mtb_v_malakai_rail (once), the helm mtb_bp_helm_crew / mtb_v_helm_crew, no mtb_dwf_malakai_captain, "
                 "the other side's seat 1 an ordinary man of the hired kind",
                 ("no men read" if n == 0 else "; ".join(f"{'ok' if c['ok'] else 'FAIL'} {c['check']} (got {c['got']})" for c in checks)) + (" [fake: from the seat plan]" if self.fake else ""),
                 "ok" if a_ok else "FAILED", "men_crew_hire.txt")
        frames = ([f"crew_hire_{n_}.png" for n_ in SEAT_FRAMES + ["helm_close"]] + [f"crew_hire_firing_{n_}.png" for n_ in SEAT_FRAMES if n_ != "seat1_left"]
                  + ["crew_hire_fight.png"])
        cams = {**{n_: v for n_, v in (got.get("seat_shots") or {}).items()}, **{"firing " + n_: v for f_ in (got.get("shot_frames") or {}).values() for n_, v in (f_.get("frames") or {}).items()}}
        self.camera_lines = cams
        self.row("A (look)", "his own body and rifle at the right rail with both neighbours (height, scale, feet, the rail), his hands (the rifle), the left seat 1 (an ordinary "
                 "crossbowman), the engineer at the wheel; three frames of him (aft_tent, far_out, deck_aft) at deployment and at HIS OWN counted shot (a burst "
                 "of three); the probe's seats the same; no frame misplaced, blocked by the rigging or empty",
                 "pictures only (judged by eye); each seat frame: the first candidate the rigging does not block (the analysis at the end)" if not self.fake
                 else "not measured (fake: no battle)", "see pictures" if not self.fake else "not measured", ", ".join(frames))
        self.row("A (centre)", "the barge's centre (the unit's own man: men_crew_hire.txt «vector 180», at the unit's origin): no second Malakai (run "
                 "20261128-004857: an upright bare-chested Malakai near the ladder, fists forward as at a wheel, inboard of ap_crew_right_2)",
                 "pictures only (judged by eye)" if not self.fake else "not measured (fake)", "see pictures" if not self.fake else "not measured",
                 ", ".join(f"crew_hire_{n_}.png" for n_ in CENTRE_SHOTS))
        hull_v = self.hull_row("Hull", hull, hull_crew, ", ".join(f"crew_hire_{n_}.png" for n_ in HULL_SHOTS) + " (judged by eye: the patch over the bomb niches, "
                               "the open gun ports without barrels, no harpoon on the bow)")
        l_status, l_text = self.lord_rows()
        start = None
        m = re.search(rf"{g} {o} (\d+)/(\d+)", str(got.get("ammo_report") or ""))
        if m:
            start = int(m.group(2))
        panel = getattr(self, "panel_ammo", None)
        e_verdict = "not measured" if start is None or panel is None else ("ok" if start == panel else "differs")
        self.row("E", "the panel's ammunition of the hired kind = the battle's start ammunition", f"panel {panel}, battle start {start} (report «{str(got.get('ammo_report'))[:120]}»)",
                 e_verdict, "ch_unit_window_window.png")
        want = self.c["group_seats"] + 1        # every seat of a group and the helm
        seats_ok = self.fake or (got.get("seats_ok") == want and not got.get("seats_bad") and got.get("back_on_map"))
        h_status, h_text = self.rail_fire(men, got, panel)
        p_status, p_text = self.probe_rows_check(men, got)
        if p_status == "failed":
            h_status = "failed"
        if p_text:
            h_text += "; " + p_text
        if l_status == "failed":
            h_status = "failed"
        h_text += "; " + l_text + f"; the hull (memory) {hull.get('code')} ({hull.get('from')}): {hull_v}"
        if hull_v == "FAILED":
            h_status = "failed"
        status = "failed" if not a_ok or h_status == "failed" else ("ok" if seats_ok and h_status == "ok" and e_verdict in ("ok", "not measured" if self.fake else "ok") else "differs")
        return status, (f"{h_text}; Malakai from memory: {'; '.join(('ok ' if c['ok'] else 'FAIL ') + c['check'] + ' got ' + str(c['got']) for c in checks)}; seats as the old module chose them: "
                        f"{got.get('seats_ok')} of {want} good, bad {got.get('seats_bad')}; fired {got.get('fired')}, kills {got.get('kills')}, the barge's hp {got.get('hp')}; "
                        f"the battle's ammunition {got.get('ammo_report')} (start {start}, the panel's {panel}); pictures {frames}; back on the map {got.get('back_on_map')}"), \
            {**got, "malakai_checks": checks}

    def safter_battle(self):
        d = self.data("load", {}, 120)      # the campaign Lua started again: the screen as the switch gives it now
        c = self.crew()
        self.sleep(3.0)
        c2 = self.crew()
        barge = self.cz("barge")
        b = getattr(self, "before_battle", {}) or {}
        same = c.get("old") == b.get("old") and c.get("plan") == b.get("plan")
        g, o = self.c["plan"]["hire"]
        # S4.1 after the battle: the campaign Lua started again, the screen's watch with it (S.start); the tab read after selections
        reads = []
        for i in range(2):
            self.cz("select_malakai")
            self.sleep(0.3)
            reads.append((f"after the battle, select {i + 1}", self.cz("tab_read")))
        self.shoot("s4_tab_after_battle")
        tab_v = self.tab_row("S4.1 (battle)", "after the battle (the campaign Lua anew)", reads, "s4_tab_after_battle.png")
        # L (campaign): without the hero flag on his rail rows the battle did not wound the character or take him from his force
        wounded, has_force = barge.get("wounded"), barge.get("has_force")
        l_ok = self.fake or (wounded is False and has_force is True and barge.get("unit") == "mtb_dwf_cha_malakai_thunderbarge")
        self.row("L (campaign)", "after the battle Malakai is not wounded, still leads his force, his barge unit is in it", f"wounded {wounded}, force "
                 f"{has_force}, unit {barge.get('unit')}, strength {barge.get('strength')}" + (" [fake]" if self.fake else ""),
                 "ok" if l_ok else "FAILED", "s4_tab_after_battle.png")
        base_ok = same and c["bridge"]["attached"] and c2.get("gold") == c.get("gold") and l_ok
        return ("failed" if tab_v.startswith("FAILED") else "ok" if base_ok and (tab_v == "ok" or tab_v.startswith("not measured")) else "differs"), \
            (f"after the battle: screen by {d.get('how')}; bridge attached {c['bridge']['attached']}; the crew {'as before the battle' if same else 'CHANGED: ' + str(c.get('old'))}; "
             f"the model {g} {c['groups'][g].get('standing')}; gold {c.get('gold')} then {c2.get('gold')} (a load moves nothing); the barge's strength {barge.get('strength')} "
             f"(what the battle took), harpoon bundle {barge.get('harpoon_off')}"), {"crew": c, "barge": barge}

    # -- D: the demolish by the panel's own round button (as the player); before it the game's refund on the slot, the adapter's, the tooltip; the
    # treasury right after; then the panel closed (C: the turn's report comes while it is closed)
    def sdemolish(self):
        k = self.c["keys"]["demolish"]
        try:
            pre = self.establish("D, the demolish by the panel's button")
            op = self.data("open", {}, 200)
            if not op.get("ok"):
                raise Precondition(f"precondition failed (D, the demolish by the panel's button): the panel did not open: «{op.get('err')}»")
        except Precondition as e:
            return "failed", str(e), {}
        self.data("click", {"id": "mtb_tab_tree", "keys": [k]})
        nodes = {n["key"]: n for n in self.data("nodes")["nodes"]}
        node = nodes.get(k)
        before = self.cz("refund_read", {"key": k})
        if not node:
            return "failed", f"{k} is not a slot of the tree (opened {op.get('ok')})", {"before": before}
        sel = self.data("click", {"id": f"mtb_tree_node_{node['index']}", "keys": [k]})
        self.sleep(0.6)
        raze = self.cz("raze_read", {"hover": True})
        self.sleep(0.8)
        self.shoot_crops("ch_raze_tooltip", {"raze": raze.get("box")})
        clicked = self.data("click", {"id": "mtb_ship_demolish", "keys": [k]})
        self.sleep(1.5)
        right_after = self.cz("refund_read", {"key": k})
        self.data("click", {"id": "mtb_ship_close", "keys": [k]})
        state = self.data("state", {"keys": [k]})["levels"][k]["status"].get("state")
        self.refund_one = {"key": k, "before": before, "right_after": right_after, "raze": raze}
        tip_text = (raze.get("tooltip") or {}).get("text") or ""
        n = right_after.get("adapter_refund")
        said = re.search(r"За снос вернётся ([\d\s ]+) золота", tip_text)
        self.reasons["D the round button's tooltip (" + str((raze.get("tooltip") or {}).get("from")) + ")"] = tip_text
        answer = (f"precondition: no game window (answered {pre['answered'] or 'nothing'}); {k.removeprefix(PREFIX)} slot {before.get('slot')}: the game's refund on the slot BuildingContext.DismantleRefundAmount {before.get('game_building_refund')}, "
                  f".DismantleRefundAmount {before.get('game_slot_refund')}; the adapter's {before.get('adapter_refund')}; the round button {raze.get('shown')}, tooltip "
                  f"«{tip_text}» ({(raze.get('tooltip') or {}).get('from')}); treasury before the order {before.get('treasury')}, right after {right_after.get('treasury')}; "
                  f"forecast M.turn_gold {right_after.get('turn_gold')}; the treasury's tooltip «{(right_after.get('gold_tooltip') or {}).get('text')}»; the faction's "
                  f"Income {right_after.get('faction')}, the HUD's income label «{right_after.get('hud_income')}»; status now {state} (expected dismantling); the panel closed")
        # the game's own slot says it is being dismantled (IsDismantling); the tooltip's number is the panel's word for what the turn will pay
        game_dis = (right_after.get("dismantling") or {}).get("v") is True
        return ("ok" if game_dis and said else "differs"), answer + f"; the game's IsDismantling {right_after.get('dismantling')}", \
            {"before": before, "after": right_after, "raze": raze, "select": sel, "click": clicked}

    @staticmethod
    def num(text):
        m = re.search(r"[-+]?\d[\d\s ]*", str(text or ""))
        return int(re.sub(r"[\s ]", "", m.group(0))) if m else None

    def money_verdict(self, label, pre, after_gold, model_moves, expect_refund_text):
        """The game's money of the turn against the panel's forecast: paid = Δtreasury - the faction's income (the context's Income, read before the
        turn); the refund the game paid = paid - the model's own treasury moves (the upkeep). -> (measured text, verdict, refund paid)."""
        before = pre.get("treasury")
        income = (pre.get("faction") or {}).get("income") if isinstance(pre.get("faction"), dict) else None
        fc = pre.get("turn_gold") or {}
        if before is None or after_gold is None or not isinstance(income, (int, float)):
            return (f"treasury {before} -> {after_gold}; Income {income}: the faction's income not readable, the refund not told apart from it"), "not measured", None
        paid = after_gold - before - income
        refund = paid - sum(model_moves or [])
        verdict = "ok" if round(paid) == round(fc.get("net", 0)) else "differs"
        return (f"treasury {before} -> {after_gold}, the faction's Income {income} (HUD label «{pre.get('hud_income')}»): paid besides income {round(paid)}, of it the refund "
                f"{round(refund)} (the model's own moves {model_moves}); forecast M.turn_gold {fc} -> net {fc.get('net')}; the adapter's refund {pre.get('adapter_refund')}, "
                f"the game's slot {pre.get('game_building_refund')} / {pre.get('game_slot_refund')}; {expect_refund_text}"), verdict, refund

    # -- C: the turn's report on the first open after the turn (the panel closed over the turn end); D: what the game paid against the forecast
    def sturn_lose(self):
        k = self.c["keys"]["demolish"]
        g, o = self.c["plan"]["hire"]
        pre = self.cz("refund_read", {"key": k})
        # D's own precondition: the dismantle ordered by the demolish step, as the game's slot says it (IsDismantling)
        d_pre = None if (pre.get("dismantling") or {}).get("v") is True else \
            f"precondition failed (D level I): the game's slot is not dismantling ({pre.get('dismantling')}): the demolish step did not order it ({(self.results.get('demolish') or {}).get('status')})"
        self.cz("close")
        back, once, text, d = self.turn("lose", 0)
        c = d["after"]
        plan = c.get("plan") or {}
        mk, side = self.c["malakai"], self.c["plan"]["side"]
        empty = all(plan.get(s) == "mtb_bp_empty" for s in self.c["rifle_seats"] if s != mk["seats"][side])
        name = self.c["names"][g][o]
        c_expected = ("the HUD's «!» before the open; the first open by the HUD's own handler; on it the drawn foot holds the report (the crossbows leaving); a "
                      "click within 1 s adds its line; after the read time the click's line alone")
        out = {**d, "pre": pre}
        # C's precondition, in the game's order: the turn start's messages answered (the game holds the panel back until then), nothing up
        try:
            est = self.establish("C, the first open after the turn")
        except Precondition as e:
            est, c_measured, c_verdict, c_ok, leaving = None, str(e), "precondition failed", False, False
            self.row("C", c_expected, c_measured, c_verdict, "")
        if est is not None:
            hud = self.cz("hud", {"refresh": True})
            hb = hud.get("box") or {}
            crop = {"x": hb["x"] - 120, "y": hb["y"] - 120, "w": (hb.get("w") or 60) + 240, "h": (hb.get("h") or 60) + 240, "units": "game"} if hb.get("x") is not None else None
            self.shoot_crops("ch_hud_mark", {"hud": crop})
            # the open, its foot and the click «Пусто» in ONE call: the click comes by the game's own timer CLICK_MS after the open (run
            # 20261115-095602: three round trips put it at +1.24 s, after the panel's read time of 1 s)
            t0 = time.time()
            op = self.cz("open_click", {"group": g, "option": "empty", "click_ms": CLICK_MS})
            t_open = time.time()
            self.shoot_crops("ch_report_open", {"foot": op.get("foot_box")}, quick=True)
            t_shot = time.time()
            self.sleep(max(0.2, CLICK_MS / 1000 - (t_shot - t_open)) + 0.4)
            cr = self.cz("click_result")
            p1 = cr.get("result") or {}
            game_after = cr.get("after_s")
            # the click's moment: the game's clock between the open and the click; the driver's when the game's is not read
            # (never earlier than the timer's own delay: os.clock is the process's clock, the fake's ticks take no time)
            t_click = t_open + max(game_after if isinstance(game_after, (int, float)) else 0, CLICK_MS / 1000)
            self.shoot_crops("ch_report_click", {"foot": op.get("foot_box")}, quick=True)
            self.sleep(2.0)
            seen_log = self.cz("log_since", {"has": "report"}).get("lines") or []
            p2 = self.cz("pick_read", {"group": g, "option": "empty"})
            self.shoot_crops("ch_report_after", {"foot": op.get("foot_box")}, quick=True)
            self.cz("close")
            foot0 = (op.get("foot") or "") + " " + str(op.get("foot_tip") or "")
            leaving = name in foot0 and "сошли с корабля" in foot0
            report = op.get("model_report") or ""
            f1, f2 = p1.get("foot") or "", p2.get("foot") or ""
            clicked = bool(p1) and "err" not in p1
            in_time = clicked and (t_click - t_open) < 1.0
            line2 = p2.get("model_message") or ""
            mark = hud.get("mark") or {}
            mark_on = isinstance(mark, dict) and mark.get("from_root") is True
            handler = op.get("handler_opened") is True
            c_ok = leaving and (report[:40] in f1 and f1 != (op.get("foot") or "")) and (report[:40] not in f2 if report else True) and any("seen" in l for l in seen_log)
            c_measured = (f"precondition: answered {est['answered'] or 'nothing'}, closed {est['closed'] or 'nothing'}, blocker {est['windows'].get('blocker')}; HUD button "
                          f"before the open: state {hud.get('state')}, «!» mark {mark}; the HUD's handler opened the panel: {handler} (blocker before it "
                          f"{op.get('blocker_before')}{', its error ' + str(op.get('handler_err')) if op.get('handler_err') else ''}); opened by {op.get('way')} "
                          f"{round(t_open - t0, 2)} s, picture at +{round(t_shot - t_open, 2)} s; the foot as drawn «{op.get('foot')}» (its tooltip «{op.get('foot_tip')}»); "
                          f"the crossbows leaving in it: {leaving}; click «Пусто» by the game's timer {CLICK_MS} ms after the open ({op.get('scheduled')}): done {clicked}, at +{round(t_click - t_open, 2)} s by the game's clock ({'os.clock' if isinstance(game_after, (int, float)) else 'not read: the scheduled time'}; within the 1 s read time: {in_time}): foot «{f1}»{(' ' + str(p1.get('err'))) if p1.get('err') else ''}; 2 s later the log "
                          f"{seen_log}; the click again: foot «{f2}» (the click's line «{line2}»)")
            if not handler:
                c_verdict = "FAILED: the HUD's handler did not open the panel with nothing in the way"
            elif c_ok and in_time and mark_on and hud.get("state") != "inactive":
                c_verdict = "ok"
            elif leaving and not in_time:
                # the report was on the first open, but «a click within 1 s adds its line» was not tried in time: not measured, never «differs»
                c_verdict = (f"not measured: the click «Пусто» {'did not come' if not clicked else f'came at +{round(t_click - t_open, 2)} s'}, not within the 1 s read time "
                             f"(the report on the first open: {leaving}, the «!» mark {mark_on})")
            else:
                c_verdict = "differs" if leaving else "FAILED"
            self.row("C", c_expected, c_measured, c_verdict, "ch_hud_mark_hud.png, ch_report_open_foot.png, ch_report_click_foot.png, ch_report_after_foot.png")
            out.update(hud=hud, open=op, click1=p1, click2=p2, seen_log=seen_log, times=[t0, t_open, t_shot, t_click], establish=est)
        moves = (self.money_log[-1] if self.money_log else {}).get("model") or []
        if d_pre:
            d_measured, d_verdict, refund = d_pre, "precondition failed", None
        else:
            d_measured, d_verdict, refund = self.money_verdict("lose", pre, c.get("gold"), moves, "expected refund of level I (1000 x 0.6) 600")
        self.refund_paid_one = refund
        self.row("D (level I)", "what the game paid at the turn = the panel's forecast (M.turn_gold); the refund 600 for «Манекен» (1000)", d_measured, d_verdict,
                 "ch_raze_tooltip_raze.png")
        ok = back and c["groups"][g].get("standing") == "empty" and (c.get("old") or {}).get(g) == "empty" and empty and leaving
        if c_verdict == "precondition failed" or d_verdict == "precondition failed" or c_verdict.startswith("FAILED"):
            status = "failed"
        else:
            status = "ok" if ok and once and c_verdict == "ok" and d_verdict == "ok" else "differs"
        return status, (f"C: {c_measured}; D: {d_measured}; {text}; the model {g} {c['groups'][g].get('standing')}, the old module {(c.get('old') or {}).get(g)}, the rifle seats "
                        f"{'empty' if empty else {s: plan.get(s) for s in self.c['rifle_seats']}}"), out

    # -- D at level II: «Тир» (crew_weapons_2: 1000 for level I + 1500 for II) stood by script and demolished: does the game give back 60 % of the
    # level (900) or of the line (1500)? One more turn end
    def srefund_two(self):
        k = self.c["keys"]["level2"]
        st = self.cz("stand", {"keys": [k]}, 60)
        self.sleep(1.0)
        pre = self.cz("refund_read", {"key": k})
        r = self.cz("demolish", {"key": k})
        self.sleep(1.5)
        after = self.cz("refund_read", {"key": k})
        self.refund_two = {"key": k, "before": pre, "right_after": after}
        ok = (r.get("result") or {}).get("ok")
        return ("ok" if ok else "differs"), (f"{k.removeprefix(PREFIX)} stood by script {st.get('add')}; the game's refund on the slot {pre.get('game_building_refund')} / "
                                             f"{pre.get('game_slot_refund')}, the adapter's {pre.get('adapter_refund')}; demolished by the model {r.get('result')}; treasury "
                                             f"{pre.get('treasury')} -> {after.get('treasury')} right after; forecast {after.get('turn_gold')}"), {"stand": st, "pre": pre, "after": after, "demolish": r}

    def sturn_refund2(self):
        k = self.c["keys"]["level2"]
        pre = self.cz("refund_read", {"key": k})
        back, once, text, d = self.turn("refund2", 0)
        moves = (self.money_log[-1] if self.money_log else {}).get("model") or []
        cost1, cost2 = self.c["costs"].get(self.c["keys"]["demolish"]), self.c["costs"].get(k)
        lvl, chain = round(cost2 * 0.6), round((cost1 + cost2) * 0.6)
        measured, verdict, refund = self.money_verdict("refund2", pre, d["after"].get("gold"), moves, f"60 % of the level {lvl}, of the line {chain}")
        settled = "not measured" if refund is None else ("the level" if round(refund) == lvl else "the line" if round(refund) == chain else f"neither ({round(refund)})")
        self.row("D (level II)", f"the refund of a level-II building: 60 % of the level ({lvl}) or of the line ({chain}); the forecast = what was paid", f"{measured}; counts: {settled}",
                 verdict, "")
        return ("ok" if back and verdict == "ok" else ("not_measured" if verdict == "not measured" else "differs")), f"{text}; {measured}; the refund counts {settled}", d

    def screw_smoke(self):
        row = self.send(self.lib + "\nreturn _G.mtb_ch.smoke()", 30)
        text = str(row.get("result"))
        bad = [l for l in text.splitlines() if "\tERR" in l]
        return ("ok" if row.get("ok") and not bad else "failed"), f"this session's helpers: {text.replace(chr(10), '; ')}", {"raw": text}

    def run(self):
        order = [("census", "Lua environment census", self.icensus),
                 ("smoke", "ship_panel's helpers once each, a canary after each", self.ssmoke),
                 ("crew_smoke", "this session's helpers once each", self.screw_smoke),
                 ("load", "the panel's modules by the switch", self.sload),
                 ("configure", "the probe's answers as options", self.sconfigure),
                 ("bridge", "the crew module attached to the screen's model; Malakai at the default rail, a crew dwarf at the helm", self.sbridge),
                 ("barge", "the barge's hull ordered by the model (a real order)", self.sbarge),
                 ("turn_barge", "turn end 1: the barge built, Malakai on it; the treasury's movers watched", self.sturn_barge),
                 ("openers", "the openers: the dummies (crossbows + the riflemen's boost) and the gun ports (the bay) by script, the beer hall (pirates) ordered", self.sopeners),
                 ("turn_openers", "turn end 2: the places open; the old module sees the bare bay and the boost", self.sturn_openers),
                 ("hire", "a kind hired through the panel's own handlers: the gold once, the order waits, the seats unchanged", self.shire),
                 ("changes", "the order changed four times in the turn: the gold always the hire of the order that waits", self.schanges),
                 ("side", "Malakai's side by its mark on the plan: the seat plan follows", self.sside),
                 ("save", "the state saved and read back", self.ssave("before the hire's turn")),
                 ("unit_window", "E, F: the hired kind's unit window (ammunition, bonus line) and the picker's upkeep line, read back from the game's components", self.sunit_window),
                 ("turn_hire", "turn end 3 with the panel and the picker OPEN (B.1: gone during the AI's turn); the order stands; the upkeep once; the new turn's moments kept",
                  self.sturn_hire),
                 ("moment", "B.2 / S4.4: the turn start's dilemma (holds the panel back) or event (or an incident by script: the panel opens over it, the "
                  "message hidden while open, back after the cross)", self.smoment),
                 ("incident", "S4.5 (was B.3): an incident by script with the panel and the picker open: the panel stays, the message hidden under it", self.sincident),
                 ("dilemma", "S4.6: a dilemma by script (both choices change nothing) with the panel open: the panel closes, the HUD button inactive", self.sdilemma),
                 ("tab", "S4.1: the stock horde tab hidden after selections of Malakai, his army's tab, the panel opened and closed", self.stab),
                 ("tab_selected", "S4.2: the stock tab selected with the watch off; the watch on selects the army's tab, no slots on the screen", self.stab_selected),
                 ("battle", "ONE battle: Malakai's and the helm's men from memory (A), his rifle (H: memory and the ammunition's own part), close frames and "
                  "the fire at his first shot, the ammunition against the panel's (E)", self.sbattle),
                 ("after_battle", "the campaign Lua again: the bridge, the crew, the gold, the barge's strength; S4.1 the tab after the battle", self.safter_battle),
                 ("demolish", "D: «Манекен» demolished by the panel's round button: the game's refund on the slot, the tooltip, the treasury; the panel closed", self.sdemolish),
                 ("turn_lose", "turn end 4: C the report on the first open (the HUD's mark, the foot, the clicks); D the money against the forecast", self.sturn_lose),
                 ("refund_two", "D: a level-II building (crew_weapons_2) stood by script and demolished", self.srefund_two),
                 ("turn_refund2", "turn end 5: the refund of level II, 900 (the level) or 1500 (the line)", self.sturn_refund2),
                 ("tab_turns", "S4.1 after the battle and five turn ends; the bindings' canary after the tab's watch ran all of them", self.stab_turns),
                 ("fixed", "S4.8 (simulated: the crew module's status «stock: …»): the hire refused with the reason, no gold taken", self.sfixed),
                 ("recruit", "S4.3: the army's own recruitment (the game's window): opens, a unit queued for gold", self.srecruit),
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
                if no in ("moment", "incident", "dilemma") and rec["status"] in ("failed", "timeout"):
                    # whatever the step left up is answered before the battle by the visible path (the battle's panel does not open over a dilemma);
                    # each later step establishes its own precondition all the same
                    try:
                        clicks, w = self.answer_events()
                        self.s.log("answered after", no, clicks, "up:", w.get("up"))
                    except Exception as e:
                        self.s.log("answering after", no, "failed", e)
        except pp.SessionAbort as e:
            how = f"aborted early: {e}"
            self.write({"step": "abort", "status": "aborted", "answer": str(e)})
            self.s.log("ABORT", e)
        except TimeoutError as e:
            how = f"hard limit: {e}"
        except Exception as e:
            how = f"error: {type(e).__name__}: {e}"
        (self.dir / "crew_hire_money.json").write_text(json.dumps(self.money_log, ensure_ascii=False, indent=1), encoding="utf-8")
        return how

    def g_row(self):
        """G: the start's speed from <run>/timeline.txt (tools/session_timeline.py): the seconds to a playable map, each intro entry skipped, the boot
        movies, the total."""
        path = self.dir / "timeline.txt"
        if not path.exists():
            self.row("G", "playable map in far less than this morning's ~300 s; the three intro entries skipped; boot movies off", "no timeline.txt" + (" (fake)" if self.fake else ""),
                     "not measured")
            return None
        t = path.read_text(encoding="utf-8")
        ready = re.search(r"launch -> map ready \(the whole start\)\s+(\d+) s", t)
        total = None
        stop = re.findall(r"\+\s*([\d.]+)\s+\S+\s+game gone", t)
        if stop:
            total = round(float(stop[-1]))
        skipped = {k: bool(re.search(rf"skip {k} ", t)) for k in ("movie", "flyover", "post_intro_scene")}
        movies = re.search(r"boot movies ([^;\n]+)", t)
        n = int(ready.group(1)) if ready else None
        self.ready_seconds = n
        self.row("G", "playable map well under this morning's ~300 s; movie, flyover and post-intro scene each skipped; boot movies off",
                 f"playable map at {n} s (this morning ~300 s); skipped {skipped}; boot movies {movies.group(1) if movies else 'not recorded'}; total run {total} s",
                 "ok" if n and n < 300 and all(skipped.values()) else ("not measured" if n is None else "differs"), "timeline.txt")
        return n

    def summary(self, how, analysis=None):
        lines = [f"crew hire session {datetime.now():%d.%m.%Y %H:%M}, ended: {how}"]
        if self.gifts:
            lines.append("given by script (points and gold short for an order): " + "; ".join(
                f"{g['step']} {g['key'].removeprefix(PREFIX)}: points {g['before'].get('points')} -> {g['after'].get('points')}, gold {g['before'].get('gold')} -> {g['after'].get('gold')}" for g in self.gifts))
        for no, r in self.results.items():
            lines.append(f"[{no}] {r['status']:<12} {r['title']}: {r['answer']}")
        table = [r for r in self.table if r["item"] != "G"]
        n = self.g_row()
        table.append(self.table[-1])
        lines.append("")
        lines.append(f"playable map at {n if n is not None else 'not measured'} s (this morning ~300 s)")
        if self.reasons:
            lines.append("refusal and refund texts the player reads: " + "; ".join(f"{k}: «{v}»" for k, v in self.reasons.items()))
        frames = {k: v for k, v in ((analysis or {}).get("frames") or {}).items() if not k.startswith("_")}
        if frames and not self.fake:
            # A (look): which candidate each seat frame kept, and the frames the rigging blocked from every candidate (named, not handed on)
            text = "; ".join(f"{k}: {v['verdict']}" + (f" ({v['chosen']}, dark share {v['candidates'].get(v['chosen'])}; candidates {v['candidates']})" if v.get("chosen") else "")
                             + (f"; empty {v['empty']}" if v.get("empty") else "") + (f"; occluded {v['occluded']}" if v.get("occluded") else "")
                             + (f"; misplaced {v['misplaced']}" if v.get("misplaced") else "") for k, v in frames.items())
            blocked = [f"{k} ({v['verdict']})" for k, v in frames.items() if v["verdict"] != "clear"]
            for r in self.table:
                if r["item"] == "A (look)":
                    r["measured"] = f"{analysis['frames'].get('_rule')}: {text}"
                    r["verdict"] = "see pictures" if not blocked else f"blocked, empty or not shot: {', '.join(blocked)}"
            lines.append("seat frames (A): " + text)
        if getattr(self, "camera_lines", None):
            lines.append("seat cameras (C.seat_camera): " + "; ".join(f"{k}: {v}" for k, v in self.camera_lines.items()))
        bright = (analysis or {}).get("brightness") or {}
        if bright:
            lines.append("brightness of the battle's frames (mean luma of the centre, 0-255; below 45 too dark to judge a model): " +
                         ", ".join(f"{k} {v}" for k, v in bright.items()))
        if (analysis or {}).get("crops"):
            lines.append("close-ups cut: " + ", ".join(analysis["crops"]))
        lines.append("")
        lines.append("| item | expected | measured | verdict | picture |")
        lines.append("|---|---|---|---|---|")
        for r in table:
            cell = lambda s: str(s).replace("|", "/").replace("\n", " ")
            lines.append(f"| {r['item']} | {cell(r['expected'])} | {cell(r['measured'])} | {r['verdict']} | {r['picture']} |")
        text = "\n".join(lines)
        (self.dir / "crew_hire_summary.txt").write_text(text + "\n", encoding="utf-8")
        self.table = [r for r in self.table if r["item"] != "G"]       # the summary may be written again
        return text


# the seats' close frames (data/crew_cycle.json seat_frames): Malakai at the right rail, the left side's seat 1 (an ordinary crossbowman)
SEAT_FRAMES = ["mal_right", "mal_right_from_right", "mal_right_from_deck", "seat1_left"] + [f for s_, fr in SHOT_FRAMES.items() if s_ != "ap_crew_right_1" for f in fr]
# a frame is blocked when more than this share of its centre (24 px blocks) is darker than half the light of crew_hire_right's centre (the same
# battle's overview): run 20261115-091818's frames through the net 0.26-0.49, its clear frames 0.08-0.17
BLOCKED_SHARE, DARK_OF_REF = 0.22, 0.5
# a frame is empty when its centre has almost no detail (fog or sky; run 20261127-215653's crew_hire_firing_mal_right: luma 190, «clear» by
# darkness alone): the standard deviation of the centre's luma under EMPTY_STD, or (run 20261127-225138: crew_hire_firing_mal_right__aft_gap,
# pure fog at std 9.7, passed «clear» at dark share 0.0) the centre's detail under EMPTY_DETAIL: the mean of the game's edge filter (PIL
# FIND_EDGES) over the centre shrunk to a quarter. That run: the fog 5.4, a lens inside a shield 4.6 (seat1_left__out_low), every frame with a
# man in it 6.8 or more (the darkest, through the net, 6.8-7.5; the rest 8.7-20)
EMPTY_STD, EMPTY_DETAIL = 9, 6.0
# C: the click «Пусто» this long after the open, by the game's own timer (the panel's read time is 1000 ms)
CLICK_MS = 500
# H: the fight's hard limit in real seconds (the battle at speed 3): long enough for his first shot after the crew's (run 20261115-102045: the crew
# fired within 20 s of the attack); it ends 12 s after his first shot
FIGHT_LIMIT = 150
# the rail probe's window of fire after the crew's first shot, real seconds (the battle at speed 3: about 3 minutes of battle, 20+ reloads of his
# rifle); the fight's limit grows by it
PROBE_WINDOW = 75
# S4.6: the game's dilemma made by its own builder with two choices that change nothing (mc_cult_of_haendryk.lua makes its loan dilemma from it)
DILEMMA = "wh3_main_minor_cult_loan"


def parse_seat_report(text):
    """src/tww3_mtb_ammo.lua seat_report «seat=group:N ...» -> {seat: (group, N)}."""
    out = {}
    for m in re.finditer(r"(\S+)=(\S+):(\d+)", str(text or "")):
        out[m.group(1)] = (m.group(2), int(m.group(3)))
    return out


def dark_share(Image, path, t):
    im = Image.open(path).convert("L")
    w, h = im.size
    box = im.crop((int(w * .25), int(h * .2), int(w * .75), int(h * .78)))
    small = box.resize((max(1, box.width // 24), max(1, box.height // 24)), Image.BOX)
    hist = small.histogram()
    n = sum(hist)
    return round(sum(hist[:max(1, int(t))]) / n, 3) if n else None


def centre_std(Image, ImageStat, path):
    im = Image.open(path).convert("L")
    w, h = im.size
    return round(ImageStat.Stat(im.crop((int(w * .25), int(h * .2), int(w * .75), int(h * .78)))).stddev[0], 1)


def centre_detail(Image, ImageStat, path):
    from PIL import ImageFilter
    im = Image.open(path).convert("L")
    w, h = im.size
    c = im.crop((int(w * .25), int(h * .2), int(w * .75), int(h * .78)))
    c = c.resize((max(1, c.width // 4), max(1, c.height // 4)), Image.BOX)
    return round(ImageStat.Stat(c.filter(ImageFilter.FIND_EDGES)).mean[0], 2)


def is_empty(Image, ImageStat, path):
    """(empty?, std, detail) of a frame's centre (EMPTY_STD, EMPTY_DETAIL)."""
    std, detail = centre_std(Image, ImageStat, path), centre_detail(Image, ImageStat, path)
    return (std < EMPTY_STD or detail < EMPTY_DETAIL), std, detail


def choose_frames(run_dir, Image, ImageStat, label="crew_hire", names=None):
    """Each seat frame (deployment and fire): the first candidate (data/crew_cycle.json order) neither blocked by the rigging nor empty (fog, sky:
    EMPTY_STD), copied to the frame's own name; none such: the least dark one that is not empty, verdict «blocked» (or «empty» when every one is).
    Candidates C.seat_camera refused (misplaced, occluded by another man) are named, not shot. -> {frame: {candidates, empty, chosen, verdict}}.
    label: the battle's label (the pictures <label>_<frame>__<candidate>.png, <label>_firing_…; the light's reference <label>_right.png); names:
    the frames (SEAT_FRAMES by default; tools/tests/crew_places_session.py its own)."""
    import shutil as sh
    spec = json.loads((REPO / "data" / "crew_cycle.json").read_text(encoding="utf-8")).get("seat_frames") or {}
    names = SEAT_FRAMES if names is None else names
    ref = run_dir / f"{label}_right.png"
    if ref.exists():
        im = Image.open(ref).convert("L")
        w, h = im.size
        t = DARK_OF_REF * ImageStat.Stat(im.crop((int(w * .25), int(h * .2), int(w * .75), int(h * .78)))).mean[0]
        how = f"darker than {round(t)} (half of {label}_right's centre)"
    else:
        t, how = 28, f"darker than 28 (no {label}_right.png)"
    out = {"_rule": f"misplaced: the camera not where C.seat_camera's geometry wants it (not shot); occluded: another man of the barge on the line to "
                    f"him (not shot); blocked: more than {BLOCKED_SHARE} of the centre's 24 px blocks {how}; empty: the centre's luma deviates less than "
                    f"{EMPTY_STD} or its detail (edges of the centre at a quarter size) is under {EMPTY_DETAIL} (fog, sky, a lens inside a shield)"}
    # the camera lines of the battle (tools/crew_cycle.py Session.seat_shots): a candidate the geometry refused says «misplaced»
    path = run_dir / "seat_cameras.json"
    cams = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for prefix in (label, f"{label}_firing"):
        for name in names:
            order = [c["c"] for c in (spec.get(name) or {}).get("candidates", [])]
            lines = (cams.get(prefix) or {}).get(name) or []
            misplaced = [l.split(":", 1)[0] for l in lines if ": misplaced" in l]
            occluded = [l.split(":", 1)[0] for l in lines if ": occluded" in l]
            got = {c: dark_share(Image, run_dir / f"{prefix}_{name}__{c}.png", t) for c in order if (run_dir / f"{prefix}_{name}__{c}.png").exists()}
            empty = {c: is_empty(Image, ImageStat, run_dir / f"{prefix}_{name}__{c}.png") for c in got}
            empty = {c: f"std {v[1]}, detail {v[2]}" for c, v in empty.items() if v[0]}
            key = f"{prefix}_{name}"
            if not got:
                out[key] = {"candidates": {}, "chosen": None, "misplaced": misplaced, "occluded": occluded,
                            "verdict": "occluded" if occluded and not misplaced else ("misplaced" if misplaced else "not shot")}
                continue
            clear = [c for c in order if c in got and got[c] is not None and got[c] <= BLOCKED_SHARE and c not in empty]
            seen = [c for c in got if c not in empty] or list(got)
            chosen = clear[0] if clear else min(seen, key=lambda c: got[c] if got[c] is not None else 1)
            sh.copy2(run_dir / f"{prefix}_{name}__{chosen}.png", run_dir / f"{key}.png")
            out[key] = {"candidates": got, "empty": empty, "chosen": chosen, "misplaced": misplaced, "occluded": occluded,
                        "verdict": "clear" if clear else ("empty" if chosen in empty else "blocked")}
    return out


def probe_cause(fires):
    """The rail probe's verdict (PROBE, the shipped seat «ship», the right control «ctl»): fires {tag: True (counted shots AND the aim pose) | False
    (no shot, or shots in the stand pose) | None (not judged)} -> (cause, what it means). The pose has no reading from memory (memreader exposes
    no man's animation; a blind pointer walk inside the one battle could crash it), so «fires» comes from the shots and the look of the frames at
    the seat's own shot (<run>/probe_look.json, written by whoever judged the pictures: {seat: "aim" | "stand"}). Since run 20261128-004857: ship =
    the shipped row (flag OFF) on his own seat ap_crew_right_1, h = the old row (flag ON, the same weapon) on ap_crew_right_3; the older runs' tags
    (b, g, bg, bt) go to probe_cause_20261128."""
    if "h" not in fires:
        return probe_cause_20261128(fires)
    if not fires.get("ctl"):
        return "not measured", "the right side's control crossbowman did not aim and fire: the enemy was not on the right in range (C.order_side)"
    if fires.get("ship") is None or fires.get("h") is None:
        return "not judged", "a seat without a look (probe_look.json) or without its frames"
    ship, h = fires["ship"], fires["h"]
    if ship and not h:
        return "hero flag", ("the flag alone stops the aim (h: the same row and weapon, flag on, stands; his seat with it off aims): the shipped "
                             "row (flag off) is right")
    if ship and h:
        return "neither", ("his seat aims with the flag off and the flag on another seat aims too: last run's standing was the old weapon (volley 1 "
                           "bullet) together with the flag, or chance; the shipped row aims, keep it")
    if not ship and h:
        return "seat", ("his own seat ap_crew_right_1 stands although its row is the one that aims on ap_crew_right_3 (h, flag on, aims too): the "
                        "seat itself (its place, the rigging net over seats 0-1, the angle to the enemy); next: his row on ap_crew_right_2 / _3")
    return "flag and seat", ("both stand: the flag stops the aim on ap_crew_right_3 (bg aimed there with it off in run 20261128-004857) and his own "
                             "seat stands even without it: the seat too")


def probe_cause_20261128(fires):
    """The verdict of runs 20261128-000326 and -004857 (tags ship = his row with volley 1 and the flag, b, g, bg, bt)."""
    if not fires.get("ctl"):
        return "not measured", "the right side's control crossbowman did not aim and fire: the enemy was not on the right in range (C.order_side)"
    if any(fires.get(t) is None for t in ("ship", "b", "g", "bg", "bt")):
        return "not judged", "a seat without a look (probe_look.json) or without its frames"
    ship, b, g, bg, bt = (fires[t] for t in ("ship", "b", "g", "bg", "bt"))
    if ship and not bg and not g:
        return "volley", ("his volley of 3 keeps any man on the lower deck out of the aim pose (g: a crossbowman with it, bg: his body with it); "
                          "volley 1 fixes it")
    if ship and not bg and g:
        return "volley on his body", "volley 3 stops only his body (bg), a crossbowman fires it (g); volley 1 fixes his seat"
    if ship:
        return "fixed, cause other than the volley", ("his seat aims with volley 1 although volley 3 aims too on g and bg: the hero flag (on on his "
                                                      "seat only) or chance; compare the frames")
    if b and bt and g and bg:
        return "hero flag or seat", ("every probe seat aims (b, g, bg with his rifle and volley 3, bt) and only his own row stands: what it has and "
                                     "bg lacks is the hero flag and the seat ap_crew_right_1 (run 20261128-004857; the next probe separates them)")
    if not b and not bt:
        return "body", ("his body on the lower deck stands whatever it holds (b: the crossbow, bt: the thunderers' rifle): his definition "
                        "(mtb_v_malakai_rail: props, slot order without a shield slot, scale 1.15), not his weapon")
    if b and bt and not g:
        return "weapon row", ("his on-foot rifle stops even a crossbowman (g) and volley 1 did not help (ship): another field of his bullet "
                              "or of his weapon")
    if b and bt and g:
        return "body with his weapon / hero", ("each half fires alone (b, g) and his body fires a stock rifle (bt): only his body WITH his weapon "
                                               "stands; volley 1 did not help: the hero flag of his row")
    return "mixed", f"no single cause fits: {fires}"


def probe_verdict(run_dir):
    """<run>/probe_table.json (the battle's seats, rows, weapons, shots, frames) and <run>/probe_look.json (the eye's «aim» / «stand» per seat, may be
    missing) -> {table, look, cause, means}."""
    run_dir = Path(run_dir)
    table = json.loads((run_dir / "probe_table.json").read_text(encoding="utf-8"))
    look_path = run_dir / "probe_look.json"
    look = json.loads(look_path.read_text(encoding="utf-8")) if look_path.exists() else {}
    fires = {}
    for row in table["rows"]:
        seen = look.get(row["seat"])
        fires[row["tag"]] = None if seen is None else bool(row["shots"] and seen == "aim")
    cause, means = probe_cause(fires)
    return {"table": table["rows"], "look": look or "none yet: write probe_look.json {seat: aim|stand} from the frames, then _analyse again",
            "cause": cause, "means": means}


def analyse(run_dir, label="crew_hire", names=None):
    """py -3.10 (PIL): the close-ups the session asked for (shots.json crops: <name>_<suffix>.png, twice the size), the seats' frames chosen among
    their candidates (blocked by the rigging or clear) and the brightness of the battle's frames (mean luma of the centre half): <run>/analysis.json.
    label, names: the battle's label and its seat frames (choose_frames)."""
    run_dir = Path(run_dir)
    out = {"crops": [], "brightness": {}}
    try:
        from PIL import Image, ImageStat
    except ImportError:
        out["error"] = "no PIL"
        return out
    out["frames"] = choose_frames(run_dir, Image, ImageStat, label, names)
    if (run_dir / "probe_table.json").exists():
        out["probe"] = probe_verdict(run_dir)
    shots = json.loads((run_dir / "shots.json").read_text(encoding="utf-8")) if (run_dir / "shots.json").exists() else {}
    for name, s in shots.items():
        png = run_dir / f"{name}.png"
        k = s.get("ui_scale_effective") or 1
        if not png.exists():
            continue
        im = Image.open(png)
        for suffix, c in (s.get("crops") or {}).items():
            kk = 1 if c.get("units") == "game" else k
            box = [max(0, round(c["x"] * kk)), max(0, round(c["y"] * kk)), min(im.width, round((c["x"] + c["w"]) * kk)), min(im.height, round((c["y"] + c["h"]) * kk))]
            if box[2] > box[0] and box[3] > box[1]:
                part = im.crop(box)
                part.resize((part.width * 2, part.height * 2), Image.NEAREST).save(run_dir / f"{name}_{suffix}.png")
                out["crops"].append(f"{name}_{suffix}.png")
    for png in sorted(run_dir.glob(f"{label}_*.png")):
        if png.stem.endswith(tuple(f"_{x}" for x in ("hud", "foot", "raze", "window", "upkeep", "bonus"))) or "__" in png.stem:
            continue
        im = Image.open(png).convert("L")
        w, h = im.size
        centre = im.crop((w // 4, h // 4, 3 * w // 4, 3 * h // 4))
        out["brightness"][png.name] = round(ImageStat.Stat(centre).mean[0])
    (run_dir / "analysis.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ---------------------------------------------------------------- the fake game (dry run; py -3.10, lupa) ----------------------------------------------------------------

# After ship_panel's fake campaign: its stand-in of the old crew module replaced by the REAL one of the session pack (its data generated by the build),
# with what the module reads of the campaign; its memory write is a recorder (no memreader in the fake), as tools/crew_bridge_offline.py's.
FAKE_CREW = r"""
local f = cm:get_faction()
local m = f:character_list():item_at(0)
local mf = m:military_force()
local bundles, svr, ready = {}, {}, {}
f.is_human = function() return true end
f.military_force_list = function() return {num_items = function() return 1 end, item_at = function() return mf end} end
m.has_ancillary = function() return true end
mf.has_effect_bundle = function(_, b) return bundles[b] == true end
cm.apply_effect_bundle_to_force = function(_, b) bundles[b] = true end
cm.remove_effect_bundle_from_force = function(_, b) bundles[b] = nil end
cm.show_message_event = function() end
core.svr_save_string = function(_, k, v) svr[k] = v end
core.svr_load_string = function(_, k) return svr[k] end
ModLog = function() end
tww3_mtb_campaign.when_ready = function(cb) ready[#ready + 1] = cb end
tww3_mtb_campaign.find_malakai = function() return m end
core:remove_listener('fake_old_crew_turn')
fake_crew_writes = 0
local crew_src
function fake_load_crew(src)
  crew_src = src or crew_src
  ready = {}
  tww3_mtb_crew = nil
  local fn = assert(loadstring(crew_src, '@tww3_mtb_crew.lua'))
  fn()
  local C = tww3_mtb_crew
  C.apply = function()
    fake_crew_writes = fake_crew_writes + 1
    local plan = C.seat_plan()
    -- a break may leave some seats as the last write had them (place_stock: the write skips a place's seats)
    -- (the written seats outlive the module's reload after a battle, as the game's seat list does: fake_last_plan)
    if fake_skip_seats and fake_last_plan then for s in pairs(fake_skip_seats) do plan[s] = fake_last_plan[s] end end
    -- a break may write every seat's row without its bonus code while the bonus buildings stand (s5_unboosted: the stage-5 rows not taken)
    if fake_unboost then
      local sub = string.sub_lua or string.sub
      local codes = {}
      for _, g in ipairs({'rifles', 'cannons', 'bombs', 'cupolas'}) do
        local ok, code = pcall(C.boost_code, g)
        if ok and type(code) == 'string' and code ~= '' then codes[#codes + 1] = '_' .. code end
      end
      for s, r in pairs(plan) do
        for _, tail in ipairs(codes) do
          if #r > #tail and sub(r, #r - #tail + 1) == tail then plan[s] = sub(r, 1, #r - #tail); break end
        end
      end
    end
    C.last_plan, fake_last_plan = plan, plan
    -- the hull's mount row the write would point the land unit at (src/tww3_mtb_crew.lua write_mounts: its rule over get()), what the game's
    -- memory then holds (crew_hire_session.lua I.hull_read); a break may hold it (hull_stuck: the first write's hull stays)
    local cfg, choice = C.config(), C.get()
    if not (fake_hull_stuck and fake_hull_code) then
      fake_hull_code = (choice.harpoon == cfg.groups.harpoon.start and 'n' or 'h') .. (choice.cannons == 'none' and 'c' or '')
        .. ((choice.bombs == 'none' or choice.bombs == 'empty') and 'b' or '')
    end
    core:svr_save_string('mtb_crew_ammo_mod', tostring(C.ammo_mod()))
    -- stage 5: each group's percent as the real apply writes it (src/tww3_mtb_crew.lua), or the fake battle falls back to the old multiplier
    core:svr_save_string('mtb_crew_ammo_pct', 'pct;' .. C.ammo_pct())
    C.status = 'applied'
    return true
  end
  for _, cb in ipairs(ready) do cb() end
  return tostring(C.status) .. ', writes ' .. fake_crew_writes
end
function fake_restart_crew() return fake_load_crew(nil) end

-- 15.11 afternoon: what the session's new steps read in the game, as the fake has it
local U = getmetatable(core:get_ui_root())
U.SetTooltipText = function(self, t) self._tip = t end
U.GetTooltipText = function(self) return self._tip or '', '' end
local root = core:get_ui_root()
-- the HUD's ring of buttons the mod's button lives in (src/tww3_mtb_crew_ui.lua refresh_button)
local docker = UIComponent(find_uicomponent(root, 'hud_campaign'):CreateComponent('faction_buttons_docker', 'x'))
UIComponent(docker:CreateComponent('button_group_management', 'x'))
local function make(parent, id, visible) local u = UIComponent(parent:CreateComponent(id, 'x')); if visible == false then u:SetVisible(false) end; return u end
-- the game's real-time callbacks after their delay (C: the click 500 ms after the open must come BEFORE the panel's read time of 1000 ms): a
-- fake_tick is 100 ms (the driver's sleep makes a tick per 100 ms); a callback runs at the first tick at or after its time, in the order of its time
do
  local tm, old_tick, now_ms, later = core:get_tm(), fake_tick, 0, {}
  tm.real_callback = function(self, fn, ms, name) later[#later + 1] = {fn = fn, due = now_ms + (tonumber(ms) or 0), name = name} end
  local remove = tm.remove_real_callback
  tm.remove_real_callback = function(self, name)
    for i = #later, 1, -1 do if later[i].name == name then table.remove(later, i) end end
    return remove(self, name)
  end
  fake_tick = function()
    local n = old_tick()
    now_ms = now_ms + 100
    local due, keep = {}, {}
    for _, c in ipairs(later) do if c.due <= now_ms then due[#due + 1] = c else keep[#keep + 1] = c end end
    later = keep
    table.sort(due, function(a, b) return a.due < b.due end)
    for _, c in ipairs(due) do pcall(c.fn); n = n + 1 end
    return n
  end
end
-- the game's UIComponent walk (ChildCount, Find(i)) for the session's walk of the events panel (tools/tests/crew_hire_session.lua)
U.ChildCount = function(self) return #self._kids end
U.Find = function(self, i)
  if type(i) == 'number' then local k = self._kids[i + 1]; return k and k._addr or nil end
  for _, k in ipairs(self._kids) do if k._id == i then return k._addr end end
end
-- the game's events panel as run 20261115-091818 showed it: ONE component for every message, hidden while none is queued, holding SEVERAL
-- components named button_accept and choice_button, most of them in hidden layouts and found by name BEFORE the tick of a plain message
-- (events > event_layouts > dilemma_active > choice_button (x2); > mission_active > mission_complete > footer > button_accept; > incident_active;
-- events > button_set > accept_holder > button_accept). A click on a hidden component does nothing; the tick answers the message on the screen and
-- the next queued one comes. The ui manager's flag is the game's (lib_campaign_ui.lua is_event_panel_open: the panel open and events Visible)
local events = make(root, 'events', false)
local layouts = make(events, 'event_layouts')
local dl = make(layouts, 'dilemma_active', false)
make(dl, 'choice_button'); make(dl, 'choice_button')
make(make(make(make(layouts, 'mission_active', false), 'mission_complete'), 'footer'), 'button_accept')
local incident_layout = make(layouts, 'incident_active', false)
local incident_text = make(incident_layout, 'dy_title')
local tick_set = make(events, 'button_set')
local tick = make(make(tick_set, 'accept_holder'), 'button_accept')
-- an incident by script comes LARGE (run 20261127-225138: layout incident_large, no tick): its footer's button_ok closes the panel, the tick hidden
local large = make(layouts, 'incident_large', false)
local large_ok = make(make(make(large, 'background'), 'footer'), 'button_ok')
make(find_uicomponent(large, 'background', 'footer'), 'text_button', false)
local queue = {}
fake_dilemma_keys = {}         -- a queued message that is a dilemma (its layout, its visible choices; CampaignUI says it waits for an answer)
fake_large_keys = {}           -- a queued message that is a large incident (its layout incident_large, its footer's button_ok)
-- the game's order (run 20261127-215653, the mod's log): the events panel shown, then PanelOpenedCampaign 'events'; gone, PanelClosedCampaign 'events'
local was_on = false
local function show()
  local on = #queue > 0
  local dilemma = on and fake_dilemma_keys[queue[1]] == true
  local big = on and not dilemma and fake_large_keys[queue[1]] == true
  events:SetVisible(on); incident_layout:SetVisible(on and not dilemma and not big); dl:SetVisible(dilemma)
  large:SetVisible(big); tick_set:SetVisible(on and not dilemma and not big)
  if on then incident_text:SetStateText(queue[1]) end
  if on ~= was_on then
    was_on = on
    fake_fire(on and 'PanelOpenedCampaign' or 'PanelClosedCampaign', nil, {string = 'events', component = events._addr})
  end
end
fake_events_queue = queue
function fake_push_event(key) queue[#queue + 1] = key; show() end
CampaignUI.DoesEventTypeRequireResponse = function() return #queue > 0 and fake_dilemma_keys[queue[1]] == true end
-- the game's dilemma builder (mc_cult_of_haendryk.lua): the custom dilemma is a queued message with a dilemma's layout and DilemmaIssuedEvent
local payload = {text_display = function() end, clear = function() end}
cm.create_payload = function() return payload end
cm.create_dilemma_builder = function(self, key) return {key = key, add_choice_payload = function() end} end
cm.launch_custom_dilemma_from_builder = function(self, d, faction)
  fake_dilemma_keys[d.key] = true
  fake_push_event(d.key)
  fake_fire('DilemmaIssuedEvent', nil, {dilemma = function() return d.key end, faction = function() return f end})
end
core:add_listener('fake_dilemma_choice', 'ComponentLClickUp', function(c) return c.string == 'choice_button' end, function(c)
  local ok, b = pcall(UIComponent, c.component)
  if not (ok and b and b:VisibleFromRoot() and #queue > 0 and fake_dilemma_keys[queue[1]]) then return end
  table.remove(queue, 1); show()
end, true)
-- the units panel of a selected character (ui/campaign ui/units_panel.twui.xml): its tab group with the army's tab and the stock horde tab of
-- buildings, the horde's slots under it while that tab is the selected one; a selection shows the stock tab again (run 20261104-191708) and the
-- game says CharacterSelected; each tab's click selects it
local units = make(root, 'units_panel')
local main = make(units, 'main_units_panel')
local tabs = make(main, 'tabgroup')
local tab_army = make(tabs, 'tab_army'); tab_army:SetState('selected')
local tab_horde = make(tabs, 'tab_horde_buildings'); tab_horde:SetState('active')
local slot_list = make(main, 'horde_slot_list', false)
local function select_tab(t)
  tab_army:SetState(t == tab_army and 'selected' or 'active'); tab_horde:SetState(t == tab_horde and 'selected' or 'active')
  slot_list:SetVisible(t == tab_horde)
end
core:add_listener('fake_units_tabs', 'ComponentLClickUp', function(c) return c.string == 'tab_army' or c.string == 'tab_horde_buildings' end, function(c)
  local ok, b = pcall(UIComponent, c.component)
  if ok and b and b:VisibleFromRoot() then select_tab(b) end
end, true)
-- the army's recruitment (the game's window, В7 (а)): its button under the units panel, the window with a recruitable card; the card's click
-- queues the unit for its price (the fake's guess: 400; the game's answer is S4.3's)
local rbtn = make(make(main, 'button_group_army'), 'button_recruitment'); rbtn:SetState('active')
local rpanel = make(root, 'units_recruitment', false)
make(make(rpanel, 'listview'), 'wh_main_dwf_inf_miners_0_recruitable')
core:add_listener('fake_recruit', 'ComponentLClickUp', function(c) return c.string == 'button_recruitment' or c.string == 'wh_main_dwf_inf_miners_0_recruitable' end, function(c)
  if c.string == 'button_recruitment' then rpanel:SetVisible(true) elseif rpanel:Visible() then cm:treasury_mod('wh3_dlc25_dwf_malakai', -400) end
end, true)
local ccc = common.call_context_command
common.call_context_command = function(obj, id, expr)
  if type(expr) == 'string' and expr == 'SelectAndZoom(false)' then
    tab_horde:SetVisible(true)
    fake_fire('CharacterSelected', nil, {character = function() return m end})
    return
  end
  return ccc(obj, id, expr)
end
local uim0 = cm.get_campaign_ui_manager
fake_event_flag = nil          -- a break may hold the ui manager's flag (stale_blocker)
cm.get_campaign_ui_manager = function()
  local u = uim0()
  u.is_event_panel_open = function() if fake_event_flag ~= nil then return fake_event_flag end; return events:Visible() end
  u.is_panel_open = function(self, name) if name == 'events' then return events:Visible() end; local p = find_uicomponent(root, name); return p and p:Visible() or false end
  return u
end
fake_incidents = {}
cm.trigger_incident = function(self, faction, key, now)
  if not fake_incidents[key] then return false end
  -- the game's order: IncidentOccuredEvent first, then its message (the events panel and PanelOpenedCampaign 'events', in show)
  fake_large_keys[key] = true
  fake_fire('IncidentOccuredEvent', nil, {string = key, dilemma = function() return key end, faction = function() return f end})
  fake_push_event(key)
  return true
end
core:add_listener('fake_events_large_ok', 'ComponentLClickUp', function(c) return c.string == 'button_ok' or c.string == 'text_button' end, function(c)
  local ok, b = pcall(UIComponent, c.component)
  if not (ok and b and b == large_ok and b:VisibleFromRoot() and #queue > 0 and fake_large_keys[queue[1]]) then return end
  table.remove(queue, 1); show()
end, true)
core:add_listener('fake_events_accept', 'ComponentLClickUp', function(c) return c.string == 'button_accept' end, function(c)
  local ok, b = pcall(UIComponent, c.component)
  if not (ok and b and b == tick and b:VisibleFromRoot()) then return end       -- a hidden button_accept: nothing happens
  table.remove(queue, 1); show()
end, true)
-- the game's turn start may open with a message (the game's real order for C: answered before the panel can open, then the first open's report)
fake_turn_events = {}
core:add_listener('fake_turn_start_events', 'FactionTurnStart', function(c) return c:faction():name() == 'wh3_dlc25_dwf_malakai' end, function()
  local key = fake_turn_events[cm:turn_number()]
  if key then fake_push_event(key) end
end, true)
-- the stock HUD buttons and their stock full-screen panels (each opened over the message here: the fake's guess, the game's answer is B.2's fact)
local docker0 = find_uicomponent(root, 'hud_campaign', 'faction_buttons_docker')
local stock_buttons = {button_technology = 'technology_panel', button_missions = 'objectives_screen'}
make(docker0, 'button_technology')
make(find_uicomponent(docker0, 'button_group_management'), 'button_missions')
local function stock_panel(name) local p = find_uicomponent(root, name); if not p then p = make(root, name, false) end; return p end
core:add_listener('fake_stock_buttons', 'ComponentLClickUp', function(c) return stock_buttons[c.string] ~= nil end, function(c)
  local p = stock_panel(stock_buttons[c.string]); p:SetVisible(not p:Visible())
end, true)
CampaignUI.ClosePanel = function(name) local p = find_uicomponent(root, name); if p then p:SetVisible(false) end end
-- the game's refund of a dismantle when the building goes (campaign_variables building_dismantle_recoup_multiplier_when_full_health 0.6 of the
-- level's price, rounded down: the fake's rule, the question the session asks the game) and the faction's income (none in the fake)
fake_costs = {}
core:add_listener('fake_refund', 'CharacterHordeBuildingDemolished', true, function(c)
  local ok, k = pcall(function() return c:building() end)
  local cost = ok and fake_costs[k]
  if cost then cm:treasury_mod('wh3_dlc25_dwf_malakai', math.floor(cost * 0.6)) end
end, true)
f.command_queue_index = function() return 3 end
local gcv = common.get_context_value
common.get_context_value = function(obj, id, expr)
  if obj == 'CcoCampaignFaction' then
    if expr == 'Income' then return 0 end
    if expr == 'TreasuryAmount' then return f:treasury() end
    return nil
  end
  return gcv(obj, id, expr)
end
-- the mod's own HUD button and its handlers: the REAL src/tww3_mtb_crew_ui.lua of the session pack (its switch on) in place of the stand-in;
-- started after the crew module, as the game's first tick starts both
local ui_ready = {}
function fake_load_ui(src)
  local keep = tww3_mtb_campaign.when_ready
  tww3_mtb_campaign.when_ready = function(cb) ui_ready[#ui_ready + 1] = cb end
  local fn = assert(loadstring(src, '@tww3_mtb_crew_ui.lua'))
  fn()
  tww3_mtb_campaign.when_ready = keep
  return tostring(tww3_mtb_crew_ui.NEW_SHIP_PANEL)
end
function fake_start_ui() for _, cb in ipairs(ui_ready) do cb() end; return #ui_ready end
"""


# --break for the fake (py -3.10 tools/tests/crew_hire_session.py _fake CONFIG --break NAME; also crew_cycle.py session crew_hire --dry-run --break NAME):
# the mod broken on purpose: the session must FAIL the step named here. Lua run in the fake before the first step, or a change of the pack's tables.
BREAKS = {
    # the panel does not close when the turn ends: its turn end listener is never added (the fake has no other faction's turn for the watch)
    "panel_stays": ("turn_hire", r"""
local add = core.add_listener
core.add_listener = function(self, name, ...) if name == 'tww3_mtb_ship_turn_end' then return end; return add(self, name, ...) end
"""),
    # Malakai's rail rows and the helm crew's row swap their variants, every row name kept (tools/seat_models.py swap_malakai_variants)
    "swap_models": ("battle", None),
    # the event message is not dismissed (the tick does nothing, as the hidden button_accept did in run 20261115-091818): «moment» must fail as the
    # session's own failure to answer it, and every later step that needs the screen must say «precondition failed», not fail deep in a click
    "event_stays": ("moment", "core:remove_listener('fake_events_accept'); core:remove_listener('fake_events_large_ok')\n"),
    # the message is answered and gone from the screen, but the ui manager's flag the mod's blocker reads stays set: «moment» must say «MOD: stale
    # blocker» (a defect of the mod's rule, not of the session), the later steps the same as their precondition
    "stale_blocker": ("moment", r"""
local trig = cm.trigger_incident
cm.trigger_incident = function(...) local r = trig(...); if r then fake_event_flag = true end; return r end
"""),
    # 9b344ba's rifle gone: Malakai's rail rows lose their weapon in the pack's tables (battle_entity_stats none, every name kept): H must fail from
    # the men's weapons in battle memory (the fake's men: the seat plan over the pack's tables), not from a row's name
    "no_rail_weapon": ("battle", None),
    # the stock horde tab comes back: the screen's watch never runs (its 100 ms timer and its listeners are not added), the game shows the tab with
    # every selection of Malakai: S4.1 must fail
    "tab_back": ("tab", r"""
local add = core.add_listener
core.add_listener = function(self, name, ...) if name == 'tww3_mtb_ship_horde_selected' or name == 'tww3_mtb_ship_horde_panel' then return end; return add(self, name, ...) end
local tm = core:get_tm()
local rep = tm.repeat_real_callback
tm.repeat_real_callback = function(self, fn, ms, name) if name == 'mtb_ship_horde_tab' then return end; return rep(self, fn, ms, name) end
"""),
}
# what the failing step must say for these breaks; and no cascade: every later step that fails says «precondition failed»
BREAK_SAYS = {"event_stays": "could not dismiss", "stale_blocker": "MOD: stale blocker", "no_rail_weapon": "FAIL ap_crew_right_1: his man carries",
              "tab_back": "FAILED: the tab back"}
# the fake's turn start with a message of its own: turn 5, the turn after turn end 4 (turn_lose): C must answer it, then open by the HUD
FAKE_TURN_EVENTS = {5: "fake_turn_start_message"}


def fake_main(config_path, broken=None):
    import game_lua_env as genv
    import seat_models
    from lupa import lua51
    use_own_pack()
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    rt = lua51.LuaRuntime(unpack_returned_tuples=True)
    load = rt.eval("function(s, name) local f, err = loadstring(s, name); return f ~= nil, err end")
    for name, text in (("the sent chunk", ch_lib() + "\nreturn 1"), ("fake game", pp.FAKE_GAME), ("fake campaign", ss.FAKE_CAMPAIGN), ("fake crew", FAKE_CREW)):
        ok, err = load(text, name)
        print(f"syntax {name}: {'ok' if ok else err}")
        if not ok:
            return 2
    rt.execute(pp.FAKE_GAME)
    rt.execute(ss.FAKE_CAMPAIGN)
    rt.execute(FAKE_CREW)
    files = ss.pack_files_now()
    for n in ss.ALL_MODULES:
        rt.globals().fake_files[f"script/campaign/tww3_mtb/{n}.lua"] = files[ss.FOLDER + n + ".lua"].decode("utf-8")
    for key in cfg["crew"]["incidents"]:
        rt.globals().fake_incidents[key] = True
    for key, cost in cfg["crew"]["costs"].items():
        rt.globals().fake_costs[key] = cost
    for turn, key in FAKE_TURN_EVENTS.items():
        rt.globals().fake_turn_events[turn] = key
    if broken:
        step, lua = BREAKS[broken]
        if lua:
            rt.execute(lua)
        print(f"fake BROKEN on purpose: {broken} (the step that must fail: {step})")
    removed, lacks = genv.apply(rt)
    print(f"the game's Lua emulated (tools/game_lua_env.py): UTF-8 string.find/sub/len, removed {removed or 'nothing'}")
    conf = rt.execute(files[ss.FOLDER + "tww3_mtb_ship_config.lua"].decode("utf-8"))
    rt.globals().fake_set_levels(conf.levels)
    # the mod's first tick: the HUD's panel module (the real one, switch on) and the crew module (the real one): its bridge starts the screen
    print("the HUD's panel module, switch:", rt.globals().fake_load_ui(files[ss.CREW_UI].decode("utf-8")))
    print("first tick, the crew module:", rt.globals().fake_load_crew(files[CREW].decode("utf-8")), "| the HUD's panel started:", rt.globals().fake_start_ui())
    # the fake's battle: the men a battle would read are the crew module's seat plan with the pack's rows' variants (the break swaps them)
    layouts = json.loads((REPO / "data" / "db_layouts.json").read_text(encoding="utf-8")) | json.loads((REPO / "data" / "weapon_layouts.json").read_text(encoding="utf-8"))
    tables = seat_models.pack_tables(files, layouts, ("battle_personalities", "variants", "battle_entity_stats", "missile_weapons"))
    mk = cfg["crew"]["malakai"]
    if broken == "swap_models":
        seat_models.swap_malakai_variants(tables, [f"mtb_bp_malakai_rail_{side}" for side in mk["seats"]], mk["helm_crew"])
    if broken == "no_rail_weapon":
        seat_models.break_rail_weapon(tables, [f"mtb_bp_malakai_rail_{side}" for side in mk["seats"]])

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
    s = CrewHireSession(cfg, transport, session, run_dir, fake=True)
    s.fake_variants = {r["key"]: r.get("variant") for r in tables.get("battle_personalities", [])}
    # the weapon a seat's man carries in the battle (C.men's w=): the row's stats -> its primary missile weapon, as the pack's tables have them
    # (a stock row of the game, not in the pack: «?»)
    stats = {r["key"]: r for r in tables.get("battle_entity_stats", [])}
    s.fake_weapons = {}
    for r in tables.get("battle_personalities", []):
        st = r.get("battle_entity_stats")
        s.fake_weapons[r["key"]] = "-" if not st else ((stats.get(st) or {}).get("primary_missile_weapon") or ("no_missile" if st in stats else "?"))
    how = s.run()
    log = rt.globals().fake_log
    (run_dir / "tww3_mtb_log.txt").write_text("\n".join(str(log[i]) for i in range(1, len(log) + 1)) + "\n", encoding="utf-8")
    print(s.summary(how, analyse(run_dir)))
    bad = [no for no, r in s.results.items() if r["status"] in ("failed", "timeout")]
    differs = [no for no, r in s.results.items() if r["status"] == "differs"]
    print("fake run:", how, "| steps failed:", bad or "none", "| differ:", differs or "none", "| folder", run_dir)
    if broken:
        step = BREAKS[broken][0]
        rec = s.results.get(step, {})
        caught = rec.get("status") == "failed"
        note = ""
        if broken in BREAK_SAYS:
            says = BREAK_SAYS[broken] in str(rec.get("answer"))
            names = list(s.results)
            later = names[names.index(step) + 1:] if step in names else []
            cascade = [no for no in later if s.results[no]["status"] in ("failed", "timeout") and "precondition failed" not in str(s.results[no]["answer"])]
            prec = [no for no in later if "precondition failed" in str(s.results[no]["answer"])]
            # the message breaks leave the game's window up: the later steps that need the screen must each say «precondition failed»
            caught = caught and says and ((not cascade and bool(prec)) if broken in ("event_stays", "stale_blocker") else True)
            note = (f"; it says «{BREAK_SAYS[broken]}»: {says}; later steps reporting their own precondition: {prec or 'none'}; a cascade (failed deep "
                    f"inside instead): {cascade or 'none'}")
        print(f"broken {broken}: " + (f"the dry run FAILS as it must: step {step} failed{note}" if caught else
                                      f"NOT CAUGHT: step {step} is {rec.get('status')}{note}: the dry run would pass a broken mod"))
        return 1 if caught else 0
    return 1 if bad or differs or how != "completed" else 0


# ---------------------------------------------------------------- the launch ----------------------------------------------------------------

def session_main(argv):
    import run_game as rg
    rb = rg.rb
    busy = rb.busy_reasons
    rb.busy_reasons = lambda: [r for r in busy() if r != "docker containers are running"]
    rg.PACK_DIR = PACK
    return rg.main(argv)


def plan_text(args, limit):
    res = "1280x720" if args.small else "1920x1080"
    return "\n".join([
        "launch plan:",
        f"  1. {sys.executable} {Path(__file__).name} _session --label crew_hire --timeout {limit + 120} --packs harness campaign --user-mods memreader_plus.pack"
        + ("" if args.small else " --set x_res=1920 y_res=1080"),
        f"     -> tools/run_game.py: lock {sg.LOCK} = «mtb, начало HH:MM»; packs from {PACK} (the switch on); our mod list; used_mods.txt only read;",
        f"        low graphics, windowed {res}, Normal difficulty, RTX checked; no focus, under other windows (focus guard); the user's folders put back.",
        "  2. main menu -> new campaign wh3_dlc25_dwf_malakai, the end turn button, peace with everyone, events accepted.",
        pp.skip_intro_plan(getattr(args, "skip_intro", True)),
        "  3. census, smoke (ship_panel's helpers and this session's, canary after each); load the screen by the switch; the bridge attached (else ABORT);",
        "     the hull II ordered (points and gold by script when short); turn end 1 (the barge, Malakai on it); the dummies and the gun ports stood by",
        "     script (idle force, no construction in a slot), the beer hall ordered; turn end 2 (the places; the bare bay and the boost in the old",
        "     module); crossbows hired by the picker's card (gold once, the seats unchanged); the order changed 4 times; Malakai to the right by the",
        "     plan's mark; save and read back;",
        "     E/F: the crossbows' unit window and the picker's upkeep line read back from the game's components (crops);",
        "     B.1: turn end 3 with the panel AND the picker open (a picture 2 s into the AI's turn: nothing of ours; the log's «closed: <why>»);",
        "     the order stands (11 crossbows at boost 1, Malakai at ap_crew_right_1, mtb_bp_helm_crew at the helm; upkeep once, by the model);",
        "     B.2 / S4.4: the new turn's dilemma/event left up (none: ONE stock incident without payload by script, the next key only if none was",
        "     heard): a dilemma: the HUD button inactive with its reason, its click and S.open refused (B.2); the stock buttons technology and",
        "     missions clicked over the message (a fact), closed by CampaignUI.ClosePanel; S4.4: with the event message up the HUD button is active,",
        "     the panel opens over it, the game's events panel is not shown while it is open, the cross closes it and the message is back; answered",
        "     by the VISIBLE path, then nothing up and no blocker («MOD: stale blocker» otherwise); S4.5 (was B.3): ONE incident with the panel and",
        "     the picker open: the panel STAYS, the message hidden within 0.5 s (the game's timer), back after the cross; S4.6: ONE dilemma by the",
        "     game's builder (wh3_main_minor_cult_loan, both choices text_display dummy_do_nothing) with the panel open: it closes, the button",
        "     inactive with the dilemma's reason, answered by its visible choice; S4.1: Malakai selected 3 times, his army's tab, the panel",
        "     opened/closed: the stock horde tab not shown, no slots on the screen (300 ms after each); S4.2: the watch off, the stock tab opened by",
        "     its click, the watch on: the army's tab selected; every later step first establishes its own precondition or says «precondition failed»;",
        "     ONE battle (A: men from memory: var=mtb_v_malakai_rail once at the right rail, mtb_v_helm_crew at the helm, no mtb_dwf_malakai_captain;",
        "     H: his man carries mtb_w_malakai_rail; the fight goes on until the ammunition module counts HIS first shot (at most 150 s, then 12 s),",
        "     the fire frames at that shot; the report's part «malakai rail <left>/90 shots N>0», the riflemen's part starts at the panel's number;",
        "     overview frames right, left, wheel_30, deck, helm_close; his three frames mal_right (aft_tent), mal_right_from_right (far_out),",
        "     mal_right_from_deck (deck_aft), seat1_left, placed from the men's own positions;",
        "     his seat ap_crew_right_1 the SHIPPED row (his on-foot rifle copy and bullet, volley 3 at 180, hero flag OFF), every other rifle seat",
        "     a plain crossbowman, ONE Malakai body; his three frames at HIS OWN counted shot after a settle of 1.2 s, a burst of three at a tenth",
        "     of the speed (judge _burst2 / _burst3); the hull: the land unit's mount row read from memory before the battle against the places",
        "     the panel draws (here «nb»: no harpoon, the bare gun ports, no bomb bays), frames hull_front and hull_below;",
        *(["     the rail probe ON (--option rail_probe=1): ap_crew_right_3 h: the OLD row (his body, the flag ON) with the same new rifle;",
            "     ap_crew_right_2 the control; the barge keeps the enemy abeam on its right at 90 m (C.order_side), 75 s of fire; probe_table.json;"]
          if getattr(args, "rail_probe", False) else []),
        "     centre_high and",
        "     centre_side at deployment (the unit's own man at the barge's centre); L: the lord read at deployment and after the fight (alive,",
        "     commanding, a character, abilities, HP) against run 20261128-004857, after the battle Malakai not wounded and with his force;",
        "     the analysis drops a blocked or empty (no detail: fog) candidate; E: the start ammunition against the panel's);",
        "     the campaign Lua again; D: «Манекен» demolished by the panel's round button (the game's refund on the slot, the tooltip, the",
        "     treasury), the panel closed; C/D: turn end 4: the turn start's messages answered, the HUD's «!», the first open BY THE HUD'S HANDLER",
        "     (FAILED if it does not open with nothing in the way), its foot (the crossbows leaving), «Пусто» by the game's timer 0.5 s after the open",
        "     in the same call (late: «not measured»), again 2 s",
        "     later; the money against the forecast; D: «Тир» (level II) stood by script and demolished, turn end 5: 900 or 1500; S4.1 the tab",
        "     again and the bindings' canary; S4.8 simulated (the crew module's status «stock: …»: the hire refused, no gold); S4.3 the army's",
        "     recruitment window, a unit queued for gold (last: it spends gold); save.",
        "  4. STOP flag -> run_game.py closes only the game it started, waits until tasklist has no Warhammer3.exe, removes the lock;",
        "     timeline.txt (G) and the analysis (py -3.10: close-ups, the seat frames chosen, the frames' brightness), the summary's table A-H, S4.",
        f"  hard limit {limit} s (~{limit // 60} min); expected 13-16 min (run 20261128-013250 with the rail probe: 15 min 6 s; without it the",
        "  fight ends at Malakai's own counted shot and his frames).",
        "  --human-flag-ours: the neighbour's state/HUMAN_PLAYING is the author's flag for this run (read only, never removed; logged).",
    ])


def boot_movies():
    """The game's boot movies as the preferences have them now (read only): fe_game_intro_video_enabled."""
    try:
        import run_battle as rb
        prefs = rb.PREFS.read_bytes().decode("latin-1") if rb.PREFS.exists() else ""
        line = next((l for l in prefs.splitlines() if l.startswith("fe_game_intro_video_enabled ")), None)
        return f"fe_game_intro_video_enabled {line.split()[1].rstrip(';')}" if line else "fe_game_intro_video_enabled not in the preferences"
    except Exception as e:
        return f"not read: {e}"


def run(args):
    limit = args.limit
    probe = getattr(args, "rail_probe", False)
    built = build_pack(probe)
    print(f"session pack {PACK}: {built['campaign']} {built['bytes']} bytes, {built['files']} files; switch on; the screen's modules from src/ (differing from "
          f"build/campaign/pack): {built['replaced_from_src'] or 'none'}; the crew module as built (its src/ checked)")
    print(f"rail_probe: " + (f"on, {built['probe_rows']} rows in {PROBE_FILE} (session pack only); seats {PROBE}, controls {PROBE_CONTROLS}; "
                             f"his group's start {PROBE_AMMO} in that battle; the barge keeps the enemy {ORDER_SIDE}" if probe
                             else "off (the default since run 20261128-013250; --option rail_probe=1 puts it back): one Malakai body, the battle attacks"))
    cfg = make_config(probe)
    print(f"config {CONFIG}: keys {cfg['crew']['keys']}")
    print("checks before a launch (CLAUDE.md):")
    sg.human_flag_ours(getattr(args, "human_flag_ours", False))
    rows = checks()
    for what, ok, blocking, detail in rows:
        print(f"  [{'ok' if ok else ('STOP' if blocking else 'note')}] {what}: {detail}")
    blockers = [r for r in rows if r[2] and not r[1]]
    stash_blocked = [r for r in blockers if r[0].startswith("data/") and "author's" in r[0]]
    other = [r for r in blockers if r not in stash_blocked]
    broken = getattr(args, "broken", None)
    fake = subprocess.run(["py", "-3.10", str(Path(__file__).resolve()), "_fake", str(CONFIG)] + (["--break", broken] if broken else []),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("the session against the fake game (py -3.10, lupa, the game's emulated Lua, the real crew module and HUD panel):")
    print("\n".join("  " + l for l in (fake.stdout + fake.stderr).strip().splitlines()[-90:]))
    print(plan_text(args, limit))
    skip_ok, skip_lines = pp.skip_intro_check()
    print("skip_intro.lua against a stub of the game's Esc stack (py -3.10, lupa):")
    print("\n".join("  " + l for l in skip_lines[-12:]))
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
    return launch(args, cfg, limit)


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
    session = cc.Session("crew_hire", started + limit)
    session.skip_intro = args.skip_intro
    session.current = {}
    movies = boot_movies()
    cmd = [sys.executable, str(Path(__file__).resolve()), "_session", "--label", "crew_hire", "--timeout", str(limit + 120)] + (["--human-flag-ours"] if args.human_flag_ours else []) + [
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
        shutil.copy2(CONFIG, session.dir / "crew_hire_config.json")
        session.log("run", session.dir)
        session.launch_started = rc.state().get("started")
        session.mark("launch (run_game.py)")
        session.new_campaign(pp.FACTION_KEY)     # the intro skipped unless --option skip_intro=0 (tools/crew_cycle.py Session.new_campaign)
        session.shot("ch_map")
        session.log("peace", session.prog("return P.peace()")["result"])
        accept = ('local n = 0; for _ = 1, 4 do local e = mtb.find("events", true); local b = e and mtb.find("button_accept", true, e); '
                  'if b then b:SimulateLClick(); n = n + 1 end end; return n')
        for _ in range(2):
            session.log("events", session.plain(accept, 10)["result"])
            time.sleep(2)
        session.log("blockers", session.script("dismiss_blockers.lua")["result"])
        s = CrewHireSession(cfg, rc.send, session, session.dir)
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
        # G: the boot movies as the preferences had them at the launch (the game's own setting; run_game.py does not change it)
        session.finish_timeline(f"skip_intro {'on' if session.skip_intro else 'off'}; boot movies {movies}")
        status = {}
        if session.dir and (session.dir / "status.json").exists():
            status = json.loads((session.dir / "status.json").read_text(encoding="utf-8"))
        restored = mt.restore_user_pack(print) if stashed else None
        final = {"step": "end", "finished": True, "how": how, "seconds": round(time.time() - started), "game_gone": gone,
                 "lock_removed": not sg.OUR_LOCK.match(sg.read_lock() or ""), "run_game": status, "user_pack_restored": restored}
        analysis = None
        if session.dir:
            # the close-ups and the frames' brightness need PIL (py -3.10): after the game is gone, never a cost to the run's own results
            try:
                r = subprocess.run(["py", "-3.10", str(Path(__file__).resolve()), "_analyse", str(session.dir)], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=300)
                path = session.dir / "analysis.json"
                analysis = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"error": (r.stdout + r.stderr)[-500:]}
            except Exception as e:
                analysis = {"error": f"{type(e).__name__}: {e}"}
        if s:
            s.write(final)
            print(s.summary(how, analysis))
        elif session.dir:
            with (session.dir / "crew_hire.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(final, ensure_ascii=False) + "\n")
        print("finished:", json.dumps(final, ensure_ascii=False))
    return 0 if how == "completed" and gone else 1


def main(argv=None):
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
        out = analyse(argv[1])
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--small", action="store_true")
    ap.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    ap.add_argument("--stash-user-pack", action="store_true")
    ap.add_argument("--human-flag-ours", action="store_true", help="launch with the neighbour's state/HUMAN_PLAYING present: the author's flag for this run (tools/shared_game.py; read only, never removed); without it the refusal stays")
    ap.add_argument("--option", action="append", default=[], metavar="skip_intro=0|1 | rail_probe=0|1",
                    help="skip_intro=0: the new campaign's intro played, today's waits; rail_probe=1: the battle with the rail probe (off by default since "
                         "run 20261128-013250)")
    ap.add_argument("--break", dest="broken", choices=sorted(BREAKS), default=None,
                    help="the dry run with the mod broken on purpose in the fake: it must FAIL (exit 1) and name the step")
    args = ap.parse_args(argv)
    if args.broken:
        args.dry_run = True
    args.rail_probe, rest = probe_option(args.option)
    args.skip_intro = pp.skip_intro_args(rest)
    return run(args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
