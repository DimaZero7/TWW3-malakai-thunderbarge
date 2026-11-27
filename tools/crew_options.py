"""The crew options of the barge: data/crew_options.json -> rows, files and the Lua data of the mod. One option = one entry.

Called by tools/build.py. For every seat of a group and every option there is one battle_personalities row, as the stock barge
has; the unit stays one and src/tww3_mtb_crew.lua points its seats at these rows before a battle. The junction rows keep the stock
crew, so without memreader Plus the unit is the stock barge. Every option's weapon is a copy under our key, also for the stock crew:
src/tww3_mtb_ammo.lua changes a byte in it during a battle (docs/design/separate-ammo.md).
"""
import json
import math
import re
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import cannon_meta  # noqa: E402
import crew_ui  # noqa: E402
import gamepack  # noqa: E402
import gun_models  # noqa: E402
import hull_parts  # noqa: E402
import seat_models  # noqa: E402

SEP = chr(92)
CONFIG = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))
for _group in CONFIG["groups"].values():    # disabled: the data stays in the file, the game gets nothing of it
    _group["options"] = {k: o for k, o in _group["options"].items() if not o.get("disabled")}


def use_config(config):
    """The config this module builds from: data/crew_options.json by default; tools/build.py gives it the same with the building sections of the author's
    tree (tools/tree_port.py crew_config)."""
    global CONFIG
    for group in config["groups"].values():
        group["options"] = {k: o for k, o in group["options"].items() if not o.get("disabled")}
    CONFIG = config
EMPTY_ROW = "mtb_bp_empty"
MALAKAI_AMMO_GROUP = "malakai"     # src/tww3_mtb_ammo.lua: the group of Malakai's rifle at the rail, apart from the riflemen
HULL_TABLE = "zeppelin01_dlc25_thunderbarge_grungni"
HULL_VARIANT = "wh3_dlc25_dwf_mnt_veh_thunderbarge_grungni"
HULL_MOUNT = "wh3_dlc25_dwf_mnt_veh_thunderbarge_grungni"
OWN_HULL = "mtb_mnt_thunderbarge_grungni"
NO_HARPOON_MOUNT = "mtb_mnt_thunderbarge_no_harpoon"
TAG = re.compile(rb"([\x04-\x20])\x00([A-Z_]{4,32})")


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def one(rows, **kw):
    found = [r for r in rows if all(r[k] == v for k, v in kw.items())]
    if len(found) != 1:
        raise SystemExit(f"expected one row for {kw}, found {len(found)}")
    return dict(found[0])


def seats_of_config():
    return {seat for group in CONFIG["groups"].values() for seat in group["seats"]}


def stock_definition(variant_row):
    """The text of a stock variant's .variantmeshdefinition."""
    return hull_parts.game_file(f"variantmeshes/variantmeshdefinitions/{variant_row['variant_filename']}.variantmeshdefinition").decode("utf-8")


def with_detail(definition, model):
    """A definition with one more body part: a detail moved out of the hull into this seat's model."""
    end = definition.rindex("</VARIANT_MESH>")
    slot = f'\t<SLOT name="hull_detail" >\n\t\t<VARIANT_MESH model="{model}" />\n\t</SLOT>\n'
    return definition[:end] + slot + definition[end:]


def ammo_row(weapon, projectile):
    """One weapon row for src/tww3_mtb_ammo.lua. per_shot: objects in the game's projectile list for one unit of ammunition.
    A burst costs per object: Iron Drakes, 42 objects against 40 units (run cycle_ammo_main, clatter_drakes)."""
    return {"key": weapon["key"], "secondary": weapon["use_secondary_ammo_pool"], "per_shot": projectile["projectile_number"]}


def ammo_entry(opt, group_key, key, rows):
    if not opt.get("ammo"):
        raise SystemExit(f"{group_key} / {key}: a weapon without ammo in data/crew_options.json")
    return {"ammo": opt["ammo"], "rows": rows}


WEAPON_KINDS = ("accuracy", "range", "reload", "damage")     # web/js/tree_model.mjs CREW_WEAPON_KINDS
LETTER = {"accuracy": "a", "range": "r", "reload": "t", "damage": "d"}
VARIANT_CAP = 64        # web/js/tree_model.mjs VARIANT_CAP


def variant_code(totals):
    """web/js/tree_model.mjs variantCode: 'a110_r115_t87_d108', '' for none."""
    return "_".join(f"{LETTER[k]}{100 + totals[k]}" for k in WEAPON_KINDS if totals.get(k))


def reachable_variants(bonus):
    """Every total of the weapon's kinds a group's lines reach together (one level or none of each line), from the tree's lines and percents
    (crew_config.bonus): {code: totals}. The rows must exist for each, or the battle would have none for those buildings."""
    out = {}

    def walk(i, totals):
        if i == len(bonus["lines"]):
            code = variant_code(totals)
            if code:
                out[code] = {k: totals.get(k, 0) for k in WEAPON_KINDS}
            return
        walk(i + 1, totals)
        for pct in bonus["lines"][i]["pct"]:
            walk(i + 1, {k: totals.get(k, 0) + pct.get(k, 0) for k in WEAPON_KINDS})
    walk(0, {})
    return out


def check_variants(group_key, bonus):
    """The tree's list of variants (tools/tree_export.mjs) is every reachable total and no more, under the cap: else the build stops."""
    reach = reachable_variants(bonus)
    listed = {v["code"]: {k: v[k] for k in WEAPON_KINDS} for v in bonus.get("variants", [])}
    if reach != listed:
        missing = sorted(set(reach) - set(listed))
        extra = sorted(set(listed) - set(reach))
        raise SystemExit(f"crew bonus of {group_key}: reachable totals without a variant {missing}, variants no buildings reach {extra}"
                         f"{' (or other numbers)' if not missing and not extra else ''}: tools/tree_export.mjs and the build disagree")
    if len(reach) > VARIANT_CAP:
        raise SystemExit(f"crew bonus of {group_key}: {len(reach)} variants of its projectile rows, more than {VARIANT_CAP}")
    return reach


