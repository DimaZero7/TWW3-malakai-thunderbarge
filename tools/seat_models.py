"""Which model a seat row really shows: battle_personalities row -> variants row -> .variantmeshdefinition -> the meshes it names.

A seat's row NAME says nothing about the man on it (run 20261115-065150-crew_hire: mtb_bp_malakai_rail_right showed a slayer pirate, the helm's
"crew" row a daemon slayer). The checks of Malakai at the rail (tools/check_mod.py, tools/crew_bridge_offline.py, tools/hire_offline.py) resolve
the row down to its meshes with this module and ask: is his own body there (dwf_malakai_01), is the wheel in his hands, a rifle on be_prop_3;
and (fire_problems) does his rail row fire: a missile weapon of ours, a table that aims and fires with be_prop_3 in the hands; the helm's does not.

Definitions are read from the mod's pack first, then from the game (game: a function path -> bytes or None; tools/hull_parts.game_file under
py -3.14). Under py -3.10 the game's packs cannot be read (tools/gamepack.py needs compression.zstd): a stock definition is then "unknown",
and every check here asks for a fact to be PROVEN, so an unknown model never passes as Malakai or as the helm's crew.
"""
import re
import xml.etree.ElementTree as ET

SEP = chr(92)
MALAKAI_BODY = "variantmeshes/wh_variantmodels/hu3/dwf/dwf_malakai/dwf_malakai_01.wsmodel"
WHEEL = "props/dwf_thunderbarge_steering_wheel"
RIFLE_PROP = "be_prop_3"


def definition_path(filename):
    return f"variantmeshes{SEP}variantmeshdefinitions{SEP}{filename}.variantmeshdefinition"


class Resolver:
    def __init__(self, files, game=None):
        """files: {pack path: bytes} of the mod's pack; game: path -> bytes (raises SystemExit or returns None when missing), or None."""
        self.files = {k.lower(): v for k, v in files.items()}
        self.game = game
        self.cache = {}

    def text(self, path):
        """(text, 'pack' | 'game') or (None, None)."""
        key = path.replace("/", SEP).lower()
        if key in self.files:
            return self.files[key].decode("utf-8", "replace"), "pack"
        if self.game:
            try:
                blob = self.game(path.replace(SEP, "/"))
            except SystemExit:
                blob = None
            if blob is not None:
                return blob.decode("utf-8", "replace"), "game"
        return None, None

    def slots(self, text, depth=0):
        """[(slot name, attach point or None, [mesh paths, lower, forward slashes])], references followed. None: a reference that cannot be read."""
        root = ET.fromstring(text.lstrip("﻿").strip())
        out = []
        for slot in root.iter("SLOT"):
            meshes = []
            for el in slot:
                if el.tag == "VARIANT_MESH" and el.get("model"):
                    meshes.append(el.get("model").replace(SEP, "/").lower())
                elif el.tag == "VARIANT_MESH_REFERENCE" and depth < 4:
                    inner, _ = self.text(el.get("definition"))
                    if inner is None:
                        return None
                    sub = self.slots(inner, depth + 1)
                    if sub is None:
                        return None
                    meshes += [m for _, _, ms in sub for m in ms]
            out.append((slot.get("name"), slot.get("attach_point"), meshes))
        return out

    def model(self, variant_row):
        """What a variants row shows: {variant, file, source, figure: [meshes], props: {attach point: [meshes]}, known, malakai, wheel, rifle}."""
        name = variant_row["variant_name"]
        if name in self.cache:
            return self.cache[name]
        text, source = self.text(definition_path(variant_row["variant_filename"]))
        slots = self.slots(text) if text is not None else None
        out = {"variant": name, "file": variant_row["variant_filename"], "source": source, "known": slots is not None, "figure": [], "props": {}}
        for _, attach, meshes in slots or []:
            if attach is None:
                out["figure"] += meshes
            elif attach.startswith("be_prop_") and meshes:
                out["props"].setdefault(attach, []).extend(meshes)
        out["malakai"] = MALAKAI_BODY in out["figure"]
        out["wheel"] = any(WHEEL in m for ms in out["props"].values() for m in ms)
        out["rifle"] = bool(out["props"].get(RIFLE_PROP))
        self.cache[name] = out
        return out


