"""The new panel's crew bridge without the game (docs/design/port-to-game.md 8.6): py -3.10 tools/crew_bridge_offline.py [--only TEXT] [--break NAME]

Every scenario of build/vectors made on the author's tree (node tools/tests/vectors_export.mjs) is replayed on the screen's model AND on the old
mod's crew module as packed (build/campaign/pack: py -3.14 tools/build.py first) with NEW_SHIP_PANEL on, in one fake campaign under the game's
emulated Lua (tools/game_lua_env.py): tools/tests/crew_bridge_replay.lua. The old module's memory write is a recorder of what it would write. After
every step the answer must hold:
  * the gold is the page's (the vectors' treasury) and the old mechanics moved none: the hire and the upkeep are taken once, by the model;
  * the seats carry what the model has standing (a bay's empty place: the bay or the plain ship), on the rows of the total the buildings standing
    give the group (stage 5: build/tree/tree_rows.json crew_config.bonus, the lines added up from the levels in the game's slots), Malakai at the
    rail of the model's side and a crew dwarf at the helm; each group's ammunition percent handed to the battle is the standing buildings'; the
    harpoon's bundle is on exactly while the harpoon's place is empty; nothing written is stale;
  * the numbers the panel shows (crew bonuses and ammunition) equal what the battle applies: the percents, the ammunition, and the numbers of the
    projectile of the row each group's seats were written with (the pack's rows: range, reload, damage and armour piercing, spread) against the
    panel's numbers with its bonus; except the known gaps: the tree's effects the port skips (port.as = skip). The gaps are listed with how often
    each was seen; anything else is a mismatch.
--break NAME breaks the packed crew module on purpose (upkeep_twice, no_sync, no_drop, bay, malakai, old_turn; stage 5: no_bonus, the seats keep
the option's own rows; ammo_all, every group gets the percent of what targets all; drop_variant, one variant's seat rows out of the module's data;
damage_rule, one variant's projectile with the damage rounded on the shot's whole) to show the replay catching it;
swap_models swaps the variants of Malakai's rail rows and the helm crew's row in the pack's tables (names kept): his seats are checked by the
model their rows show (tools/seat_models.py), so that must be caught too; no_rail_weapon takes his rail rows' weapon away in the pack's tables:
he shoots (the author, 27.11.2026: his own rifle, a table that fires with it in the hands; the helm's crew does not), so that must be caught too.
Exit 1 on any mismatch.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import pfh5  # noqa: E402
import seat_models  # noqa: E402
import game_lua_env as genv  # noqa: E402
import lua_vectors as lv  # noqa: E402

PACK = REPO / "build" / "campaign" / "pack" / "tww3_mtb_campaign.pack"
VECTORS = REPO / "build" / "vectors"
TREE = REPO / "build" / "tree" / "tree_rows.json"
SEP = chr(92)
FOLDER = f"script{SEP}campaign{SEP}tww3_mtb{SEP}"
CREW = f"script{SEP}campaign{SEP}mod{SEP}tww3_mtb_crew.lua"
OWNED = ["rifles", "cannons", "bombs", "cupolas", "harpoon"]
CREW_KINDS = ("ammo", "accuracy", "range", "reload", "damage")

# deliberate breaks of the packed crew module: (what is replaced, by what, what the replay must then say)
BREAKS = {
    "upkeep_twice": [("    if new_panel() then return end      -- the new panel's model takes the upkeep", "    if false then return end      -- BROKEN, was: the new panel's model takes the upkeep"),
                     ("                M.sync_abilities()\n                core:get_tm():real_callback(bridge_guarded('turn'",
                      "                M.sync_abilities()\n                M.pay_upkeep()\n                core:get_tm():real_callback(bridge_guarded('turn'")],
    "no_sync": [("    if sig == B.applied then return false end", "    if true then return false end")],
    "no_drop": [("    local any = model.drop_locked()", "    local any = false")],
    "bay": [("if of_model and spec.mount and saved == spec.mount and not M.mount_ready(group)", "if false and of_model")],
    "malakai": [("M.MALAKAI_AT_RAIL = true", "M.MALAKAI_AT_RAIL = false")],
    # not the module's text: the pack's rows of his rail and of the helm's crew swap their variants, every name kept (tools/seat_models.py)
    "swap_models": [],
    # not the module's text: his rail rows lose their weapon in the pack's tables (tools/seat_models.py fire_problems must catch it)
    "no_rail_weapon": [],
    # not the module's text: his rail rows get the hero flag back (tools/seat_models.py fire_problems must catch it)
    "rail_hero": [],
    # stage 5: the seats ignore the bonus (the option's own rows); every group gets only what targets all; a variant's rows gone from the module's data
    "no_bonus": [("    local b, parts = M.bonus(group), {}", "    local b, parts = {accuracy = 0, range = 0, reload = 0, damage = 0}, {}")],
    "ammo_all": [("        local v = M.bonus(group).ammo", "        local v = M.bonus('all').ammo")],
    # not the module's text alone: one reachable total's seat rows leave the module's data (the build would stop; the replay must too)
    "drop_variant": [],
    # not the module's text: one variant's projectile carries the damage rounded on the whole (old rule), not per projectile as the panel shows it
    "damage_rule": [],
    "old_turn": [("            if new_panel() then\n                -- the model's own turn start", "            if false then\n                -- the model's own turn start"),
                 ("    if profile() ~= 'player' or new_panel() then return end      -- the new panel: the model's turn start", "    if profile() ~= 'player' then return end      --"),
                 ("    if new_panel() then return end      -- the new panel's model takes the upkeep", "    if false then return end      -- BROKEN, was: the new panel's model takes the upkeep")],
}


def expectations(tree):
    """What the tree says the battle has (tools/tree_export.mjs crew_config.bonus: each group's lines and their levels' percents) and what of the
    panel it lacks (port.as = skip)."""
    prefix = tree["prefix"]
    crew = tree["crew_config"]
    bonus = {g: {"lines": [[prefix + s for s in line["keys"]] for line in b["lines"]],
                 "pct": {prefix + s: pct for line in b["lines"] for s, pct in zip(line["keys"], line["pct"])}} for g, b in crew["bonus"].items()}
    unapplied, skipped = {}, []
    for r in tree["levels"]:
        for e in r["effects"]:
            if e.get("kind") in CREW_KINDS and e["port"]["as"] == "skip":
                unapplied[f"{r['name']}|{e['kind']}|{e.get('target') or 'all'}"] = True
                skipped.append((r["name"], e["kind"], e.get("target") or "all", e.get("value"), e["port"].get("why")))
    return {"bonus": bonus, "unapplied": unapplied, "owned": {g: True for g in OWNED}}, skipped


def projectile_numbers(tables, stock_projectiles):
    """{seat row: {range, reload, damage, ap, calib}} of every seat row of ours with a weapon, the numbers of its projectile (the pack's, else the game's)."""
    stats = {r["key"]: r for r in tables["battle_entity_stats"]}
    weapons = {r["key"]: r for r in tables["missile_weapons"]}
    projectiles = {**stock_projectiles, **{r["key"]: r for r in tables["projectiles"]}}
    out = {}
    for r in tables["battle_personalities"]:
        s = stats.get(r.get("battle_entity_stats") or "")
        w = s and weapons.get(s.get("primary_missile_weapon") or "")
        p = w and projectiles.get(w["default_projectile"])
        if p:
            out[r["key"]] = {"range": p["effective_range"], "reload": round(p["base_reload_time"], 3), "damage": p["damage"], "ap": p["ap_damage"],
                             "calib": round(p["calibration_area"], 6)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--break", dest="broken", choices=sorted(BREAKS), default=None)
    ap.add_argument("--max-diffs", type=int, default=12)
    args = ap.parse_args(argv)
    if not PACK.exists():
        sys.exit(f"no pack {PACK}: py -3.14 tools/build.py first")
    meta = json.loads((VECTORS / "meta.json").read_text(encoding="utf-8"))
    files, _ = pfh5.read_pack(PACK.read_bytes())
    crew_src = files[CREW].decode("utf-8")
    if args.broken == "drop_variant":
        # one reachable total's rows of the riflemen's crossbows leave the module's data (as if the build had not made them)
        crew_src, n = re.subn(r'\["quarrellers@a105_r105_t95"\] = "[a-z0-9_]+", ', "", crew_src)
        if not n:
            sys.exit("--break drop_variant: no quarrellers@a105_r105_t95 rows in the packed crew module")
    if args.broken:
        for old, new in BREAKS[args.broken]:
            if crew_src.count(old) != 1:
                sys.exit(f"--break {args.broken}: the line «{old[:70]}» is not in the packed crew module once ({crew_src.count(old)})")
            crew_src = crew_src.replace(old, new, 1)
    tree = json.loads(TREE.read_text(encoding="utf-8"))
    X, skipped = expectations(tree)
    # the model each of the pack's seat rows shows: Malakai's seats are checked by it, not by the rows' names
    layouts = json.loads((REPO / "data" / "db_layouts.json").read_text(encoding="utf-8")) | json.loads((REPO / "data" / "weapon_layouts.json").read_text(encoding="utf-8"))
    tables = seat_models.pack_tables(files, layouts, ("battle_personalities", "variants", "battle_entity_stats", "missile_weapons", "projectiles"))
    rail = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))["malakai_at_rail"]
    rail_rows = [f"mtb_bp_malakai_rail_{side}" for side in rail["seats"]]
    if args.broken == "swap_models":
        seat_models.swap_malakai_variants(tables, rail_rows, rail["helm_crew"])
    if args.broken == "no_rail_weapon":
        seat_models.break_rail_weapon(tables, rail_rows)
    if args.broken == "rail_hero":
        seat_models.break_rail_hero(tables, rail_rows)
    models = seat_models.seat_models(files, tables)
    X["models"] = {key: {k: m[k] for k in ("variant", "known", "malakai", "wheel", "rifle")} for key, m in models.items() if m}
    # the numbers of the projectile each seat row carries, and each option's own (its base row on the group's first seat: crew_ui.group_numbers, what
    # the panel prints, the reload to the tenth)
    rows = projectile_numbers(tables, {})
    if args.broken == "damage_rule":
        for k in [k for k in rows if re.search(r"_d1\d\d$", k)]:
            rows[k] = dict(rows[k], damage=rows[k]["damage"] + 1)
    X["rows"] = rows
    # each option's own numbers as the panel prints them (build/tree/crew_data.json: tools/web_export.py crew_data, crew_ui.group_numbers, the same the
    # page's build/web/data.json carries): the base the panel puts its bonus on
    crew_data = json.loads((REPO / "build" / "tree" / "crew_data.json").read_text(encoding="utf-8"))
    X["base"] = {g: {k: {"range": o["numbers"]["range"], "reload": o["numbers"]["reload"], "damage": o["numbers"]["damage"], "ap": o["numbers"]["ap"],
                         "calib": o["numbers"]["spread"]}
                     for k, o in spec["options"].items() if (o.get("numbers") or {}).get("spread") is not None}
                 for g, spec in crew_data["groups"].items()}
    # he shoots at the rail, the helm's crew does not: the rows the replay below writes to his seats and the helm
    fire = seat_models.fire_problems(tables, {"rows": dict(zip(rail["seats"], rail_rows)), "helm_crew": rail["helm_crew"]}, models, rail["weapon"]["key"])

    lua, info = genv.new_runtime()
    lv.F32 = True
    modules = {n: files[FOLDER + n].decode("utf-8") for n in ("tww3_mtb_crew_model.lua", "tww3_mtb_ship.lua", "tww3_mtb_ship_config.lua")}
    CM = genv.load_mod(lua, modules["tww3_mtb_crew_model.lua"], "tww3_mtb_crew_model.lua")
    Ship = genv.load_mod(lua, modules["tww3_mtb_ship.lua"], "tww3_mtb_ship.lua")
    packed = genv.load_mod(lua, modules["tww3_mtb_ship_config.lua"], "tww3_mtb_ship_config.lua")
    Fake = genv.load_mod(lua, (REPO / "tools" / "tests" / "fake_game.lua").read_text(encoding="utf-8"), "fake_game.lua")
    VR = genv.load_mod(lua, (REPO / "tools" / "tests" / "vectors_replay.lua").read_text(encoding="utf-8"), "vectors_replay.lua")(Ship, CM, Fake)
    load_mod = lua.execute(genv.LOAD_MOD)
    load_crew = lua.eval("function(load) return function(src) return load(src, 'tww3_mtb_crew.lua') end end")(load_mod)
    decode = Ship.decode

    def lua_json(v):
        return decode(json.dumps(lv.numbers_as_game(v, 0), ensure_ascii=False))

    if not lv.same(lv.py(packed), meta["config"]):
        sys.exit("the pack's ship config is not the one of build/vectors: py -3.14 tools/build.py, then node tools/tests/vectors_export.mjs")
    author = lua_json(lv.py(packed))
    R = genv.load_mod(lua, (REPO / "tools" / "tests" / "crew_bridge_replay.lua").read_text(encoding="utf-8"), "crew_bridge_replay.lua")(
        Ship, CM, Fake, VR, crew_src, load_crew, lua_json(X))

    started = time.time()
    diffs = shown = scenarios = steps = writes = 0
    first = {}
    for line in fire:
        diffs += 1
        first.setdefault("fire", "[malakai_at_rail] " + line)
        print("MISMATCH [malakai_at_rail] " + line)

    def report(text):
        nonlocal diffs, shown
        diffs += 1
        kind = text.split("]", 1)[-1].strip().split(" ", 1)[0]
        first.setdefault(kind, text)
        if shown < args.max_diffs:
            shown += 1
            print("MISMATCH " + text)

    for name in meta["files"]:
        if name == "units.json":
            continue
        for sc in json.loads((VECTORS / name).read_text(encoding="utf-8"))["scenarios"]:
            if sc["config"] != "author" or (args.only and args.only not in sc["name"]):
                continue
            scenarios += 1
            try:
                w = R.world(author, lua_json(sc["sim"]))
            except Exception as e:      # lupa.LuaError
                report(f"[{sc['name']}] the world does not start: {e}")
                continue
            expected = dict(sc["obs0"])
            for i, st in enumerate(sc["steps"], 1):
                action = {k: v for k, v in st.items() if k not in ("ret", "set", "del")}
                try:
                    ret = R.apply(w, lua_json(action))
                except Exception as e:
                    report(f"[{sc['name']}] step {i} {json.dumps(action, ensure_ascii=False)}: the Lua failed: {e}")
                    break
                steps += 1
                if ret != st["ret"]:
                    report(f"[{sc['name']}] step {i} answer {ret!r}, the page {st['ret']!r}")
                expected.update(st["set"])
                for f in st.get("del", []):
                    expected.pop(f, None)
                want = {"treasury": expected.get("treasury"),
                        "crew": {g: expected[f"crew.{g}"] for g in OWNED if expected.get(f"crew.{g}") is not None},
                        "order": {g: expected.get(f"crew.{g}.order") or False for g in OWNED if f"crew.{g}" in expected}}
                try:
                    problems = lv.py(R.check(w, lua_json(want))) or []
                except Exception as e:
                    report(f"[{sc['name']}] step {i}: the check failed: {e}")
                    break
                for p in problems:
                    report(f"[{sc['name']}] step {i} {action.get('do')}: {p}")
                if problems:
                    break       # one scenario's first divergence is what matters; the rest follows from it
            writes += R.writes(w)

    gaps = lv.py(R.gaps()) or []
    for line, n in (lv.py(R.info) or {}).items():
        print(f"info: {n}x {line}")
    print(f"crew bridge ({lua.eval('_VERSION')}, game env{', BROKEN: ' + args.broken if args.broken else ''}): {scenarios} scenarios on the author's tree, "
          f"{steps} steps, {writes} seat writes recorded, {diffs} mismatches ({time.time() - started:.0f} s)")
    if first:
        print("first mismatch of each kind:")
        for text in first.values():
            print("  " + text[:400])
    print(f"known gaps, the panel shows what the battle does not apply yet ({len(gaps)} kinds; the tree's effects skipped by the port: {len(skipped)}):")
    for g in sorted(gaps, key=lambda g: -g["count"]):
        print(f"  {g['count']:>6}x  {g['line']}")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