def apply_pct(base, pct):
    """web/js/effects_model.mjs applyPct for whole numbers: half up on whole numbers."""
    return math.floor(base * (100 + pct) / 100 + 0.5)


def variant_numbers(projectile, totals):
    """The projectile's numbers for the totals, by the panel's rules (web/js/effects_model.mjs applyPct, applyDamage; docs/design/port-to-game.md, stage 5):
      accuracy  calibration_area x (100 - pct) / 100 (a smaller area is a tighter spread: +10 % -> x 0.9; the mod's boost rule since the old chains)
      range     effective_range, whole metres, half up
      reload    base_reload_time on whole tenths, half up (the panel's reload is the tenth)
      damage    damage + ap_damage of one projectile, whole, half up; the armour piercing part the same, the rest plain damage"""
    out = {}
    if totals.get("accuracy"):
        out["calibration_area"] = f32(projectile["calibration_area"] * (100 - totals["accuracy"]) / 100)
    if totals.get("range"):
        out["effective_range"] = apply_pct(projectile["effective_range"], totals["range"])
    if totals.get("reload"):
        out["base_reload_time"] = f32(math.floor(round(projectile["base_reload_time"] * 10) * (100 + totals["reload"]) / 100 + 0.5) / 10)
    if totals.get("damage"):
        whole = apply_pct(projectile["damage"] + projectile["ap_damage"], totals["damage"])
        ap = min(whole, apply_pct(projectile["ap_damage"], totals["damage"]))
        out["ap_damage"], out["damage"] = ap, whole - ap
    return out


def variant_rows(group_key, key, opt, group, t, weapon_row, projectile, seat_rows, ammo):
    """The same option at each total of its group's bonuses (crew_config.bonus: the tree's lines, tools/tree_export.mjs): the numbers live in the projectile,
    so a bonus touches this group only. Rows per variant: projectile, weapon, stats, one seat row each seat. Returns {seat: {code: personality}}."""
    out = {}
    bonus = (CONFIG.get("bonus") or {}).get(group_key)
    if not bonus or (opt.get("ui") or {}).get("hidden"):
        return out
    like_stats = next(r for r in t["battle_entity_stats"] if r["primary_missile_weapon"] == weapon_row["key"])
    for code, totals in sorted(check_variants(group_key, bonus).items()):
        new_projectile = dict(projectile, key=f"mtb_p_{key}_{code}", **variant_numbers(projectile, totals))
        new_weapon = dict(weapon_row, key=f"mtb_w_{key}_{code}", default_projectile=new_projectile["key"])
        stats = f"mtb_s_{key}_{code}"
        for table, row in (("projectiles", new_projectile), ("missile_weapons", new_weapon), ("battle_entity_stats", {"key": stats})):
            if any(r["key"] == row["key"] for r in t[table]):
                raise SystemExit(f"{group_key} / {key}: {table} {row['key']} twice (two groups with this option key and bonuses)")
        t["projectiles"].append(new_projectile)
        t["missile_weapons"].append(new_weapon)
        ammo[group_key][key]["rows"].append(ammo_row(new_weapon, new_projectile))
        t["battle_entity_stats"].append(dict(like_stats, key=stats, primary_missile_weapon=new_weapon["key"]))
        for seat, row in seat_rows.items():
            name = f"{row['key']}_{code}"
            t["battle_personalities"].append(dict(row, key=name, battle_entity_stats=stats))
            out.setdefault(seat, {})[code] = name
    return out