def seat_models(files, tables, stock=None, game=None, keys=None):
    """{battle_personalities key: model (Resolver.model) | None (no row or no variants row)} over the pack's tables and, if given, the game's.
    keys: only these rows."""
    def merged(table, key):
        out = {r[key]: r for r in (stock or {}).get(table, [])}
        out |= {r[key]: r for r in tables.get(table, [])}
        return out
    pers, variants = merged("battle_personalities", "key"), merged("variants", "variant_name")
    resolver = Resolver(files, game)
    out = {}
    for key in (keys if keys is not None else pers):
        row = pers.get(key)
        variant = row and variants.get(row.get("variant"))
        out[key] = resolver.model(variant) if variant else None
    return out


def pack_tables(files, layouts, names=("battle_personalities", "variants")):
    """The mod's own rows of these tables, read from the pack's files (tools/dbtable.py; works under py -3.10)."""
    import dbtable
    out = {}
    for path, blob in files.items():
        parts = path.split(SEP)
        if len(parts) == 3 and parts[0] == "db" and parts[1].removesuffix("_tables") in names:
            table = parts[1].removesuffix("_tables")
            # a table may have several files (the session's rail probe: tools/tests/crew_hire_session.py PROBE_FILE): all their rows
            out.setdefault(table, []).extend(dbtable.decode(blob, [tuple(f) for f in layouts[table]["fields"]]))
    return out


# The test session's probe of Malakai's rail (tools/tests/crew_hire_session.py rail_probe; never in the shipped pack): each tag one change of a
# hired kind's seat row toward his row (run 20261127-215653: his row carried his weapon and never fired, the crossbows beside him did).
# h: the hero flag on; b: his body (variant); g: his rifle (stats); bg: body and rifle, hero off; bgh: all three = his own row on that seat.
PROBE_TAGS = {"h": {"hero": True}, "b": {"body": True}, "g": {"gun": True}, "bg": {"body": True, "gun": True},
              "bgh": {"body": True, "gun": True, "hero": True}}


def probe_key(tag, row_key):
    return f"mtb_bp_p{tag}_{row_key.removeprefix('mtb_bp_')}"


def rail_probe_rows(personalities, kind, spec):
    """Rows of battle_personalities for the probe: for every seat row of the hired kind (mtb_bp_<kind>_<seat>[_b<level>], read from the pack) one
    row per PROBE_TAGS, its key probe_key(tag, row). spec: data/crew_options.json malakai_at_rail. Body: his rail variant; rifle: his rail stats
    row; hero: autonomous_rider_hero. The rows point at rows the pack already has (variant, stats), so they go in a table file of their own."""
    out = []
    for row in personalities:
        if not row["key"].startswith(f"mtb_bp_{kind}_crew_"):
            continue
        for tag, change in PROBE_TAGS.items():
            new = dict(row, key=probe_key(tag, row["key"]), autonomous_rider_hero=bool(change.get("hero")))
            if change.get("body"):
                new["variant"] = spec["rail_variant"]
            if change.get("gun"):
                new["battle_entity_stats"] = spec["weapon"]["stats"]
            out.append(new)
    return out


def swap_malakai_variants(tables, rail_rows, helm_row):
    """A deliberate break for the checks: the rail rows get the helm crew's variant and the helm crew row the rail's, every row name as before."""
    pers = {r["key"]: r for r in tables["battle_personalities"]}
    rails = [pers[k] for k in rail_rows]
    rail_variant, helm_variant = rails[0]["variant"], pers[helm_row]["variant"]
    for r in rails:
        r["variant"] = helm_variant
    pers[helm_row]["variant"] = rail_variant
    print(f"BROKEN on purpose: {rail_rows} -> {helm_variant}, {helm_row} -> {rail_variant}")