def option_rows(group_key, key, opt, group, stock, t, stock_seat, details, ammo, own_stats):
    """Rows and definition files of one option. Returns {seat: personality}, {pack path: bytes}."""
    files = {}
    seat_details = group.get("seat_details", {})
    if opt.get("empty"):
        return {seat: EMPTY_ROW for seat in group["seats"]}, files
    if opt.get("rings_only"):   # the hull's detail on its seat, nobody in it
        like = one(stock["battle_personalities"], key=CONFIG["empty_like"])
        seat_details = group.get("seat_details", {})
        out = {}
        for seat in group["seats"]:
            out[seat] = f"mtb_bp_empty_{seat.removeprefix('ap_')}"
            row = dict(like, key=out[seat])
            if seat in seat_details:
                name = f"mtb_v_{group_key}_{key}_{seat.removeprefix('ap_')}"
                t["variants"].append(dict(one(stock["variants"], variant_name="dummy_variant"), variant_name=name, variant_filename=name))
                files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{name}.variantmeshdefinition"] = (
                    f'<VARIANT_MESH><SLOT name="hull_detail"><VARIANT_MESH model="{details[seat_details[seat]]}" /></SLOT></VARIANT_MESH>').encode("utf-8")
                row["variant"] = name
            t["battle_personalities"].append(row)
        return out, files
    if opt.get("ability"):      # no seat of its own: src/tww3_mtb_crew.lua turns the ability on and off with an effect bundle
        return {}, files
    variant = opt.get("variant")
    if opt.get("vmd") or opt.get("variant_file"):
        variant = f"mtb_v_{key}"
        like = one(stock["variants"], variant_name=opt["variant_like"])
        t["variants"].append(dict(like, variant_name=variant, variant_filename=opt.get("variant_file", variant),
                                  scale=f32(opt.get("scale", like["scale"])), scale_variation=0.0))
    if opt.get("gun"):
        variant = f"mtb_v_{group_key}_{key}"
        like = one(stock["variants"], variant_name=opt["variant_like"])
        t["variants"].append(dict(like, variant_name=variant, variant_filename=variant))
    covers = opt.get("cover_by_side") or ({"left": opt["cover"], "right": opt["cover"]} if opt.get("cover") else {})
    if covers:
        # An empty seat with a cover: the hidden row's table, entity and no weapon (a seat with a firing table fires the unit's weapon, run p_hull).
        like = one(stock["battle_personalities"], key=CONFIG["empty_like"])
        out = {}
        for seat in group["seats"]:
            side = "left" if "left" in seat else "right"
            name = f"mtb_v_{group_key}_{key}_{side}"
            if not any(r["variant_name"] == name for r in t["variants"]):
                t["variants"].append(dict(one(stock["variants"], variant_name="dummy_variant"), variant_name=name, variant_filename=name))
                target = gun_models.build(covers[side])
                base = target.relative_to(gun_models.OUT).as_posix()
                for suffix in (".rigid_model_v2", ".wsmodel"):
                    files[(base + suffix).replace("/", SEP)] = target.with_suffix(suffix).read_bytes()
                files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{name}.variantmeshdefinition"] = (
                    '<VARIANT_MESH><SLOT name="body"><VARIANT_MESH model="' + base + '.wsmodel" /></SLOT></VARIANT_MESH>').encode("utf-8")
            out[seat] = f"mtb_bp_{key}_{seat.removeprefix('ap_')}"
            t["battle_personalities"].append(dict(like, key=out[seat], variant=name))
        return out, files
    weapon = opt.get("weapon")
    stats = opt.get("stats")
    weapon_row = base_projectile = None
    # Every group's weapon is a row of our own, also for the stock crew: src/tww3_mtb_ammo.lua changes one byte of the row during a battle.
    if weapon:
        base_weapon = one(stock["missile_weapons"], key=weapon)
        base_projectile = one(stock["projectiles"], key=base_weapon["default_projectile"])
        projectile_key = base_projectile["key"]
        if "projectile" in opt:     # own copy of the projectile too, with some numbers changed
            numbers = {k: (f32(v) if isinstance(base_projectile[k], float) else v) for k, v in opt["projectile"].items()}
            base_projectile = dict(base_projectile, key=f"mtb_p_{key}", **numbers)
            t["projectiles"].append(base_projectile)
            projectile_key = base_projectile["key"]
        weapon = f"mtb_w_{key}"
        weapon_row = dict(base_weapon, key=weapon, default_projectile=projectile_key, **opt.get("weapon_fields", {}))
        t["missile_weapons"].append(weapon_row)
        stats = f"mtb_s_{key}"
        like = one(stock["battle_entity_stats"], key=opt["stats_like"])
        t["battle_entity_stats"].append(dict(like, key=stats, primary_missile_weapon=weapon))
        ammo[group_key][key] = ammo_entry(opt, group_key, key, [ammo_row(weapon_row, base_projectile)])
    elif not stats:
        seat_stats = {one(stock["battle_personalities"], key=stock_seat[seat])["battle_entity_stats"] for seat in group["seats"]}
        armed = [s for s in seat_stats if s and one(stock["battle_entity_stats"], key=s)["primary_missile_weapon"]]
        if armed:
            if len(seat_stats) != 1:
                raise SystemExit(f"{group_key} / {key}: seats with different weapons: {sorted(seat_stats)}")
            like = one(stock["battle_entity_stats"], key=armed[0])
            base_weapon = one(stock["missile_weapons"], key=like["primary_missile_weapon"])
            weapon, stats = f"mtb_w_{group_key}_{key}", f"mtb_s_{group_key}_{key}"
            weapon_row = dict(base_weapon, key=weapon)
            t["missile_weapons"].append(weapon_row)
            t["battle_entity_stats"].append(dict(like, key=stats, primary_missile_weapon=weapon))
            base_projectile = one(stock["projectiles"], key=base_weapon["default_projectile"])
            ammo[group_key][key] = ammo_entry(opt, group_key, key, [ammo_row(weapon_row, base_projectile)])
            if key == "stock":
                own_stats[armed[0]] = (group_key, key, stats)
    volley = gun_models.SPEC[opt["gun"]].get("volley") if opt.get("gun") else None
    out = {}
    seat_rows = {}
    for seat in group["seats"]:
        base = one(stock["battle_personalities"], key=stock_seat[seat])
        personality = f"mtb_bp_{key}_{seat.removeprefix('ap_')}"
        # autonomous_rider_hero is off on every seat: in a campaign battle a hero seat of a character's unit shows the character's own
        # model on its skeleton (Malakai's clones along the rail, shards at the cannon ports and bomb doors). The stock row is left alone.
        row = dict(base, key=personality, man_animations_table=opt.get("table", base["man_animations_table"]), autonomous_rider_hero=False)
        if volley:
            row["man_animations_table"] = cannon_meta.table_name(volley["tag"], "left" if seat.endswith("left") else "right")
        if variant:
            row["variant"] = variant
        if stats:
            row["battle_entity_stats"] = stats
        if seat in seat_details:
            # This seat also carries a detail of the hull: the option's definition plus that model.
            own = next((r for r in t["variants"] if r["variant_name"] == row["variant"]), None)
            row_variant = own or one(stock["variants"], variant_name=row["variant"])
            if opt.get("vmd"):
                text = (REPO / "data" / "vmd" / opt["vmd"]).read_text(encoding="utf-8")
            else:
                text = stock_definition(row_variant)
            detail_variant = f"mtb_v_{group_key}_{key}_{seat.removeprefix('ap_')}"
            # No far model of its own: at a distance a far model is shown instead of the whole definition, without the detail.
            t["variants"].append(dict(row_variant, variant_name=detail_variant, variant_filename=detail_variant,
                                      low_poly_filename=None, super_low_poly_filename=None))
            files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{detail_variant}.variantmeshdefinition"] = with_detail(
                text, details[seat_details[seat]]).encode("utf-8")
            row["variant"] = detail_variant
        t["battle_personalities"].append(row)
        out[seat] = personality
        seat_rows[seat] = row
    if weapon_row is not None:
        for seat, codes in variant_rows(group_key, key, opt, group, t, weapon_row, base_projectile, seat_rows, ammo).items():
            for code, name in codes.items():
                out[f"{seat}@{code}"] = name
    if volley and not any(r["key"] == cannon_meta.table_name(volley["tag"], "left") for r in t.setdefault("battle_animations_table", [])):
        t["battle_animations_table"] += cannon_meta.rows(volley)
    return out, files