def malakai_problems(models, mk):
    """The facts of Malakai at the rail (crew module data mk: seats, rows, helm_crew, helm_own, rail_variant, helm_variant): one line per failure.
    His rail rows: his own body, no wheel, a rifle in the hands (be_prop_3), the variant the config names. The helm's crew: a figure without his body,
    the wheel. His own helm row (switch off): his body and the wheel."""
    out = []

    def of(key):
        m = models.get(key)
        if not m or not m["known"]:
            out.append(f"{key}: its model cannot be resolved ({m and m['variant']})")
            return None
        return m
    for side, key in mk["rows"].items():
        m = of(key)
        if m and (not m["malakai"] or m["wheel"] or not m["rifle"] or (mk.get("rail_variant") and m["variant"] != mk["rail_variant"])):
            out.append(f"{key} ({side} rail): variant {m['variant']} figure {short(m['figure'])} props {short(m['props'])}: not Malakai's own body with his rifle")
    m = of(mk["helm_crew"])
    if m and (m["malakai"] or not m["wheel"] or not m["figure"] or (mk.get("helm_variant") and m["variant"] != mk["helm_variant"])):
        out.append(f"{mk['helm_crew']} (helm, crew): variant {m['variant']} figure {short(m['figure'])}: not a crew dwarf at the wheel")
    if mk.get("helm_own"):
        m = of(mk["helm_own"])
        if m and (not m["malakai"] or not m["wheel"]):
            out.append(f"{mk['helm_own']} (helm, Malakai's own): variant {m['variant']} figure {short(m['figure'])}: not Malakai at the wheel")
    return out


# The animation tables a rail seat aims, fires and reloads with, the rifle on be_prop_3 in the hands: the stock rifle seats' table. tools/check_mod.py
# proves from the game's .bin that it names fire and reload animations (FIRE_ANIMS); the aim/fire frames hold be_prop_3 at the hands (hand_right
# 0.06 0.85 0.22, be_prop_3 0.04 0.97 0.33 in hu3_zeppelin_crew_rifle_aim_fire_stand_01, frame 0), the axe's be_prop_1 parked under the rail.
FIRE_TABLES = {"hu3_dlc25_zeppelin01_crew_rifle"}
FIRE_ANIMS = ("zeppelin_crew_rifle_aim_fire_stand", "zeppelin_crew_rifle_reload", "zeppelin_crew_fire_level")
HAND_PROP = "be_prop_0"
# The longest range of a DIRECT-fire gun (trajectory_sight «low») proven on the lower deck's rifle seats: the thunderers' rifle, 145, held in the
# hands and fired (docs/research/weapon-variants-test.md); the stock Grudge Raker 100. Run 20261127-225138-crew_hire: his on-foot 180 on the lower
# deck stood every man in the table's non-shooting pose, the rifle docked (data/crew_options.json malakai_at_rail.weapon._projectile_fields).
# The candidate the next launch checks (tools/tests/crew_hire_session.py PROBE): a range above this fails here, a break restores 180 (rail_range).
RAIL_DIRECT_RANGE = 145


def fire_problems(tables, mk, models, weapon_key=None):
    """Malakai at the rail SHOOTS (the author, 27.11.2026) and the helm does not: one line per failure, over the pack's own rows (tables: {table: rows}
    with battle_personalities, battle_entity_stats, missile_weapons). His rail rows: stats of ours whose missile weapon is a row of ours (weapon_key
    when given) with a projectile, an animation table of FIRE_TABLES, his rifle on be_prop_3 and nothing else in the hand slot (no second weapon).
    The helm's crew row: no missile weapon."""
    def keyed(table, key):
        return {r[key]: r for r in tables.get(table, [])}
    pers, stats, weapons = keyed("battle_personalities", "key"), keyed("battle_entity_stats", "key"), keyed("missile_weapons", "key")
    projectiles = keyed("projectiles", "key")
    out = []
    for side, key in mk["rows"].items():
        row = pers.get(key)
        if not row:
            out.append(f"{key} ({side} rail): no row")
            continue
        stat = stats.get(row.get("battle_entity_stats") or "")
        weapon = stat and weapons.get(stat.get("primary_missile_weapon") or "")
        if not weapon or not weapon.get("default_projectile") or (weapon_key and weapon["key"] != weapon_key):
            out.append(f"{key} ({side} rail): no rifle of his own to fire: stats {row.get('battle_entity_stats')} -> weapon "
                       f"{stat and stat.get('primary_missile_weapon')} (want {weapon_key or 'a weapon row of ours'} with a projectile)")
        elif "projectiles" in tables:
            # his bullet: a row of ours (the pack's tables), a direct-fire range the lower deck's seats are proven to fire at (RAIL_DIRECT_RANGE)
            p = projectiles.get(weapon["default_projectile"])
            if not p:
                out.append(f"{key} ({side} rail): the projectile {weapon['default_projectile']} is not a row of ours (his on-foot bullet reaches 180: "
                           f"the lower deck's seats do not fire it)")
            elif p.get("trajectory_sight") == "low" and p.get("effective_range", 0) > RAIL_DIRECT_RANGE:
                out.append(f"{key} ({side} rail): his bullet {p['key']} reaches {p['effective_range']}, a direct-fire range above the "
                           f"{RAIL_DIRECT_RANGE} proven on the lower deck's rifle seats (run 20261127-225138: at 180 the rifle stayed docked)")
        if row.get("man_animations_table") not in FIRE_TABLES:
            out.append(f"{key} ({side} rail): animation table {row.get('man_animations_table')} is not one that fires with the rifle in the hands {sorted(FIRE_TABLES)}")
        m = models.get(key)
        if m and m["known"] and (not m["rifle"] or m["props"].get(HAND_PROP)):
            out.append(f"{key} ({side} rail): props {short(m['props'])}: want his rifle on {RIFLE_PROP} and nothing on {HAND_PROP}")
    helm = pers.get(mk["helm_crew"])
    stat = helm and stats.get(helm.get("battle_entity_stats") or "")
    if not helm or (stat and stat.get("primary_missile_weapon")):
        out.append(f"{mk['helm_crew']} (helm, crew): {'no row' if not helm else 'a missile weapon ' + stat['primary_missile_weapon']}: the master engineer steers, he does not shoot")
    return out


def break_rail_weapon(tables, rail_rows):
    """A deliberate break for the checks: Malakai's rail rows lose their weapon (battle_entity_stats none), every name kept."""
    for r in tables["battle_personalities"]:
        if r["key"] in rail_rows:
            r["battle_entity_stats"] = None
    print(f"BROKEN on purpose: {rail_rows} without a weapon")


def break_rail_range(tables, weapon_key):
    """A deliberate break for the checks: his rail bullet back to his on-foot range 180 (the projectile row of ours, every name kept)."""
    weapon = next((r for r in tables.get("missile_weapons", []) if r["key"] == weapon_key), None)
    p = weapon and next((r for r in tables.get("projectiles", []) if r["key"] == weapon["default_projectile"]), None)
    if not p:
        raise SystemExit(f"--break rail_range: no projectile row of ours behind {weapon_key}")
    p["effective_range"] = 180
    print(f"BROKEN on purpose: {p['key']} effective_range 180")


def short(x):
    """Mesh paths shown by their file names."""
    if isinstance(x, dict):
        return {k: short(v) for k, v in x.items()}
    return [re.sub(r".*/", "", m) for m in x]