def option_files(group_key, key, opt):
    files = {}
    if opt.get("vmd"):
        files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}mtb_v_{key}.variantmeshdefinition"] = (
            REPO / "data" / "vmd" / opt["vmd"]).read_bytes()
    if opt.get("gun"):
        spec = gun_models.SPEC[opt["gun"]]
        target = gun_models.build(opt["gun"])
        base = target.relative_to(gun_models.OUT).as_posix()
        for suffix in (".rigid_model_v2", ".wsmodel"):
            files[(base + suffix).replace("/", SEP)] = target.with_suffix(suffix).read_bytes()
        files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}mtb_v_{group_key}_{key}.variantmeshdefinition"] = (
            '<VARIANT_MESH><SLOT name="body"><VARIANT_MESH model="' + base + '.wsmodel" /></SLOT></VARIANT_MESH>').encode("utf-8")
        if spec.get("volley"):
            files.update(cannon_meta.files(spec["volley"]))
    return files


def game_files(names):
    """{lower path with backslashes: bytes} from the animation packs; a later pack wins, as in the game."""
    wanted = {n.lower() for n in names}
    out = {}
    for pack in sorted(gamepack.DATA.glob("*.pack")):
        if not pack.name.startswith(("anim", "data")) or pack.name.endswith("_dds.pack"):
            continue
        for name, blob in gamepack.entries(pack, lambda n: n.lower() in wanted):
            out[name.lower()] = blob
    return out


def without_figures(meta):
    """An .anm.meta without its ANIMATED_PROP entries that show a person. Returns the new bytes, or None if nothing changes."""
    version, count = struct.unpack_from("<II", meta, 0)
    starts = []
    pos = 8
    while True:
        m = TAG.search(meta, pos)
        if not m:
            break
        if m.group(1)[0] == len(m.group(2)):
            starts.append(m.start())
            pos = m.end()
        else:
            pos = m.start() + 1
    if len(starts) != count or (starts and starts[0] != 8):
        raise SystemExit(f"unexpected .anm.meta: {count} entries, found {len(starts)}")
    entries = [meta[a:b] for a, b in zip(starts, starts[1:] + [len(meta)])]
    kept = [e for e in entries if not (e[2:15] == b"ANIMATED_PROP" and b"wh_variantmodels" in e.lower())]
    if len(kept) == len(entries):
        return None
    return struct.pack("<II", version, len(kept)) + b"".join(kept)


def hull_files():
    """The Spirit of Grungni's animation table with the people of its metadata taken out (the figure standing at the bow).

    The people are ANIMATED_PROP entries of the hull's .anm.meta files. Some of those files are shared with the ordinary Thunderbarge,
    so they are copied under new names and the table's .bin is replaced under its own name, pointing at the copies. Every name keeps
    its length, so the .bin only needs bytes replaced. The figure goes from every Spirit of Grungni, the summoned one too, and stays
    on the ordinary Thunderbarge. A copy of the table under a new name does not work: the attachment points turn 90 degrees and the
    crew hangs in the air (run 20261103-005545). Returns {pack path: bytes}."""
    bin_name = f"animations{SEP}database{SEP}battle{SEP}bin{SEP}{HULL_TABLE}.bin"
    table = game_files([bin_name])[bin_name.lower()]
    paths = sorted({m.decode() for m in re.findall(rb"animations/[A-Za-z0-9_/.\-]+?\.anm\.meta", table)})
    metas = game_files([p.replace("/", SEP) for p in paths])
    files = {}
    for path in paths:
        blob = metas.get(path.replace("/", SEP).lower())
        new = without_figures(blob) if blob else None
        if new is None:
            continue
        folder, _, name = path.rpartition("/")
        if not name.startswith("zeppelin01_"):
            raise SystemExit(f"cannot rename {path} with its length kept")
        renamed = folder + "/" + "mtb_zep_01_" + name.removeprefix("zeppelin01_")
        table = table.replace(path.encode(), renamed.encode())
        files[renamed.replace("/", SEP)] = new
    if not files:
        raise SystemExit("no figure found in the hull's metadata: the game changed")
    files[bin_name] = table
    return files


def hull_without_harpoon(table):
    """A copy of the hull's animation table with the harpoon out of its metadata. The harpoon is an ANIMATED_PROP of the table's persistent metadata and of
    some animations, not part of the hull. Same-length new names, as tools/cannon_meta.py: a new table through the .animpack is what the game takes.
    Returns {pack path: bytes}."""
    stock = cannon_meta.game_file(cannon_meta.BIN.format(HULL_TABLE))
    bin_bytes = stock.replace(HULL_TABLE.encode(), table.encode(), 1)
    paths = sorted({m.decode() for m in re.findall(rb"animations/[A-Za-z0-9_/.\-]+?\.anm\.meta", stock)})
    files = {}
    for path in paths:
        try:
            meta = cannon_meta.game_file(path)
        except SystemExit:
            continue
        if b"dwf_thunderbarge_harpoon" not in meta:
            continue
        version, entries = cannon_meta.split(meta)
        kept = [e for e in entries if not (cannon_meta.name_of(e) == b"ANIMATED_PROP" and b"dwf_thunderbarge_harpoon" in e)]
        folder, _, name = path.rpartition("/")
        if not name.startswith("zeppelin01_"):
            raise SystemExit(f"cannot rename {path} with its length kept")
        renamed = folder + "/" + "mtb_zep_nh_" + name.removeprefix("zeppelin01_")
        bin_bytes = bin_bytes.replace(path.encode(), renamed.encode())
        files[renamed.replace("/", SEP)] = struct.pack("<II", version, len(kept)) + b"".join(kept)
    if not files:
        raise SystemExit("no harpoon found in the hull's metadata: the game changed")
    files[cannon_meta.BIN.format(table).replace("/", SEP)] = bin_bytes
    return files


def to_lua(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)      # Lua has no \\u escapes
    if isinstance(v, list):
        return "{" + ", ".join(to_lua(x) for x in v) + "}"
    return "{" + ", ".join(f"[{json.dumps(k, ensure_ascii=False)}] = {to_lua(x)}" for k, x in sorted(v.items())) + "}"


def weapon_upgrades(t, stock, unit, ammo, own_stats):
    """The barge's upgrades (flaming cannon shells, fire bombs) swap the weapon of a stats row in unit_missile_weapon_junctions.
    The stock crew has stats rows of its own now, so these rows follow them, with weapon rows of their own too."""
    for row in t["unit_missile_weapon_junctions"]:
        if row["unit"] != unit:
            continue
        if row["battle_entity_stats_override"] not in own_stats:
            raise SystemExit(f"a weapon upgrade of unknown stats: {row}")
        group_key, key, stats = own_stats[row["battle_entity_stats_override"]]
        base_weapon = one(stock["missile_weapons"], key=row["missile_weapon"])
        weapon = dict(base_weapon, key=f"mtb_w_{group_key}_{key}_upgrade")
        t["missile_weapons"].append(weapon)
        projectile = one(stock["projectiles"], key=base_weapon["default_projectile"])
        ammo[group_key][key]["rows"].append(ammo_row(weapon, projectile))
        row["missile_weapon"], row["battle_entity_stats_override"] = weapon["key"], stats


def ammo_module(t, stock, unit, barge, ammo):
    """The battle module with its data."""
    land_unit = one(stock["land_units"], key=barge)
    data = {"land_unit": unit, "seat_count": 29, "primary_base": land_unit["primary_ammo"] * 29, "ammo_mod_key": "mtb_crew_ammo_mod",
            "ammo_pct_key": "mtb_crew_ammo_pct",
            "checks": [["wh3_dlc25_dwf_thunderbarge_grudge_raker_grungni", True], ["wh3_dlc25_dwf_thunderbarge_cannon", False]],
            "seat_group": {seat: key for key, group in CONFIG["groups"].items() for seat in group["seats"] if ammo[key]},
            "groups": {key: {"options": options} for key, options in ammo.items() if options}}
    source = (REPO / "src" / "tww3_mtb_ammo.lua").read_text(encoding="utf-8")
    marker = "local CONFIG = {} --@CONFIG@"
    if marker not in source:
        raise SystemExit("config marker not in src/tww3_mtb_ammo.lua")
    return source.replace(marker, f"local CONFIG = {to_lua(data)}").encode("utf-8")


def building_bindings(t, stock):
    """data/crew_options.json "buildings" for the Lua module: full key -> [{group, option}]. A building may open several options. levels: chain and level of every level of the
    chains that the module follows, so it can tell that a bound building counts as standing when a higher level of its chain replaced it."""
    prefix = CONFIG["buildings_prefix"]
    rows = {r["level_name"]: r for r in stock["building_levels"]} | {r["level_name"]: r for r in t["building_levels"]}
    bindings = {}
    for short, pairs in CONFIG["buildings"].items():
        key = prefix + short
        if key not in rows:
            raise SystemExit(f"crew_options.json: no building {key}")
        for group, option in pairs:
            if option not in CONFIG["groups"].get(group, {}).get("options", {}):
                raise SystemExit(f"crew_options.json: {short}: no option {group} / {option}")
        bindings[key] = [{"group": group, "option": option} for group, option in pairs]
    followed = set(bindings) | {prefix + s for s in CONFIG["ammo_mod"]}
    followed |= {prefix + s for b in (CONFIG.get("bonus") or {}).values() for line in b["lines"] for s in line["keys"]}
    # the building that makes the barge (src/tww3_mtb_crew.lua, has_barge) is followed even when it unlocks no crew option
    followed.add(prefix + CONFIG["auto_active"][0])
    for group in CONFIG["groups"].values():
        if group.get("requires"):
            followed.add(prefix + group["requires"]["building"])
    chains = {rows[key]["chain"] for key in followed}
    levels = {key: {"chain": r["chain"], "level": r["level"]} for key, r in rows.items() if r["chain"] in chains and r["visible_in_ui"]}
    return bindings, levels, sorted(followed)


def without_props(definition, attach_points):
    """A definition with the meshes of these prop slots taken out (the slot stays, empty)."""
    for attach in attach_points:
        pattern = re.compile(r'(<SLOT name="[^"]+" attach_point="' + re.escape(attach) + r'" *)>.*?</SLOT>', re.S)
        definition, n = pattern.subn(r"\1/>", definition)
        if n != 1:
            raise SystemExit(f"no slot with a mesh on {attach} in the definition")
    return definition


def with_prop(definition, attach, model):
    """A definition whose prop slot on attach holds exactly this mesh."""
    pattern = re.compile(r'(<SLOT name="[^"]+" attach_point="' + re.escape(attach) + r'" *)(?:/>|>.*?</SLOT>)', re.S)
    definition, n = pattern.subn(lambda m: f'{m.group(1)}>\n\t\t<VARIANT_MESH model="{model}" />\n\t</SLOT>', definition)
    if n != 1:
        raise SystemExit(f"no slot on {attach} in the definition")
    return definition


def prop_model(definition, attach):
    found = re.findall(r'attach_point="' + re.escape(attach) + r'" *>\s*<VARIANT_MESH model="([^"]+)"', definition)
    if len(found) != 1:
        raise SystemExit(f"expected one mesh on {attach}, found {found}")
    return found[0]


def malakai_rows(t, stock, unit, stock_seat):
    """The new panel's Malakai at the rail (data/crew_options.json malakai_at_rail; docs/design/port-to-game.md, В6 (а) and 8.6).

    Each side's seat row is the stock rifle seat's own row (its place, the rifle crew's animation table) pointed at a variant of our own: Malakai's
    on-foot definition (dwf_malakai_makaisson: his body dwf_malakai_01, his rifle on be_prop_3, his axe on be_prop_1), its scale, without the props
    rail.empty_props names.
    He shoots (the author, 27.11.2026: «Малакай: … стрелком»): the row's stats are ours (weapon.stats) with an EXACT copy of his on-foot rifle (weapon.from ->
    weapon.key) except weapon.weapon_fields: its projectile is his on-foot bullet itself (volley 3, range 180; data/crew_options.json weapon._copy). A
    stock rifle seat's stats give it its missile weapon the same way; the rifle crew's table aims, fires and reloads with be_prop_3 in the hands (the
    prop the crew's grudge raker and his rifle both hang on). Without a missile weapon the seat played the table's melee stand with both props docked
    on his back (run 20261115-102045). The copy is ours because src/tww3_mtb_ammo.lua writes its pool byte; his ammunition is a group of its own there
    (ammo_group below), not the riflemen's 11-seat pool.
    autonomous_rider_hero is OFF on his rail rows since 28.11.2026 (data/crew_options.json malakai_at_rail._hero): run 20261128-004857 saw his body with
    this rifle and bullet AIM on a seat whose row had the flag off, while his own row with the flag on stood with empty fists on the rail; the flag was
    the row's only other difference. The flag was kept before only «as in the run that proved the row» (20261115-065150, where it did not give the seat
    his model: the row's variant is what the battle shows, so the variant is set explicitly). His own helm row (helm_own: switch off, the AI) keeps it.
    The helm gets a crew dwarf of our own (helm.definition: the plain Thunderbarge's master engineer, with the Spirit of Grungni's wheel); the stock
    Grungni barge's captain is a daemon slayer with an orange crest, too like Malakai himself to tell apart at the wheel.
    Returns the Lua data {seats, rows, helm_seat, helm_crew, helm_own, rail_variant, helm_variant}, {pack path: bytes} and the ammo module's group of his
    rifle (ammo_group: {ammo, rows, seats, cargo}), or (None, {}, None)."""
    spec = CONFIG.get("malakai_at_rail")
    if not spec:
        return None, {}, None
    rifles = CONFIG["groups"]["rifles"]["seats"]
    junction = "land_units_to_battle_personalities_junctions"
    own = [r["battle_personality"] for r in t[junction] if r["land_unit"] == unit and r["riders_attachment_point"] == spec["helm_seat"]]
    if len(own) != 1 or spec["helm_seat"] not in CONFIG["fixed_seats"]:
        raise SystemExit(f"malakai_at_rail: the helm {spec['helm_seat']} is not one fixed seat of {unit} ({own})")
    files = {}
    # Malakai at the rail: his own definition, his scale
    rail = spec["rail"]
    text = without_props(stock_definition({"variant_filename": rail["definition"]}), rail.get("empty_props", []))
    if seat_models.MALAKAI_BODY not in text.replace(SEP, "/").lower() or not re.search(r'attach_point="be_prop_3" *>\s*<VARIANT_MESH model="[^"]*rifle', text):
        raise SystemExit(f"malakai_at_rail: {rail['definition']} is not Malakai's body with his rifle on be_prop_3: the game changed")
    t["variants"].append(dict(one(stock["variants"], variant_name=rail["variant_like"]), variant_name=spec["rail_variant"], variant_filename=spec["rail_variant"]))
    files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{spec['rail_variant']}.variantmeshdefinition"] = text.encode("utf-8")
    # his rifle: an exact copy of his on-foot weapon under our key (only weapon_fields differ), on a stats row like the stock rifle seat's; its
    # projectile his on-foot bullet itself (run 20261128-004857: this weapon and bullet aimed and fired from his body at the rail)
    gun = spec["weapon"]
    if gun.get("projectile") or gun.get("projectile_fields"):
        raise SystemExit("malakai_at_rail.weapon: projectile / projectile_fields are gone since 28.11.2026: his on-foot bullet itself (weapon._copy)")
    on_foot = one(stock["missile_weapons"], key=gun["from"])
    projectile = one(stock["projectiles"], key=on_foot["default_projectile"])
    weapon_fields = dict(gun.get("weapon_fields", {}))       # audio_type: the crew's fire animations carry no shot sound
    if "default_projectile" in weapon_fields:
        raise SystemExit("malakai_at_rail.weapon.weapon_fields: default_projectile is his on-foot bullet, not a field to change")
    weapon_row = dict(on_foot, key=gun["key"], **weapon_fields)
    t["missile_weapons"].append(weapon_row)
    t["battle_entity_stats"].append(dict(one(stock["battle_entity_stats"], key=gun["stats_like"]), key=gun["stats"], primary_missile_weapon=gun["key"]))
    ammo_group = {"options": {"rail": {"ammo": gun["ammo"], "rows": [ammo_row(weapon_row, projectile)], "cargo": bool(gun.get("cargo")),
                                       "seats": {seat: True for seat in spec["seats"].values()}}}}
    rows = {}
    for side, seat in spec["seats"].items():
        if seat not in rifles:
            raise SystemExit(f"malakai_at_rail: {seat} is not a rifle seat")
        base = one(stock["battle_personalities"], key=stock_seat[seat])
        if not base["battle_entity_stats"]:
            raise SystemExit(f"malakai_at_rail: the stock row of {seat} has no weapon: the game changed")
        key = f"mtb_bp_malakai_rail_{side}"
        # the hero flag off (data/crew_options.json malakai_at_rail._hero): with it on his row stood at the rail, with it off his body aimed
        t["battle_personalities"].append(dict(base, key=key, variant=spec["rail_variant"], autonomous_rider_hero=False, battle_entity_stats=gun["stats"]))
        rows[side] = key
    # the crew dwarf at the helm: the plain barge's captain with this barge's wheel, on the stock helm row's place and animation
    helm = spec["helm"]
    wheel = prop_model(stock_definition({"variant_filename": helm["wheel_from"]}), "be_prop_0")
    text = with_prop(stock_definition({"variant_filename": helm["definition"]}), "be_prop_0", wheel)
    if seat_models.MALAKAI_BODY in text.replace(SEP, "/").lower() or seat_models.WHEEL not in text:
        raise SystemExit(f"malakai_at_rail: the helm's crew {helm['definition']} is Malakai or holds no wheel")
    t["variants"].append(dict(one(stock["variants"], variant_name=helm["variant_like"]), variant_name=spec["helm_variant"], variant_filename=spec["helm_variant"]))
    files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{spec['helm_variant']}.variantmeshdefinition"] = text.encode("utf-8")
    t["battle_personalities"].append(dict(one(stock["battle_personalities"], key=helm["row_like"]), key=spec["helm_crew"], variant=spec["helm_variant"]))
    return ({"seats": dict(spec["seats"]), "rows": rows, "helm_seat": spec["helm_seat"], "helm_crew": spec["helm_crew"], "helm_own": own[0],
             "rail_variant": spec["rail_variant"], "helm_variant": spec["helm_variant"]}, files, ammo_group)


def missing_rows(data, seats, drop=None):
    """Every reachable total of the crew's bonuses (reachable_variants over data["bonus"], the percents the Lua sums) has a seat row on every seat for every
    armed option of the group (data["groups"][g]["armed"]): else SystemExit. drop: (seat, option@code) taken out first, to show the stop (--selftest)."""
    seats = {s: dict(rows) for s, rows in seats.items()}
    if drop:
        seats[drop[0]].pop(drop[1], None)
    for group_key, b in data["bonus"].items():
        spec = data["groups"].get(group_key)
        if not spec:
            continue
        lines = [{"pct": [b["pct"][key] for key in keys]} for keys in b["lines"]]
        for code in reachable_variants({"lines": lines}):
            for key in spec.get("armed", {}):
                for seat in spec["seats"]:
                    if f"{key}@{code}" not in seats.get(seat, {}):
                        raise SystemExit(f"{group_key} / {key}: no row on {seat} for the reachable total {code}: the battle would have no row for those buildings")


def extend(t, stock, unit, barge, table_name_check=True):
    """Adds the rows of all options to the tables t. Returns {pack path: bytes}, with the Lua module."""
    stock_seat = {r["riders_attachment_point"]: r["battle_personality"]
                  for r in stock["land_units_to_battle_personalities_junctions"] if r["land_unit"] == barge}
    fixed = set(CONFIG["fixed_seats"])
    if set(stock_seat) != seats_of_config() | fixed or len(stock_seat) != 29:
        raise SystemExit(f"crew groups differ from the barge's seats: {set(stock_seat) ^ (seats_of_config() | fixed)}")
    for table in ("variants", "battle_personalities", "battle_entity_stats", "missile_weapons", "projectiles", "battle_animations_table", "mounts"):
        t.setdefault(table, [])
    files, details = {}, {}
    if CONFIG.get("own_hull"):
        files, details = hull_parts.build()
        like_variant = one(stock["variants"], variant_name=HULL_VARIANT)
        like_mount = one(stock["mounts"], key=HULL_MOUNT)
        t["variants"].append(dict(like_variant, variant_name=OWN_HULL, variant_filename=OWN_HULL))
        t["mounts"].append(dict(like_mount, key=OWN_HULL, variant=OWN_HULL))
        for row in t["land_units"]:
            if row["key"] == unit:
                row["mount"] = OWN_HULL
        files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{OWN_HULL}.variantmeshdefinition"] = hull_parts.variant_definition(hull_parts.SPEC["out"] + ".wsmodel", [details["port"]])
        # The same hull without the harpoon on it: src/tww3_mtb_crew.lua points the land unit at this mount while the harpoon is not chosen.
        table = HULL_TABLE.replace("zeppelin01", "zepnoharp1")
        files.update(hull_without_harpoon(table))
        t["battle_animations_table"].append({"key": table, "skeleton": "zeppelin01"})
        t["mounts"].append(dict(like_mount, key=NO_HARPOON_MOUNT, variant=OWN_HULL, animation=table))
        # The hull's look is one mount row per combination: harpoon or not, patch over the ports, patch over the bomb niches. See write_mounts of src/tww3_mtb_crew.lua.
        hull_mounts = {"h": OWN_HULL, "n": NO_HARPOON_MOUNT}
        # The port is cut out of the hull: a hull with guns has it as a slot, without them a plug fills the hole.
        for code, models in (("c", ["patch_port"]), ("b", ["port", "patch_bombs"]), ("cb", ["patch_port", "patch_bombs"])):
            name = f"{OWN_HULL}_{code}"
            t["variants"].append(dict(like_variant, variant_name=name, variant_filename=name))
            files[f"variantmeshes{SEP}variantmeshdefinitions{SEP}{name}.variantmeshdefinition"] = hull_parts.variant_definition(hull_parts.SPEC["out"] + ".wsmodel", [details[m] for m in models])
            t["mounts"].append(dict(like_mount, key=name, variant=name))
            t["mounts"].append(dict(like_mount, key=f"{NO_HARPOON_MOUNT}_{code}", variant=name, animation=table))
            hull_mounts["h" + code], hull_mounts["n" + code] = name, f"{NO_HARPOON_MOUNT}_{code}"
    like_empty = one(stock["battle_personalities"], key=CONFIG["empty_like"])
    t["battle_personalities"].append(dict(like_empty, key=EMPTY_ROW))
    seats = {}
    ammo, own_stats = {}, {}
    bindings, levels, followed = building_bindings(t, stock)
    prefix = CONFIG["buildings_prefix"]
    data = {"land_unit": unit, "seat_count": len(stock_seat), "groups": {}, "seats": seats, "fixed": {s: stock_seat[s] for s in fixed},
            "hull_mounts": hull_mounts, "upkeep": {g: {k: crew_ui.upkeep(o, stock) for k, o in spec["options"].items()} for g, spec in CONFIG["groups"].items()},
            "hire": {g: {k: crew_ui.hire(o, stock) for k, o in spec["options"].items()} for g, spec in CONFIG["groups"].items()},
            "buildings": bindings, "levels": levels, "followed": {key: True for key in followed}, "ammo_mod": {prefix + s: v for s, v in CONFIG["ammo_mod"].items()}, "auto_active": {prefix + short: True for short in CONFIG["auto_active"]}, "panel_building": prefix + CONFIG["auto_active"][0]}
    for group_key, group in CONFIG["groups"].items():
        data["groups"][group_key] = {"start": group["start"], "start_ai": group["start_ai"], "options": sorted(group["options"]), "seats": group["seats"]}
        for field in ("always", "off_bundle", "mount", "no_panel"):
            if group.get(field):
                data["groups"][group_key][field] = group[field]
        if group.get("requires"):
            data["groups"][group_key]["requires"] = prefix + group["requires"]["building"]
        ammo[group_key] = {}
        for key, opt in group["options"].items():
            rows_of_option, definition_files = option_rows(group_key, key, opt, group, stock, t, stock_seat, details, ammo, own_stats)
            for seat, personality in rows_of_option.items():
                seat, _, code = seat.partition("@")
                seats.setdefault(seat, {})[f"{key}@{code}" if code else key] = personality
                if code:
                    data["groups"][group_key].setdefault("armed", {})[key] = True
            files.update(definition_files)
            files.update(option_files(group_key, key, opt))
    # the crew's bonuses per group for the Lua (src/tww3_mtb_crew.lua bonus, boost_code): the lines in full keys, each level's percents for the group;
    # every reachable total of an armed option has its rows (variant_rows), checked again here seat by seat: a total without them stops the build
    data["bonus"] = {g: {"lines": [[prefix + s for s in line["keys"]] for line in b["lines"]],
                         "pct": {prefix + s: pct for line in b["lines"] for s, pct in zip(line["keys"], line["pct"])}}
                     for g, b in (CONFIG.get("bonus") or {}).items()}
    missing_rows(data, seats)
    weapon_upgrades(t, stock, unit, ammo, own_stats)
    malakai, malakai_files, malakai_ammo = malakai_rows(t, stock, unit, stock_seat)
    if malakai:
        data["malakai"] = malakai
        files.update(malakai_files)
        # his rifle's own count in the battle (src/tww3_mtb_ammo.lua): not a crew group, its seats are his two rifle seats
        if MALAKAI_AMMO_GROUP in CONFIG["groups"]:
            raise SystemExit(f"a crew group is named {MALAKAI_AMMO_GROUP}: the ammo module's group of Malakai's rifle")
        ammo[MALAKAI_AMMO_GROUP] = malakai_ammo["options"]
    if CONFIG.get("remove_bow_figure"):
        files.update(hull_files())
    # The tables hold the stock crew: without memreader Plus, or before the module has written, the unit is the stock barge.
    for row in t["land_units_to_battle_personalities_junctions"]:
        if row["land_unit"] == unit:
            for group in CONFIG["groups"].values():
                seat = row["riders_attachment_point"]
                if seat in group["seats"]:
                    row["battle_personality"] = seats[seat][group["start_ai"]]
    files.update(cannon_meta.animpack(files))
    known = {r["key"] for r in stock["battle_personalities"]} | {r["key"] for r in t["battle_personalities"]}
    for seat, options in seats.items():
        for key, personality in options.items():
            if personality not in known:
                raise SystemExit(f"{seat} / {key}: no row {personality}")
    source = (REPO / "src" / "tww3_mtb_crew.lua").read_text(encoding="utf-8")
    marker = "local CONFIG = {} --@CONFIG@"
    if marker not in source:
        raise SystemExit("config marker not in src/tww3_mtb_crew.lua")
    files[f"script{SEP}campaign{SEP}mod{SEP}tww3_mtb_crew.lua"] = source.replace(marker, f"local CONFIG = {to_lua(data)}").encode("utf-8")
    panel = (REPO / "src" / "tww3_mtb_crew_ui.lua").read_text(encoding="utf-8")
    panel_marker = "local DATA = {} --@CONFIG@"
    if panel_marker not in panel:
        raise SystemExit("config marker not in src/tww3_mtb_crew_ui.lua")
    files[f"script{SEP}campaign{SEP}mod{SEP}tww3_mtb_crew_ui.lua"] = panel.replace(panel_marker, f"local DATA = {to_lua(crew_ui.data(CONFIG, t, stock, bindings))}").encode("utf-8")
    files.update(crew_ui.files())
    files["__building_text__"] = json.dumps(crew_ui.building_lines(CONFIG, t, stock, bindings), ensure_ascii=False).encode("utf-8")
    files[f"script{SEP}battle{SEP}mod{SEP}tww3_mtb_ammo.lua"] = ammo_module(t, stock, unit, barge, ammo)
    return files


def selftest():
    """py -3.14 tools/crew_options.py --selftest: the build's stops over the author's tree (build/tree/tree_rows.json): the tree's variants pass; a variant
    taken out of the tree's list stops it (check_variants); a seat row of one reachable total taken out stops it (missing_rows). Exit 1 when a stop is missed."""
    rows = json.loads((REPO / "build" / "tree" / "tree_rows.json").read_text(encoding="utf-8"))
    prefix = CONFIG["buildings_prefix"]
    bad = 0
    for g, b in rows["crew_config"]["bonus"].items():
        reach = check_variants(g, b)
        if not reach:
            continue
        dropped = dict(b, variants=b["variants"][1:])
        try:
            check_variants(g, dropped)
            print(f"MISSED {g}: the tree's list without {b['variants'][0]['code']} passed")
            bad += 1
        except SystemExit as e:
            print(f"stop ok ({g}, variant {b['variants'][0]['code']} out of the list): {e}")
        seats = {f"ap_{g}_{i}": {} for i in range(2)}
        data = {"bonus": {g: {"lines": [[prefix + s for s in line["keys"]] for line in b["lines"]],
                              "pct": {prefix + s: pct for line in b["lines"] for s, pct in zip(line["keys"], line["pct"])}}},
                "groups": {g: {"seats": list(seats), "armed": {"kind": True}}}}
        for seat in seats:
            seats[seat] = {f"kind@{code}": f"row_{code}" for code in reach}
        missing_rows(data, seats)
        code = sorted(reach)[-1]
        try:
            missing_rows(data, seats, drop=(f"ap_{g}_1", f"kind@{code}"))
            print(f"MISSED {g}: a seat without the row of {code} passed")
            bad += 1
        except SystemExit as e:
            print(f"stop ok ({g}, the row of {code} taken off one seat): {e}")
    print(f"crew_options selftest: {bad} missed stops")
    return 1 if bad else 0


if __name__ == "__main__" and "--selftest" in sys.argv:
    sys.exit(selftest())
