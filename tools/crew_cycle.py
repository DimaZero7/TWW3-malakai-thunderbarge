"""The crew in real campaign battles: choose, fight, autoresolve, save, load, choose again.

  py -3.14 tools/crew_cycle.py all               everything below, in order, each session with its own hard limit
  py -3.14 tools/crew_cycle.py session NAME      one session of data/crew_cycle.json
  py -3.14 tools/crew_cycle.py report            the table of results from build/crew/cycle/results.jsonl
  py -3.14 tools/crew_cycle.py session port_probe [--dry-run] [--small] [--limit N] [--stash-user-pack]
                     the engine probe of docs/design/port-to-game.md, stage 1 (tools/tests/port_probe.py): refuses unless every check of CLAUDE.md passes
  py -3.14 tools/crew_cycle.py session ship_panel [--dry-run] [--small] [--limit N] [--stash-user-pack] [--option NAME=VALUE ...]
                     the new airship panel opened and exercised in the game (tools/tests/ship_session.py), the same checks and machinery
  py -3.14 tools/crew_cycle.py session crew_hire [--dry-run] [--small] [--limit N] [--stash-user-pack] [--break swap_models|panel_stays|event_stays|stale_blocker|no_rail_weapon|tab_back] [--human-flag-ours]
                     the new panel's hire in the game (tools/tests/crew_hire_session.py); --break: the dry run on a mod broken on purpose, it must fail
  py -3.14 tools/crew_cycle.py session crew_places [--dry-run] [--small] [--limit N] [--stash-user-pack] [--option kinds=a|b|c|d|e] [--break place_stock|no_place_weapon|hull_stuck] [--human-flag-ours]
                     the panel's other places (guns, bombs, cupolas, harpoon; deck, pub) in the game (tools/tests/crew_places_session.py)
  --igpu             the lowest settings instead of what the session asks: the RTX is out of the machine
  --scale N          all time limits of the session times N, for a slow GPU
  --limit-scale N    only the hard limit of the session times N; fights stay as long as in earlier runs, so kills compare
  --minimized        ask Windows to start the game minimized and not active
  --set KEY=VALUE    a setting for this session only (run_game.py restores the file after it)
  --option skip_intro=0   every session: today's start (10 s at the main menu, the new campaign's intro played, 8 s + 3 s polls).
                     Default 1: the intro skipped by the game's own Esc path (tools/tests/skip_intro.lua), shorter polls. Every run
                     writes <run>/timeline.txt (tools/session_timeline.py): the start's phases, the turn ends, the battles, the stop.

Sessions are in data/crew_cycle.json. Each runs through tools/run_game.py (lock, closing of the game, the user's files restored),
with memreader Plus from the Workshop folder unless the session says otherwise. Pictures only through PrintWindow.
Every battle appends one line to build/crew/cycle/results.jsonl, so an interrupted run loses nothing.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import capture  # noqa: E402
import crew_lua  # noqa: E402
import crew_session  # noqa: E402
import far_view  # noqa: E402
import rc  # noqa: E402
import run_game as rg  # noqa: E402
import session_timeline  # noqa: E402

SPEC = json.loads((REPO / "data" / "crew_cycle.json").read_text(encoding="utf-8"))
OPTIONS = json.loads((REPO / "data" / "crew_options.json").read_text(encoding="utf-8"))
TESTS = REPO / "tools" / "tests"
OUT = REPO / "build" / "crew" / "cycle"
RESULTS = OUT / "results.jsonl"
SAVES = rg.SAVES
FIGHT_LIMIT = 150       # seconds of real time; the battle runs at speed 3
# The watch of shot_frames (Session.battle): every 100 ms of battle time, each watched seat's count of the ammunition module (seat_shots) against
# its count when the watch started; the first that moved slows the battle to a tenth and is kept in _G.mtb_shot_watch (seat, count, battle ms since the watch)
SHOT_WATCH = """
bm:remove_callback('mtb_shot_watch')
local A = _G.tww3_mtb_ammo
if not (A and A.seat_shots) then return 'no ammunition module' end
local W = {seats = {}, k = 0}
for s in string.gmatch('@SEATS@', '[^,]+') do W.seats[s] = A.seat_shots[s] or 0 end
_G.mtb_shot_watch = W
bm:repeat_callback(function()
  if W.hit then return end
  W.k = W.k + 1
  for s, n in pairs(W.seats) do
    local now = A.seat_shots[s] or 0
    if now > n then W.hit, W.n, W.t = s, now, W.k * 100; bm:modify_battle_speed(0.1); return end
  end
end, 100, 'mtb_shot_watch')
return 'watching @SEATS@'
"""
SCALE = 1.0             # --scale: every limit below is multiplied by it
LIMIT_SCALE = 1.0
IGPU = False
MINIMIZED = False
EXTRA_SETTINGS = []
SKIP_INTRO = True       # --option skip_intro=0: today's start (10 s at the menu, the intro played, 8 s + 3 s polls)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def scaled(seconds):
    return seconds * SCALE


class Session:
    def __init__(self, name, deadline):
        self.name = name
        self.deadline = deadline
        self.dir = None
        self.battle_no = 0
        self.skip_intro = SKIP_INTRO       # --option skip_intro=0 turns it off (new_campaign, wait_mode)
        self.timeline = session_timeline.Timeline()

    def log(self, *a):
        text = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
        print(text[:400], flush=True)
        if self.dir:
            with (self.dir / "log.txt").open("a", encoding="utf-8") as f:
                f.write(text + "\n")

    def check_time(self):
        if time.time() > self.deadline:
            raise TimeoutError("hard limit of the session")

    def lua(self, code, wait=15):
        self.check_time()
        return crew_lua.run(code, scaled(wait))

    def plain(self, code, wait=15):
        self.check_time()
        return rc.send(code, scaled(wait))

    def mode(self, wait=3):
        row = rc.send("return mtb.mode", wait)
        return row["result"] if row["ok"] else None

    def mark(self, what):
        """A point of the timeline (<run>/timeline.txt, tools/session_timeline.py)."""
        self.timeline.mark(what)

    def wait_mode(self, mode, limit=300):
        # skip_intro on: a poll every ~2 s instead of every 5 s (the remote answers within 0.3 s once its mode runs)
        fast = self.skip_intro
        end = time.time() + scaled(limit)
        while time.time() < end:
            self.check_time()
            if self.mode(1.5 if fast else 3) == mode:
                self.mark(f"mode {mode}")
                if mode == "campaign":
                    self.timeline_lua(False)
                return
            time.sleep(0.5 if fast else 2)
        raise TimeoutError(f"mode {mode} not reached in {limit} s")

    def timeline_lua(self, skip):
        """tools/tests/skip_intro.lua in the campaign: the game's timeline lines, and with skip the intro skipped by the game's own Esc path."""
        row = self.script("skip_intro.lua", mtb_skip="1" if skip else "0")
        if skip or not row["ok"]:
            self.log("skip_intro", row["result"])
        return str(row["result"])

    def new_campaign(self, faction, end_turn_limit=200):
        """The main menu -> a new campaign of `faction` -> the map ready for the player. skip_intro on (default): 3 s at the main
        menu (start_campaign sent again once if the menu still answers 45 s later), the faction's intro skipped (tools/tests/
        skip_intro.lua), ready when the intro reports complete and the end turn button is active, then 4 s for the game's fade back
        to picture. Off (--option skip_intro=0): today's waits exactly (10 s, 8 s, the button polled every 3 s). end_turn_limit
        None: not waiting for the button (crew_cycle.json sessions without wait_end_turn)."""
        start = f'frontend.start_campaign("wh3_main_combi", "wh3_main_combi", "{faction}"); return 1'
        self.wait_mode("frontend", 240)
        self.mark("frontend answers")
        if not self.skip_intro:
            time.sleep(10)
            self.log(self.plain(start, 10)["result"])
            self.mark("start_campaign sent")
            self.wait_mode("campaign", 900)
            self.mark("first tick (campaign Lua answers)")
            time.sleep(8)
            if end_turn_limit:
                end = time.time() + scaled(end_turn_limit)
                while time.time() < end and self.visible("button_end_turn") in ("-", "inactive"):
                    time.sleep(3)
            self.mark("map ready (end turn button polled, no skip)")
            return
        time.sleep(3)
        self.log(self.plain(start, 10)["result"])
        self.mark("start_campaign sent")
        sent, again = time.time(), False
        end = sent + scaled(900)
        while True:
            self.check_time()
            now = self.mode(1.5)
            if now == "campaign":
                break
            if now == "frontend" and not again and time.time() - sent > 45:     # the campaign's loading stops the menu's Lua within seconds
                self.log("start_campaign again: the main menu still answers 45 s after the call", self.plain(start, 10)["result"])
                again = True
            if time.time() > end:
                raise TimeoutError("mode campaign not reached in 900 s")
            time.sleep(0.5)
        self.mark("mode campaign")
        self.mark("first tick (campaign Lua answers)")
        self.timeline_lua(True)
        ready = ('local b = mtb.find("button_end_turn", true); return (b and tostring(b:CurrentState()) or "-") .. " | " .. '
                 '(_G.mtb_skip_intro and _G.mtb_skip_intro.report() or "no skip_intro")')
        end = time.time() + scaled(end_turn_limit or 200)
        active_since, text = None, ""
        while time.time() < end:
            self.check_time()
            text = str(self.plain(ready, 5)["result"])
            button = text.split(" | ")[0]
            if button == "active":
                active_since = active_since or time.time()
                if "done=true" in text or time.time() - active_since > 20:      # 20 s of an active button: the intro's end was missed
                    break
            else:
                active_since = None
            time.sleep(1)
        self.log("intro", text)
        self.mark("map ready (" + text.split(" | ")[-1][:120] + ")")
        time.sleep(4)       # the fade back to picture: 1 + 1 s after the flyover's skip, the post-intro scene's 3.5 s

    def finish_timeline(self, note=""):
        """<run>/timeline.txt after the game is closed (run_game.py has copied tww3_mtb_events.jsonl into the run folder)."""
        if not self.dir:
            return
        try:
            import session_timeline
            lines = session_timeline.write(self.dir, self.timeline.marks, getattr(self, "launch_started", None),
                                           note or f"skip_intro {'on' if self.skip_intro else 'off'}")
            print("\n".join(lines[:12]), flush=True)
        except Exception as e:     # the timeline must never cost the run's own results
            print("timeline not written:", type(e).__name__, e, flush=True)

    def shot(self, name):
        s = rc.state()
        capture.unminimize_behind(s["pid"])     # the user may have minimized the game: a minimized window paints nothing
        hwnd = capture.find_window(s["pid"])
        if not hwnd:
            self.log("shot", name, "no window")
            return
        capture.save_shot(hwnd, self.dir / f"{name}.png", (s["x_res"], s["y_res"]))

    def memory_mb(self):
        s = rc.state()
        out = subprocess.run(["tasklist", "/FI", f"PID eq {s['pid']}", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout
        digits = re.sub(r"\D", "", out.rsplit('","', 1)[-1])
        return int(digits) // 1024 if digits else None

    def sim_ms(self):
        """The battle's clock in ms."""
        row = self.plain("return bm:time_elapsed_ms()", 8)
        try:
            return float(row["result"]) if row["ok"] else None
        except (TypeError, ValueError):
            return None

    def sim_rate(self, sim_start, real_start):
        now = self.sim_ms()
        if sim_start is None or now is None:
            return None
        return round((now - sim_start) / 1000 / (time.time() - real_start), 2)

    def tick_rate(self, seconds=10):
        """How often a 1 ms real-time callback fires. It cannot fire more than once a frame, so this approximates frames per second."""
        self.plain("_G.mtb_ticks = 0; core.tm:repeat_real_callback(function() _G.mtb_ticks = _G.mtb_ticks + 1 end, 1, 'tww3_mtb_ticks'); return 1", 8)
        begin = time.time()
        time.sleep(seconds)
        row = self.plain("core.tm:remove_real_callback('tww3_mtb_ticks'); return _G.mtb_ticks", 8)
        try:
            return round(float(row["result"]) / (time.time() - begin), 1)
        except (TypeError, ValueError):
            self.log("ticks", row["result"])
            return None

    def script(self, name, **values):
        code = "".join(f'{k} = "{v}"\n' for k, v in values.items()) + (TESTS / name).read_text(encoding="utf-8")
        return self.plain(code)

    def visible(self, name):
        row = self.plain(f'local b = mtb.find("{name}", true); return b and tostring(b:CurrentState()) or "-"', 5)
        return row["result"] if row["ok"] else "-"

    def click(self, name):
        return self.plain(f'return mtb.click("{name}")', 5)["result"]

    def choose(self, choice):
        code = "".join(f'assert(tww3_mtb_crew.set("{g}", "{o}"))\n' for g, o in choice.items())
        row = self.plain(code + "return tostring(tww3_mtb_crew.status) .. ' ' .. mtb.dump(tww3_mtb_crew.get())", 15)
        self.log("choice", row["result"])
        return row

    def open_panel(self):
        time.sleep(3)
        for attempt in range(round(scaled(8))):
            if self.visible("button_attack") != "-":
                return
            self.log("blockers", self.script("dismiss_blockers.lua")["result"])
            self.log("attack", self.script("attack_nearest.lua")["result"])
            for _ in range(8):
                time.sleep(1)
                if self.visible("button_attack") != "-":
                    return
        self.shot("no_panel")
        raise TimeoutError("the pre-battle panel did not open")

    def back_on_map(self, limit=40):
        for attempt in range(round(scaled(limit))):
            if self.visible("button_end_turn") != "-":
                return True
            for name in ("button_captive_option_kill", "button_dismiss", "button_set_win", "button_continue", "button_dismiss_results", "button_accept"):
                if self.visible(name) != "-":
                    self.log(self.click(name))
                    break
            time.sleep(2)
        self.shot("not_on_map")
        return False

    def seats_ok(self, text, choice):
        """Counts the seats whose man in the battle really has the row of the chosen option."""
        groups = OPTIONS["groups"]
        lines = str(text).split("\n")
        good, bad = 0, []
        full = dict(self.current)
        full.update(choice)
        # the new panel's Malakai at the rail (tools/tests/crew_hire_session.py sets it): his seat carries his row, the helm the crew captain
        mk = getattr(self, "malakai", None)
        if mk:
            line = next((x for x in lines if f" {mk['helm_seat']} " in x), "")
            if f" {mk['helm_row']} " in line:
                good += 1
            else:
                bad.append(mk["helm_seat"])
        probe = (mk or {}).get("probe") or {}      # the session's rail probe: {seat: its row} (tools/tests/crew_hire_session.py PROBE)
        for group, option in full.items():
            opt = groups[group]["options"][option]
            for seat in groups[group]["seats"]:
                line = next((x for x in lines if f" {seat} " in x), "")
                if mk and seat == mk["seat"]:
                    ok = f" {mk['row']} " in line
                elif seat in probe:
                    ok = f" {probe[seat]} " in line
                elif opt.get("empty"):
                    ok = " mtb_bp_empty " in line
                elif opt.get("stock"):
                    ok = "wh3_dlc25_dwf_veh_thunderbarge_grungni" in line or f" mtb_bp_{option}_" in line
                else:
                    ok = f" mtb_bp_{option}_" in line
                if ok:
                    good += 1
                else:
                    bad.append(seat)
        return good, bad

    def gpu_note(self):
        """Which card runs the game: the process table of nvidia-smi, written to the log."""
        try:
            out = subprocess.run(["nvidia-smi", "pmon", "-c", "1"], capture_output=True, text=True, errors="replace", timeout=30).stdout
            line = next((x for x in out.splitlines() if "warhammer" in x.lower()), "Warhammer3 is not on the NVIDIA card")
            used = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used", "--format=csv,noheader"], capture_output=True, text=True, errors="replace", timeout=30).stdout.strip()
            self.log("gpu", " ".join(line.split()), "|", used)
        except (OSError, subprocess.SubprocessError) as e:
            self.log("gpu check failed", e)

    def hold(self, seconds):
        """Waits for commands from outside (tools/rc.py, tools/far_view.py) until build/crew/cycle/CONTINUE appears."""
        flag = OUT / getattr(self, "hold_flag", "CONTINUE")
        flag.unlink(missing_ok=True)
        self.log("hold", seconds)
        end = time.time() + seconds
        while time.time() < end and not flag.exists():
            self.check_time()
            time.sleep(1)
        flag.unlink(missing_ok=True)
        self.log("hold over")

    def battle(self, spec):
        self.battle_no += 1
        label = spec["label"]
        self.log("=== battle", label, spec.get("choice"))
        if spec.get("from_game"):       # the crew the buildings chose: nothing is set by the test
            self.sync_current()
        row = self.choose(spec.get("choice", {}))
        if not row["ok"]:
            raise RuntimeError(row["result"])
        self.current.update(spec.get("choice", {}))
        result = {"session": self.name, "label": label, "choice": dict(self.current), "status": row["result"], "memory_before_mb": self.memory_mb()}
        if spec.get("expect_status"):
            result["status_ok"] = spec["expect_status"] in str(row["result"])
        units = {"mtb_units": spec["units"]} if spec.get("units") else {}
        self.log("spawn", self.script("spawn_fight.lua", **units)["result"])
        self.open_panel()
        if spec.get("autoresolve"):
            self.log(self.click("button_autoresolve"))
            time.sleep(4)
            result["back_on_map"] = self.back_on_map()
            self.shot(f"{label}_auto")
            result["kind"] = "autoresolve"
            self.save_result(result)
            return
        self.log(self.click("button_attack"))
        self.wait_mode("battle", 300)
        time.sleep(4)
        men = self.lua("return C.men()", 20)
        (self.dir / f"men_{label}.txt").write_text(str(men["result"]), encoding="utf-8")
        if spec.get("from_game"):
            (self.dir / f"read_{label}.txt").write_text(str(self.plain((TESTS / "battle_read.lua").read_text(encoding="utf-8"), 15)["result"]), encoding="utf-8")
        if men["ok"]:
            result["seats_ok"], result["seats_bad"] = self.seats_ok(men["result"], {})
            self.log("seats", result["seats_ok"], result["seats_bad"][:6])
        else:
            result["seats_ok"], result["seats_bad"] = None, ["no memory access: " + str(men["result"])[:80]]
        if spec.get("ammo_set"):        # a group's start for this battle (tools/tests/crew_hire_session.py: the rail probe's six men share his)
            result["ammo_set"] = str(self.ammo_set({"ammo": spec["ammo_set"]}))
            self.log("ammo set", spec["ammo_set"], result["ammo_set"])
        self.gpu_note()
        wanted = spec.get("shots", True)
        for cam in SPEC["cameras"] if wanted else []:
            if isinstance(wanted, list) and cam["name"] not in wanted:
                continue
            self.lua(f'return C.camera({cam["f"]},{cam["r"]},{cam["u"]},{cam["tf"]},{cam["tr"]},{cam["tu"]},{cam["fov"]})', 10)
            time.sleep(1.5)
            self.shot(f'{label}_{cam["name"]}')
        result["seat_shots"] = self.seat_shots(label, spec.get("seat_shots") or [], 1.5)
        self.plain("bm:end_current_battle_phase(); return 1", 5)
        time.sleep(3)
        if spec.get("order_side"):
            # the barge keeps the nearest enemy abeam on one side instead of attacking it (tools/tests/crew_lib.lua C.order_side; the rail probe);
            # set before the fight's script, whose first C.order() then already keeps the side
            o = spec["order_side"]
            self.log("order side", self.plain(f"_G.mtb_order_side = {{side = '{o['side']}', dist = {float(o['dist'])}}}; return 1", 5)["result"])
        self.log("fight", self.lua((TESTS / "crew_fight.lua").read_text(encoding="utf-8"), 10)["result"])
        # prelude: battle helpers of a session (tools/tests/*.lua, crew_lib first), then its setup line (tools/tests/crew_places_session.py: the
        # enemy held still, the places' order); order_code: the order given every 5 s instead of C.order() (default)
        for name in spec.get("prelude") or []:
            self.log("prelude", name, self.lua((TESTS / name).read_text(encoding="utf-8"), 10)["result"])
        if spec.get("prelude_code"):
            self.log("prelude code", self.lua(spec["prelude_code"], 10)["result"])
        order_code = spec.get("order_code") or "C.order()"
        if "abilities" in spec:     # the unit's abilities, as the battle has them: is the harpoon there
            read = str(self.plain((TESTS / "battle_read.lua").read_text(encoding="utf-8"), 15)["result"])
            result["harpoon"] = "spear_of_grungni" in read
            result["harpoon_ok"] = result["harpoon"] == spec["abilities"]
            self.log("harpoon", result["harpoon"], "expected", spec["abilities"])
        if spec.get("burner"):      # the barge's own ability: the mission "Призыв Духа" counts it
            time.sleep(4)
            self.log("burner", self.script("battle_ability.lua")["result"])
        fired_at = None
        started = time.time()
        stats = []
        limit = scaled(spec.get("fight", FIGHT_LIMIT))
        extra = scaled(spec.get("after_fire", 12))
        sim_start = self.sim_ms()
        # until_shots: the fight goes on until this ammunition group (src/tww3_mtb_ammo.lua: «malakai», his own rifle at the rail) has fired, then
        # after_fire seconds more; fire_frames_on: the fire's frames at that group's first counted shot, not at the crew's first fire (a fallback
        # 30 s after the crew's first fire, logged). The group's shots are the module's count of projectiles of its weapon's own record.
        group = spec.get("until_shots")
        frames_on = spec.get("fire_frames_on")
        watch_group = group or frames_on
        group_at, group_shots, frames_done = None, None, False
        # shot_frames: [{seat, frames, burst, gap}]: each seat's frames taken at ITS OWN counted shot (src/tww3_mtb_ammo.lua seat_shots), not at
        # the crew's first fire: a battle callback every 100 ms of battle time slows the battle to a tenth the moment the seat's count moves
        # (SHOT_WATCH), the driver sees it within half a second and shoots the seat's frames in a burst, then speed 3 and the next seat
        pending = {f["seat"]: f for f in spec.get("shot_frames") or []}
        result["shot_frames"] = {}
        # groups_watch: each ammunition group's first counted shot and the distance then; harpoon: {key, after_fire, max_range, frames} the ability
        # once by the controller (tools/tests/places_fight.lua P.harpoon); until_code: Lua answering «done …» once the session's fight is over
        # (the places: every group of the plan fired, the harpoon out), then after_fire seconds more; the shot frames still go on their own
        group_first, harpoon, harpoon_out = {}, spec.get("harpoon"), {}
        until_code, until_at = spec.get("until_code"), None
        if pending:
            self.log("shot watch", self.plain(SHOT_WATCH.replace("@SEATS@", ",".join(pending)), 8)["result"])
        next_stats = 0
        while time.time() - started < limit:
            if pending:
                # half-second polls of the watch between the 5 s stats
                while time.time() < next_stats and pending:
                    time.sleep(0.5)
                    hit = str(self.plain("local W = _G.mtb_shot_watch; return W and W.hit and (W.hit .. ' ' .. W.n .. ' ' .. W.t) or '-'", 5)["result"])
                    if hit != "-" and hit.split()[0] in pending:
                        seat, n_shot = hit.split()[0], hit.split()[1]
                        f = pending.pop(seat)
                        self.log("shot of", seat, "count", n_shot, "battle ms", hit.split()[2])
                        try:
                            lines = self.seat_shots(f"{label}_firing", f["frames"], f.get("settle", 0.5), f.get("burst", 3), f.get("gap", 0.4))
                        finally:
                            left = ",".join(pending)
                            self.plain(SHOT_WATCH.replace("@SEATS@", left) if left else "bm:remove_callback('mtb_shot_watch'); _G.mtb_shot_watch = nil; return 1", 8)
                            self.lua("bm:modify_battle_speed(3); return 1", 8)
                        result["shot_frames"][seat] = {"at_count": int(n_shot), "real_s": round(time.time() - started), "frames": lines}
                if time.time() < next_stats:
                    continue
            else:
                time.sleep(5)
            next_stats = time.time() + 5
            r = self.lua(f"local o = {order_code}; return C.stats() .. ' order=' .. tostring(o):gsub(' ', '_')", 8)
            stats.append(str(r["result"]))
            m0 = re.search(r"near=(\d+)", str(r["result"]))
            if spec.get("groups_watch"):
                # every ammunition group's count, poll by poll: the first poll a group's count is above 0 names the distance to the nearest
                # enemy then (the range it fired at, within 5 s)
                g = str(self.plain("local r = tww3_mtb_ammo and tww3_mtb_ammo.read() or {}; local t = {}; for k, x in pairs(r) do t[#t + 1] = k .. '=' .. "
                                   "tostring(x.shots) end; return table.concat(t, ',')", 8)["result"])
                stats[-1] += " groups=" + g
                for k, n in re.findall(r"(\w+)=(\d+)", g):
                    if int(n) > 0 and k not in group_first:
                        group_first[k] = {"real_s": round(time.time() - started), "near": int(m0.group(1)) if m0 else None, "shots": int(n)}
                        self.log("group fired first", k, group_first[k])
            if harpoon and not harpoon_out.get("fired") and fired_at and time.time() - fired_at >= harpoon.get("after_fire", 5):
                # the harpoon: the unit's ability by its controller, as the player's click on it gives it, once, on the nearest enemy within its range.
                # The camera is on the balloon's nose BEFORE the call, the battle slowed (half speed: the throw takes 1-2 battle s, run 20261128-025605
                # saw the nose empty 1-2 s after the call), then a burst from the call: <label>_harpoon_<frame>_call00.png every 0.4 s real time; the
                # second frame after them. The facts of the throw come from the game (places_fight.lua P.harpoon_state), not from can_perform.
                frames = harpoon.get("frames") or []
                cams = [next(c for c in SPEC["cameras"] if c["name"] == n) for n in frames]
                self.lua(f"bm:modify_battle_speed({harpoon.get('speed', 0.5)}); return 1", 8)
                try:
                    if cams:
                        cam = cams[0]
                        self.lua(f'return C.camera({cam["f"]},{cam["r"]},{cam["u"]},{cam["tf"]},{cam["tr"]},{cam["tu"]},{cam["fov"]})', 10)
                        time.sleep(harpoon.get("settle", 0.8))
                        self.shot(f"{label}_harpoon_{frames[0]}_before")
                    h = str(self.lua(f"return _G.mtb_places.harpoon({float(harpoon.get('max_range', 290))})", 8)["result"])
                    harpoon_out.setdefault("tries", []).append(h)
                    if h.startswith("fired"):
                        harpoon_out["fired"] = h
                        harpoon_out["real_s"] = round(time.time() - started)
                        shots = []
                        if cams:
                            for k in range(harpoon.get("burst", 8)):
                                name = f"{label}_harpoon_{frames[0]}_call{k:02d}"
                                self.shot(name)
                                shots.append(name)
                                time.sleep(0.4)
                        for name, cam in zip(frames[1:], cams[1:]):
                            self.lua(f'return C.camera({cam["f"]},{cam["r"]},{cam["u"]},{cam["tf"]},{cam["tr"]},{cam["tu"]},{cam["fov"]})', 10)
                            time.sleep(0.6)
                            for k in range(3):
                                self.shot(f"{label}_harpoon_{name}" + (f"_burst{k + 1}" if k else ""))
                                time.sleep(0.4)
                        harpoon_out["frames"] = shots
                finally:
                    self.lua("bm:modify_battle_speed(3); return 1", 8)
                if harpoon_out.get("fired"):
                    time.sleep(4)
                    harpoon_out["after"] = str(self.lua("return _G.mtb_places.harpoon_state()", 8)["result"])
                self.log("harpoon", harpoon_out)
            if until_code:
                u = str(self.lua(f"return {until_code}", 8)["result"])
                stats[-1] += " until=" + u.replace(" ", "_")
                if u.startswith("done") and until_at is None:
                    until_at = time.time()
                    self.log("until done", u, "at", round(until_at - started), "s")
            if spec.get("seat_report"):     # when each seat fired, poll by poll
                stats[-1] += " seats=" + str(self.plain("return tww3_mtb_ammo and tww3_mtb_ammo.seat_report and tww3_mtb_ammo.seat_report() or '-'", 8)["result"]).replace(" ", ",")
            m = re.search(r"near=(\d+).*pct=([\d.]+) kills=(\d+)", str(r["result"]))
            if m and fired_at is None and (int(m.group(3)) > 0 or float(m.group(2)) < 0.9995):
                fired_at = time.time()
                self.log("fired", r["result"])
            if watch_group:
                g = self.plain(f"local r = tww3_mtb_ammo and tww3_mtb_ammo.read() or {{}}; local g = r['{watch_group}']; return g and g.shots or -1", 8)
                try:
                    group_shots = int(float(g["result"]))
                except (TypeError, ValueError, KeyError):
                    group_shots = None
                stats[-1] += f" {watch_group}_shots={group_shots}"
                if group_shots and group_shots > 0 and group_at is None:
                    group_at = time.time()
                    self.log(f"{watch_group} fired", group_shots, "at", round(group_at - started), "s")
            frames_now = (group_at is not None) if frames_on else (fired_at is not None)
            if frames_on and not frames_now and fired_at and time.time() - fired_at > scaled(30):
                frames_now = True
                self.log(f"{frames_on} has not fired 30 s into the crew's fire: the fire frames now")
            if frames_now and not frames_done:
                frames_done = True
                if spec.get("fire_seat_shots"):
                    # a few seconds into the crew's fire: the seats' frames placed from where the men stand NOW (the barge flies), the battle slowed
                    # to a tenth so it barely moves between the camera and the picture
                    time.sleep(spec.get("fire_shot_after", 3))
                    self.lua("bm:modify_battle_speed(0.1); return 1", 8)
                    try:
                        result["fire_seat_shots"] = self.seat_shots(f"{label}_firing", spec["fire_seat_shots"], 1.2)
                    finally:
                        self.lua("bm:modify_battle_speed(3); return 1", 8)
                if spec.get("fire_shots"):
                    # a few seconds into the crew's fire: what the seats do then (tools/tests/crew_hire_session.py: Malakai at the rail), at speed 1
                    if not spec.get("fire_seat_shots"):
                        time.sleep(spec.get("fire_shot_after", 3))
                    self.lua("bm:modify_battle_speed(1); return 1", 8)
                    for name in spec["fire_shots"]:
                        cam = next(c for c in SPEC["cameras"] if c["name"] == name)
                        self.lua(f'return C.camera({cam["f"]},{cam["r"]},{cam["u"]},{cam["tf"]},{cam["tr"]},{cam["tu"]},{cam["fov"]})', 10)
                        time.sleep(1.2)
                        self.shot(f"{label}_firing_{name}")
                    self.lua("bm:modify_battle_speed(3); return 1", 8)
                    result["fire_shots"] = [f"{label}_firing_{n}" for n in spec["fire_shots"]]
            done_at = until_at if until_code else (group_at if group else fired_at)
            if spec.get("shot_frames") and not pending and not spec.get("fire_window") and not until_code:
                break
            # fire_window: a fixed time of fire after the crew's first (the rail probe: every seat gets the same chance), not until a group's shot
            if spec.get("fire_window"):
                if fired_at and time.time() - fired_at > scaled(spec["fire_window"]):
                    break
            elif done_at and time.time() - done_at > extra and (not until_code or not pending or time.time() - done_at > scaled(45)):
                # until_code: the watched seats still waiting for their own shot get up to 45 s more (the frames at a shot, not at the end)
                break
            if m and spec.get("stop_near") and int(m.group(1)) <= spec["stop_near"] and time.time() - started > scaled(60):
                break
        if pending:
            self.plain("bm:remove_callback('mtb_shot_watch'); _G.mtb_shot_watch = nil; return 1", 8)
            self.lua("bm:modify_battle_speed(0.1); return 1", 8)
            try:
                for seat, f in pending.items():
                    self.log("no counted shot of", seat, "by the fight's end: its firing frames now")
                    lines = self.seat_shots(f"{label}_firing", f["frames"], f.get("settle", 0.5), f.get("burst", 3), f.get("gap", 0.4))
                    result["shot_frames"][seat] = {"at_count": None, "real_s": round(time.time() - started), "frames": lines,
                                                   "note": "no counted shot of this seat by the fight's end: taken then, NOT at a shot"}
            finally:
                self.lua("bm:modify_battle_speed(3); return 1", 8)
        if spec.get("order_side"):
            result["order_side"] = str(self.plain("local O = _G.mtb_order_side or {}; return string.format('polls %d, enemy abeam on the %s within "
                                                  "%.0f m in %d, orders %d, turned round %s, last: %s', O.polls or 0, tostring(O.side), (O.dist or 0) + 30, "
                                                  "O.good or 0, O.orders or 0, tostring(O.flipped or false), tostring(O.last))", 8)["result"])
            self.log("order side", result["order_side"])
        (self.dir / f"stats_{label}.txt").write_text("\n".join(stats), encoding="utf-8")
        self.log("end", stats[-1] if stats else "-")
        result["sim_rate"] = self.sim_rate(sim_start, started)      # battle seconds per real second; 3 is the speed asked for
        result["fight_seconds"] = round(time.time() - started)
        if spec.get("measure"):
            result["ticks_per_s"] = self.tick_rate()
        last = re.search(r"near=(\S+).*pct=([\d.]+) kills=(\d+) hp=(\S+)", stats[-1]) if stats else None
        if last:
            result.update(near=last.group(1), ammo=float(last.group(2)), kills=int(last.group(3)), hp=last.group(4))
        result["min_near"] = min((int(x) for s in stats for x in re.findall(r"near=(\d+)", s)), default=None)
        result["fired"] = fired_at is not None
        if spec.get("groups_watch"):
            result["group_first"] = group_first
        if harpoon:
            result["harpoon_use"] = harpoon_out
        if until_code:
            result["until_done_after"] = round(until_at - started) if until_at else None
            result["until_last"] = str(self.lua(f"return {until_code}", 8)["result"])
        if watch_group:
            result["group_shots"] = {watch_group: group_shots}
            result["group_fired_after"] = round(group_at - started) if group_at else None
            result["fire_frames_at"] = "the group's first shot" if frames_on and group_at else "the crew's first fire"
        if spec.get("seat_report"):
            # the groups, the seats and the seats' shot times in ONE call: one moment of the battle (run 20261128-025605 read the groups and the
            # seats a moment apart: cupolas 7 against 6 + 2); the module of before has no snapshot: the two calls as then
            snap = str(self.plain("if tww3_mtb_ammo.snapshot then return tostring(tww3_mtb_ammo.status) .. ' | ' .. tww3_mtb_ammo.snapshot() end "
                                  "return tostring(tww3_mtb_ammo.status) .. ' | ' .. tww3_mtb_ammo.report() .. ' ## ' .. tww3_mtb_ammo.seat_report()", 8)["result"])
            parts = snap.split(" ## ")
            result["ammo_report"] = parts[0]
            result["seat_report"] = parts[1] if len(parts) > 1 else "no seat_report"
            result["seat_times"] = parts[2] if len(parts) > 2 else ""
            result["unit_shots"] = parts[3] if len(parts) > 3 else ""
            self.log("ammo", result["ammo_report"])
            self.log("seat shots", result["seat_report"])
        elif spec.get("from_game") or spec.get("ammo_report"):
            result["ammo_report"] = str(self.plain("return tostring(tww3_mtb_ammo.status) .. ' | ' .. tww3_mtb_ammo.report()", 8)["result"])
            self.log("ammo", result["ammo_report"])
        if spec.get("lord_after"):      # the lord's unit after the fight, as at deployment (tools/tests/crew_hire_session.py L: alive, commanding, abilities)
            (self.dir / f"read_{label}_after.txt").write_text(str(self.plain((TESTS / "battle_read.lua").read_text(encoding="utf-8"), 15)["result"]), encoding="utf-8")
        if spec.get("fight_cam"):
            # the camera was left where the deployment's last picture put it while the barge flew on (run 20261115-065150: only fog): aimed at
            # the barge where it is now
            cam = next(c for c in SPEC["cameras"] if c["name"] == spec["fight_cam"])
            self.lua(f'return C.camera({cam["f"]},{cam["r"]},{cam["u"]},{cam["tf"]},{cam["tr"]},{cam["tu"]},{cam["fov"]})', 10)
            time.sleep(1.5)
        self.shot(f"{label}_fight")
        if spec.get("late_shots"):
            self.lua("bm:modify_battle_speed(1); if _G.mtb_crew_uc then _G.mtb_crew_uc:halt() end; return 1", 8)
            time.sleep(8)
        for name in spec.get("late_shots", []):
            cam = next(c for c in SPEC["cameras"] if c["name"] == name)
            self.lua(f'return C.camera({cam["f"]},{cam["r"]},{cam["u"]},{cam["tf"]},{cam["tr"]},{cam["tu"]},{cam["fov"]})', 10)
            time.sleep(1.5)
            self.shot(f"{label}_late_{name}")
        if spec.get("far_views") or spec.get("hold"):
            self.lua("bm:modify_battle_speed(1); if _G.mtb_crew_uc then _G.mtb_crew_uc:halt() end; return 1", 8)
            time.sleep(4)
            if spec.get("far_views"):
                far_view.standard(label, spec["far_views"] if isinstance(spec["far_views"], str) else "far_views")
            if spec.get("hold"):
                self.hold(spec["hold"])
            self.lua("bm:modify_battle_speed(1); return 1", 8)
        if spec.get("end_code"):        # the session's own end of the fight (tools/tests/crew_places_session.py: the held enemy released)
            self.log("end code", self.lua(spec["end_code"], 10)["result"])
        self.log(self.script("battle_kill_enemy.lua")["result"])
        for attempt in range(round(scaled(25))):
            if self.visible("button_dismiss_results") != "-":
                break
            if attempt == round(scaled(8)):
                self.plain("bm:end_battle(); return 1", 5)
            time.sleep(3)
        self.log(self.click("button_dismiss_results"))
        self.wait_mode("campaign", 300)
        time.sleep(4)
        result["back_on_map"] = self.back_on_map()
        result["memory_after_mb"] = self.memory_mb()
        result["kind"] = "battle"
        self.save_result(result)

    def ammo_set(self, spec):
        for _ in range(20):
            status = self.plain("return tww3_mtb_ammo and tww3_mtb_ammo.status", 8)["result"]
            if status != "waiting":
                break
            time.sleep(1)
        code = "".join(f'tww3_mtb_ammo.set_ammo("{g}", {n})\n' for g, n in spec.get("ammo", {}).items())
        return self.plain(code + "return tww3_mtb_ammo.status", 8)["result"]

    def ammo_note(self, label, text):
        self.log(label, text)
        with (self.dir / f"ammo_{label}.txt").open("a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + str(text) + "\n")

    def ammo_battle(self, spec):
        """The groups run dry one by one in a real campaign battle; the module's own log and counts go to ammo_<label>.txt.
        spec: choice, ammo {group: shots}, units, wait_dry (groups, or all), watch (battle seconds after they are dry),
        refill {group: shots} and refill_watch: new ammunition, the group must fire exactly that much again."""
        label = spec["label"]
        self.log("=== ammo battle", label, spec.get("choice"), spec.get("ammo"))
        if not spec.get("expect_off"):      # without memreader Plus nothing can be chosen: the stock crew from the tables
            row = self.choose(spec.get("choice", {}))
            if not row["ok"]:
                raise RuntimeError(row["result"])
            self.current.update(spec.get("choice", {}))
        self.log("spawn", self.script("spawn_fight.lua", mtb_units=spec.get("units", "wh_main_grn_inf_goblin_spearmen,wh_main_grn_inf_goblin_spearmen,wh_main_grn_inf_goblin_archers"))["result"])
        self.open_panel()
        self.log(self.click("button_attack"))
        self.wait_mode("battle", 300)
        time.sleep(4)
        self.ammo_note(label, "status after loading: " + str(self.plain("return tww3_mtb_ammo.status", 8)["result"]))
        men = self.lua("return C.men()", 20)
        (self.dir / f"men_{label}.txt").write_text(str(men["result"]), encoding="utf-8")
        status = str(self.ammo_set(spec))
        self.ammo_note(label, "set: " + status)
        if status != "running" and not spec.get("expect_off"):     # nothing to measure: the game closes at once
            raise RuntimeError("ammunition module: " + status)
        self.plain("bm:end_current_battle_phase(); return 1", 5)
        time.sleep(3)
        self.log("fight", self.lua((TESTS / "crew_fight.lua").read_text(encoding="utf-8"), 10)["result"])
        self.log(self.lua((TESTS / "ammo_fight.lua").read_text(encoding="utf-8"), 10)["result"])
        self.log(self.plain("return _G.mtb_ammo_t.keep_enemy()", 10)["result"])
        if spec.get("speed"):
            self.plain(f'bm:modify_battle_speed({spec["speed"]}); return 1', 5)
        started = time.time()
        sim_start = self.sim_ms()
        limit = spec.get("real_limit", 420)
        groups = spec.get("wait_dry", "all")
        watch = spec.get("watch", 30)
        refilled = False
        shot_mid = False
        final = None
        while time.time() - started < limit:
            time.sleep(5)
            self.check_time()
            self.log("order", self.plain("return _G.mtb_ammo_t.order()", 8)["result"])
            self.ammo_note(label, self.plain("return _G.mtb_ammo_t.line()", 8)["result"])
            row = self.plain(f'return _G.mtb_ammo_t.dry_for("{groups}")', 8)
            try:
                dry = float(row["result"])
            except (TypeError, ValueError):
                dry = -1
            if not shot_mid and time.time() - started > 40:
                self.shot(f"{label}_mid")
                shot_mid = True
            if dry >= watch:
                if spec.get("refill") and not refilled:
                    self.ammo_note(label, f"after {dry:.0f} s dry: refill {spec['refill']}")
                    self.ammo_set({"ammo": spec["refill"]})
                    refilled = True
                    groups = ",".join(spec["refill"])
                    watch = spec.get("refill_watch", 60)
                    continue
                break
        self.shot(f"{label}_end")
        final = self.plain("return _G.mtb_ammo_t.line()", 8)["result"]
        self.ammo_note(label, "END " + str(final))
        self.ammo_note(label, "LOG " + str(self.plain("return table.concat(tww3_mtb_ammo.log_lines, ' ; ')", 8)["result"]))
        result = {"session": self.name, "label": label, "kind": "ammo", "choice": dict(self.current), "ammo": spec.get("ammo"), "report": str(final),
                  "sim_rate": self.sim_rate(sim_start, started), "seconds": round(time.time() - started), "refilled": refilled}
        self.save_result(result)
        self.log(self.plain("return _G.mtb_ammo_t.release_enemy()", 8)["result"])
        self.log(self.script("battle_kill_enemy.lua")["result"])
        for attempt in range(round(scaled(25))):
            if self.visible("button_dismiss_results") != "-":
                break
            if attempt == round(scaled(8)):
                self.plain("bm:end_battle(); return 1", 5)
            time.sleep(3)
        self.log(self.click("button_dismiss_results"))
        self.wait_mode("campaign", 300)
        time.sleep(4)
        self.log("back on map", self.back_on_map())

    def ammo_ai_battle(self, spec):
        """Malakai under the AI with little ammunition: the battle must go on, the AI must not break."""
        label = spec["label"]
        self.log("=== ammo battle under the AI", label, spec.get("choice"))
        self.log("choice", self.choose(spec.get("choice", {}))["result"])
        self.current.update(spec.get("choice", {}))
        self.log("meet", self.script("crew_ai_meet.lua")["result"])
        time.sleep(3)
        for attempt in range(round(scaled(10))):
            if self.visible("button_attack") != "-":
                break
            self.log("blockers", self.script("dismiss_blockers.lua")["result"])
            self.log("meet", self.script("crew_ai_meet.lua")["result"])
            time.sleep(6)
        else:
            self.shot("no_panel")
            raise TimeoutError("the pre-battle panel did not open")
        self.log(self.click("button_attack"))
        self.wait_mode("battle", 300)
        time.sleep(4)
        self.ammo_note(label, "status after loading: " + str(self.plain("return tww3_mtb_ammo.status", 8)["result"]))
        self.ammo_note(label, "set: " + str(self.ammo_set(spec)))
        self.plain("bm:end_current_battle_phase(); bm:modify_battle_speed(3); return 1", 5)
        time.sleep(3)
        self.log(self.lua((TESTS / "ammo_fight.lua").read_text(encoding="utf-8"), 10)["result"])
        self.log(self.plain("return _G.mtb_ammo_t.push_player()", 10)["result"])
        started = time.time()
        sim_start = self.sim_ms()
        while time.time() - started < spec.get("watch", 240):
            time.sleep(10)
            self.check_time()
            self.ammo_note(label, self.lua("local p = C.lord_unit():position(); return _G.mtb_ammo_t.line() .. string.format(' at=%d,%d,%d', p:get_x(), p:get_y(), p:get_z())", 8)["result"])
        self.shot(f"{label}_end")
        final = self.plain("return _G.mtb_ammo_t.line()", 8)["result"]
        self.ammo_note(label, "LOG " + str(self.plain("return table.concat(tww3_mtb_ammo.log_lines, ' ; ')", 8)["result"]))
        self.save_result({"session": self.name, "label": label, "kind": "ammo_ai", "report": str(final), "sim_rate": self.sim_rate(sim_start, started)})

    def ai_battle(self, spec):
        """Malakai under the game's AI attacks the player's army; nobody orders his unit. Returns when the time is over."""
        label = spec["label"]
        self.log("=== AI battle", label, spec.get("choice"))
        self.log("choice", self.choose(spec.get("choice", {}))["result"])
        self.log("meet", self.script("crew_ai_meet.lua")["result"])
        time.sleep(3)
        for attempt in range(round(scaled(10))):
            if self.visible("button_attack") != "-":
                break
            self.log("blockers", self.script("dismiss_blockers.lua")["result"])
            self.log("meet", self.script("crew_ai_meet.lua")["result"])
            time.sleep(6)
        else:
            self.shot("no_panel")
            raise TimeoutError("the pre-battle panel did not open")
        self.shot(f"{label}_panel")
        self.log(self.click("button_attack"))
        self.wait_mode("battle", 300)
        time.sleep(4)
        men = self.lua("return C.men()", 20)
        (self.dir / f"men_{label}.txt").write_text(str(men["result"]), encoding="utf-8")
        self.current.update(spec.get("choice", {}))
        result = {"session": self.name, "label": label, "kind": "ai_battle", "choice": dict(self.current)}
        result["seats_ok"], result["seats_bad"] = self.seats_ok(men["result"], {})
        self.plain("bm:end_current_battle_phase(); bm:modify_battle_speed(3); return 1", 5)
        started = time.time()
        stats = []
        sim_start = self.sim_ms()
        while time.time() - started < scaled(spec.get("watch", 150)):
            time.sleep(10)
            r = self.lua("local p = C.lord_unit():position(); return C.stats() .. string.format(' at=%d,%d,%d', p:get_x(), p:get_y(), p:get_z())", 8)
            stats.append(str(r["result"]))
            self.log("stats", r["result"])
            if len(stats) == 6:
                self.lua("return C.camera(-45, -35, 35, 15, 0, 0, 50)", 8)
                time.sleep(1)
                self.shot(f"{label}_wide")
        (self.dir / f"stats_{label}.txt").write_text("\n".join(stats), encoding="utf-8")
        result["sim_rate"] = self.sim_rate(sim_start, started)
        self.shot(f"{label}_end")
        result["stats"] = [stats[0], stats[len(stats) // 2], stats[-1]] if stats else []
        self.save_result(result)

    # ---------------- the progression (docs/design/progression-proposal.md): real orders, the game's own panels ----------------
    def prog(self, code, wait=15):
        """Lua with tools/tests/prog_lib.lua first. Its result goes to the log."""
        lib = (TESTS / "prog_lib.lua").read_text(encoding="utf-8")
        return self.plain(lib + "\nlocal P = _G.mtb_prog\n" + code, wait)

    def prog_file(self, name, **values):
        code = "".join(f'{k} = "{v}"\n' for k, v in values.items()) + (TESTS / name).read_text(encoding="utf-8")
        return self.prog(code)

    def state(self, label, expect=None):
        """The campaign's state: a line of the log and of results.jsonl. expect: parts that must be in the line."""
        row = self.prog("return P.state()")
        text = str(row["result"])
        missing = [part for part in (expect or []) if part not in text]
        self.log("state", label, text)
        self.save_result({"session": self.name, "label": label, "kind": "state", "state": text, "ok": not missing, "missing": missing})
        if not row["ok"]:
            raise RuntimeError(text)
        return text

    def seat_shots(self, prefix, names, settle, burst=1, gap=0.4):
        """The close frames of seats (data/crew_cycle.json «seat_frames»): each frame shot from every candidate position, placed by C.seat_camera
        from the men's own positions in the battle's memory (outward = away from the seat across the deck). Pictures <prefix>_<frame>__<candidate>.png;
        tools/tests/crew_hire_session.py's analysis keeps the first candidate the rigging does not block. burst: that many pictures per candidate,
        gap seconds apart (the firing frames at a seat's own shot: one of them catches the raised rifle and the flash), the extra ones
        <prefix>_<frame>__<candidate>_burst<k>.png. -> {frame: [camera lines]}"""
        out = {}
        frames = SPEC.get("seat_frames") or {}
        for name in names:
            fr = frames.get(name)
            if not fr:
                out[name] = ["no such frame in data/crew_cycle.json seat_frames"]
                continue
            look = fr.get("look") or {}
            lines = []
            for cand in fr["candidates"]:
                if cand.get("camera"):
                    # a proven overview camera's position (SPEC cameras), the point looked at moved onto the seat's man
                    cam = next(c for c in SPEC["cameras"] if c["name"] == cand["camera"])
                    code = f'return C.camera_to_seat({cam["f"]}, {cam["r"]}, {cam["u"]}, "{fr["seat"]}", {look.get("u", 0.8)}, {cand.get("fov", 9)})'
                else:
                    code = (f'return C.seat_camera("{fr["seat"]}", "{fr["across"]}", "{fr["aft"]}", "{fr["fwd"]}", {cand["f"]}, {cand["o"]}, {cand["u"]}, '
                            f'{look.get("f", 0)}, {look.get("o", 0)}, {look.get("u", 0.8)}, {cand.get("fov", fr.get("fov", 30))})')
                r = self.lua(code, 10)
                text = str(r.get("result"))
                lines.append(f'{cand["c"]}: {text}')
                self.log("seat camera", name, cand["c"], text)
                if r.get("ok") and text.startswith("seat "):
                    time.sleep(settle)
                    self.shot(f'{prefix}_{name}__{cand["c"]}')
                    for k in range(2, burst + 1):
                        time.sleep(gap)
                        self.shot(f'{prefix}_{name}__{cand["c"]}_burst{k}')
            out[name] = lines
        # the camera lines beside the pictures: the analysis names a candidate the geometry refused «misplaced»
        if self.dir:
            path = self.dir / "seat_cameras.json"
            known = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            known[prefix] = out
            path.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")
        return out

    def safe_end_turn(self, limit=300, keep_events=False, after_end=None):
        """Ends the turn and waits for the player's next one. Another army's attack on the way is autoresolved.
        after_end: called once right after the end turn was given (the AI's turn is running then): a test's picture of that moment.
        keep_events (tools/tests/crew_hire_session.py, the game's moments at a turn start): what the player's NEW turn opens with (a dilemma,
        an event) is left on the screen: back as soon as the turn number moved on and either the end turn button is active or the game's events
        panel is up; nothing of the new turn is clicked. Before that (the AI's turn) everything is answered as always."""
        begin = self.prog("return cm:turn_number()")["result"]
        self.log("turn", self.script("end_turn.lua")["result"])
        if after_end:
            try:
                after_end()
            except Exception as e:      # a picture never stops a turn end
                self.log("after_end failed", type(e).__name__, e)
        end = time.time() + scaled(limit)
        step = ('for _, n in ipairs({"button_autoresolve", "button_captive_option_kill", "button_dismiss", "button_set_win", "button_continue", "button_dismiss_results"}) do '
                'if mtb.find(n, true) then mtb.click(n); return "clicked " .. n end end '
                'local e = mtb.find("events", true); local a = e and (mtb.find("choice_button", true, e) or mtb.find("button_accept", true, e)); if a then a:SimulateLClick() end '
                'local b = mtb.find("button_end_turn", true); return cm:turn_number() .. " " .. (b and b:CurrentState() or "-")')
        if keep_events:
            # the new turn's own moments are not answered: only the AI's turn is (its events come while the turn number is still the old one)
            step = (f'local was = {int(float(begin))}; local e = mtb.find("events", true); local up = e and e:VisibleFromRoot() and "events" or "-" '
                    'if cm:turn_number() > was then local b = mtb.find("button_end_turn", true); return cm:turn_number() .. " " .. (b and b:CurrentState() or "-") .. " " .. up end '
                    'for _, n in ipairs({"button_autoresolve", "button_captive_option_kill", "button_dismiss", "button_set_win", "button_continue", "button_dismiss_results"}) do '
                    'if mtb.find(n, true) then mtb.click(n); return "clicked " .. n end end '
                    'local a = e and (mtb.find("choice_button", true, e) or mtb.find("button_accept", true, e)); if a then a:SimulateLClick() end '
                    'local b = mtb.find("button_end_turn", true); return cm:turn_number() .. " " .. (b and b:CurrentState() or "-") .. " -"')
        ticks, new_since = 0, None
        while time.time() < end:
            self.check_time()
            row = self.plain(step, 8)
            text = str(row["result"])
            if text.startswith("clicked"):
                self.log(text)
            ticks += 1
            if keep_events:
                parts = text.split()
                if parts and parts[0] == str(int(float(begin)) + 1):
                    new_since = new_since or time.time()
                    # back: the button free or the events panel up; or 12 s into the new turn with something else up (left as it is)
                    if (len(parts) == 3 and (parts[1] == "active" or parts[2] == "events")) or time.time() - new_since > 12:
                        self.log("turn back, the new turn's moments kept", text)
                        time.sleep(1)
                        return
                if ticks % 4 == 0 and parts and parts[0] == str(int(float(begin))):     # the AI's turn only
                    found = self.script("dismiss_blockers.lua")["result"]
                    if found != "{}":
                        self.log("blockers", found)
                if len(parts) == 3 and parts[0] == str(int(float(begin))) and parts[1] == "active":     # the first order was taken away
                    self.log("blockers", self.script("dismiss_blockers.lua")["result"])
                    time.sleep(4)
                    if str(self.plain(step, 8)["result"]) == text:
                        self.log("turn again", self.script("end_turn.lua")["result"])
                time.sleep(3)
                continue
            if ticks % 4 == 0:      # an offer of the AI's, for example, stops the turn with the end turn button hidden
                found = self.script("dismiss_blockers.lua")["result"]
                if found != "{}":
                    self.log("blockers", found)
            if text == f"{int(float(begin)) + 1} active":
                self.log("blockers", self.script("dismiss_blockers.lua")["result"])
                time.sleep(1)
                return
            if text == f"{int(float(begin))} active":      # still the same turn with the button free: something took the first order away
                self.log("blockers", self.script("dismiss_blockers.lua")["result"])
                time.sleep(4)
                if str(self.plain(step, 8)["result"]) == text:
                    self.log("turn again", self.script("end_turn.lua")["result"])
            time.sleep(3)
        self.shot("turn_stuck")
        raise TimeoutError("the next turn did not come")

    # ---------------- the crew panel: clicks inside the game, tools/tests/crew_panel.lua ----------------
    def panel(self, step):
        """step: panel: Lua after the helpers (Q), wait, shot_as, expect: parts that must be in the result, absent: parts that must not."""
        code = (TESTS / "crew_panel.lua").read_text(encoding="utf-8") + "\nlocal Q = _G.mtb_panel\n" + step["panel"]
        row = self.plain(code, 15)
        text = str(row["result"])
        time.sleep(step.get("wait", 0.5))
        if step.get("shot_as"):
            self.shot(step["shot_as"])
        missing = [part for part in step.get("expect", []) if part not in text] + ["NOT " + part for part in step.get("absent", []) if part in text]
        self.log("panel", step.get("label", ""), text)
        if step.get("label") or missing:
            self.save_result({"session": self.name, "label": step.get("label", step["panel"]), "kind": "panel", "state": text, "ok": not missing, "missing": missing})

    def open_character_panel(self):
        self.prog("return P.select_malakai()")
        time.sleep(2)
        self.log(self.click("button_general"))
        time.sleep(3)

    def mount(self, to, shot=None):
        """Steps off or back on through the game's Mount block, by clicks, as the player does."""
        self.open_character_panel()
        self.log(self.prog_file("prog_mount_ui.lua", mtb_step="open")["result"])
        time.sleep(1.5)
        if shot:
            self.shot(shot + "_list")
        self.log(self.prog_file("prog_mount_ui.lua", mtb_step=to)["result"])
        time.sleep(2)
        if shot:
            self.shot(shot)
        self.log(self.click("button_ok"))
        time.sleep(1)

    def order(self, spec):
        """Orders buildings with the game's own command; points and gold come from the script."""
        self.prog("return P.select_malakai()")      # right after a battle the selection is not there yet: an order then does nothing, silently
        time.sleep(3)
        values = {"mtb_build": spec["prog_build"]}
        if spec.get("dev"):
            values["mtb_dev"] = spec["dev"]
        self.prog(f"cm:treasury_mod(P.malakai():faction():name(), {spec.get('gold', 30000)}); return 1")
        self.log("order", self.prog_file("prog_build.lua", **values)["result"])

    def demolish(self, spec):
        """Dismantles one building, ends turns until it is gone. Returns how many turns it took."""
        self.log("dismantle", self.prog_file("prog_build.lua", mtb_dismantle=spec["prog_dismantle"])["result"])
        for turns in range(1, spec.get("max_turns", 8) + 1):
            self.safe_end_turn()
            slots = str(self.prog("return P.slots()")["result"])
            self.log("slots", turns, slots)
            if spec["prog_dismantle"] not in slots.split(","):
                return turns
        return None

    def sync_current(self):
        row = self.plain("return tww3_mtb_crew.get()", 8)
        for group, option in re.findall(r"(\w+)=(\w+)", str(row["result"])):
            self.current[group] = option

    def foot_battle(self, spec):
        """A battle on foot: his stock unit, no barge module, no summon on the ability bar."""
        label = spec["label"]
        self.log("=== battle on foot", label)
        self.log("spawn", self.script("spawn_fight.lua")["result"])
        self.open_panel()
        self.shot(f"{label}_panel")
        self.log(self.click("button_attack"))
        self.wait_mode("battle", 300)
        time.sleep(4)
        read = self.plain((TESTS / "battle_read.lua").read_text(encoding="utf-8"), 15)
        (self.dir / f"foot_{label}.txt").write_text(str(read["result"]), encoding="utf-8")
        self.plain("bm:end_current_battle_phase(); return 1", 5)
        time.sleep(3)
        buttons = self.plain((TESTS / "prog_ability_bar.lua").read_text(encoding="utf-8"), 10)
        self.log("ability bar", buttons["result"])
        self.shot(f"{label}_battle")
        status = self.plain("return tostring(tww3_mtb_ammo and tww3_mtb_ammo.status)", 5)["result"]
        result = {"session": self.name, "label": label, "kind": "foot", "stock_unit": "type=wh3_dlc25_dwf_cha_malakai_makaisson" in str(read["result"]),
                  "summon_button": "spirit_of_grungni" in str(buttons["result"]), "ability_bar": str(buttons["result"])[:400], "ammo_status": status}
        self.log(self.script("battle_kill_enemy.lua")["result"])
        for attempt in range(round(scaled(25))):
            if self.visible("button_dismiss_results") != "-":
                break
            if attempt == round(scaled(8)):
                self.plain("bm:end_battle(); return 1", 5)
            time.sleep(3)
        self.log(self.click("button_dismiss_results"))
        self.wait_mode("campaign", 300)
        time.sleep(4)
        result["back_on_map"] = self.back_on_map()
        self.save_result(result)

    def stress(self, spec):
        code = ("local n = %d; collectgarbage('collect'); local a = collectgarbage('count'); local t0 = os.clock()\n"
                "for i = 1, n do tww3_mtb_crew.apply() end\n"
                "collectgarbage('collect'); return string.format('%%d applies, lua %%.0f -> %%.0f KB, %%.1f s, writes %%d, %%s', n, a, collectgarbage('count'), os.clock() - t0, tww3_mtb_crew.writes, tww3_mtb_crew.status)") % spec["stress"]
        before = self.memory_mb()
        row = self.plain(code, 120)
        time.sleep(3)
        self.save_result({"session": self.name, "label": "stress", "kind": "stress", "memory_before_mb": before, "memory_after_mb": self.memory_mb(), "status": row["result"]})

    def save_result(self, result):
        OUT.mkdir(parents=True, exist_ok=True)
        with RESULTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
        self.log("result", json.dumps({k: v for k, v in result.items() if k not in ("choice", "status")}, ensure_ascii=False))

    def save_game(self, name):
        folder = rg.USER / "save_games"
        before = {p.name: p.stat().st_mtime for p in folder.glob("*.save")}
        self.log("save", self.plain("cm:save(); return 'asked'", 10)["result"])
        end = time.time() + scaled(120)
        last = None
        while time.time() < end:
            time.sleep(3)
            try:           # the game writes under a temporary name first, so files can vanish between the listing and the check
                changed = [(p.name, p.stat().st_size) for p in folder.glob("*.save") if before.get(p.name) != p.stat().st_mtime]
            except OSError:
                continue
            if changed and changed == last:
                self.saves = getattr(self, "saves", []) + [(changed[0][0], name)]
                self.log("saved as", changed[0][0], changed[0][1])
                return
            last = changed
        raise TimeoutError("no save file appeared")


def run_session(name):
    spec = dict(SPEC["sessions"][name])
    if spec.get("join"):        # several sessions in one launch of the game: it takes the focus once
        parts = [SPEC["sessions"][n] for n in spec["join"]]
        spec = dict(parts[0], steps=[step for part in parts for step in part["steps"]], limit=sum(part.get("limit", 1200) for part in parts))
    busy_end = time.time() + 45 * 60
    while crew_session.busy_without_docker():
        if time.time() > busy_end:
            raise SystemExit("still busy")
        time.sleep(60)
    limit = round(scaled(spec.get("limit", 1200)) * LIMIT_SCALE)
    started = time.time()
    session = Session(name, started + limit)
    session.current = {g: v["start"] for g, v in OPTIONS["groups"].items()}
    session.current.update(spec.get("assume", {}))
    cmd = [sys.executable, str(REPO / "tools" / "crew_session.py"), "--label", "cycle_" + name, "--timeout", str(limit + 120), "--packs", *spec.get("packs", ["harness", "campaign"])]
    if spec.get("mods_file"):       # the user's mods, as his used_mods.txt has them
        # faster_loading_script_cache looks only at the packs of used_mods.txt: a changed test pack would run from its old cache. The cache is made again by itself.
        for cached in rg.rb.GAME.glob("loadfast_cache_*.bin"):
            cached.unlink()
        cmd += ["--user-mods-file", str(REPO / spec["mods_file"])]
    elif spec.get("memreader", True):
        cmd += ["--user-mods", "memreader_plus.pack"]
    if spec.get("save"):
        cmd += ["--save", spec["save"], "--args", f"game_startup_mode campaign_load {spec['save']}"]
    if MINIMIZED and not spec.get("new_campaign"):     # minimized in the main menu the Lua timers stand still: no command is answered
        cmd.append("--minimized")
    if IGPU:
        cmd.append("--igpu")
    elif spec.get("high"):
        cmd.append("--high-graphics")
    if EXTRA_SETTINGS:
        cmd += ["--set", *EXTRA_SETTINGS]
    OUT.mkdir(parents=True, exist_ok=True)
    log = (OUT / f"session_{name}.log").open("w", encoding="utf-8")
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    outcome = "failed"
    try:
        time.sleep(2)       # another agent's session may have taken the game first: then run_game.py has refused, and its state file is not ours
        if proc.poll() is not None:
            raise RuntimeError("the session did not start, see " + str(OUT))
        end = time.time() + 60
        while not rg.STATE.exists():
            if proc.poll() is not None or time.time() > end:
                raise RuntimeError("the session did not start, see " + str(OUT))
            time.sleep(1)
        session.dir = Path(rc.state()["run"])
        session.launch_started = rc.state().get("started")
        session.mark("launch (run_game.py)")
        session.log("run", session.dir)
        if spec.get("new_campaign"):        # the intro of a new campaign: skipped unless --option skip_intro=0 (Session.new_campaign)
            session.new_campaign(spec["new_campaign"], spec.get("wait_end_turn"))
        else:
            session.wait_mode("campaign", 900)
            time.sleep(8)
            if spec.get("wait_end_turn"):
                end = time.time() + scaled(spec["wait_end_turn"])
                while time.time() < end and session.visible("button_end_turn") in ("-", "inactive"):
                    time.sleep(3)
        session.shot("map")
        row = session.plain("return tostring(tww3_mtb_crew and tww3_mtb_crew.status) .. ' ' .. mtb.dump(tww3_mtb_crew and tww3_mtb_crew.get())", 15)
        session.log("loaded", row["result"])
        session.save_result({"session": name, "label": "loaded", "kind": "load", "status": row["result"], "memory_mb": session.memory_mb()})
        if spec.get("expect_after_load"):
            for g, o in spec["expect_after_load"].items():
                if f"{g}={o}" not in str(row["result"]):
                    session.log("MISMATCH after load", g, o)
        session.log("blockers", session.script("dismiss_blockers.lua")["result"])
        for step in spec["steps"]:
            session.check_time()
            if step.get("save"):
                session.save_game(step["save"])
            elif step.get("lua"):
                session.log("lua", session.plain(step["lua"], 15)["result"])
            elif step.get("end_turn"):
                session.log("turn", session.script("end_turn.lua")["result"])
                time.sleep(step["end_turn"])
                session.log("blockers", session.script("dismiss_blockers.lua")["result"])
            elif step.get("ammo_ai"):
                session.ammo_ai_battle(step)
            elif step.get("ammo") or step.get("ammo_plain"):
                session.ammo_battle(step)
            elif step.get("ai"):
                session.ai_battle(step)
            elif step.get("stress"):
                session.stress(step)
            elif step.get("prog_state"):
                session.state(step["prog_state"], step.get("expect"))
            elif step.get("panel"):
                session.panel(step)
            elif step.get("prog_lua"):
                session.log("lua", session.prog(step["prog_lua"])["result"])
            elif step.get("prog_build"):
                session.order(step)
            elif step.get("prog_turn"):
                session.safe_end_turn()
            elif step.get("prog_mount"):
                session.mount(step["prog_mount"], step.get("shot_as"))
            elif step.get("prog_dismantle"):
                session.save_result({"session": name, "label": "dismantle " + step["prog_dismantle"], "kind": "dismantle", "turns": session.demolish(step)})
            elif step.get("prog_foot"):
                session.foot_battle(step)
            elif step.get("prog_tree"):
                session.log("tree", session.prog_file("prog_tree.lua", mtb_tree=step["prog_tree"])["result"])
            elif step.get("hold") and not step.get("label"):
                session.hold(step["hold"])
            elif step.get("wait"):
                time.sleep(step["wait"])
            elif step.get("shot"):
                session.shot(step["shot"])
            else:
                session.battle(step)
        outcome = "done"
    except Exception as e:  # the game must be closed in every case
        session.log("ERROR", type(e).__name__, e)
    finally:
        session.mark("stop asked")
        if proc.poll() is None:     # the flag closes whatever session is running: only ours may get it
            rg.STOP.write_text("stop")
        try:
            proc.wait(180)
        except subprocess.TimeoutExpired:
            session.log("session did not end in 180 s")
        session.mark("game gone" if not rg.rb.game_running() else "run_game.py ended, a game is still in tasklist")
        session.finish_timeline()
        session.log("session", name, outcome, "seconds", round(time.time() - started))
        for source, target in getattr(session, "saves", []):
            moved = SAVES / source
            if moved.exists():
                shutil.move(str(moved), SAVES / target)
                session.log("kept save", target)
            else:
                session.log("SAVE MISSING", source)
    return outcome == "done"


def skip_intro_option(items, default=True):
    """(skip_intro, the other NAME=VALUE items) of --option lists: skip_intro=0|1|true|false|off|on."""
    skip, rest = default, []
    for item in items or []:
        name, _, value = item.partition("=")
        if name.strip() != "skip_intro":
            rest.append(item)
            continue
        low = value.strip().lower()
        if low not in ("0", "1", "true", "false", "off", "on"):
            raise SystemExit(f"--option skip_intro={value}: 0 or 1")
        skip = low in ("1", "true", "on")
    return skip, rest


def report():
    rows = [json.loads(line) for line in RESULTS.read_text(encoding="utf-8").splitlines()]
    for r in rows:
        print(json.dumps({k: r.get(k) for k in ("session", "label", "kind", "seats_ok", "fired", "ammo", "kills", "hp", "min_near", "back_on_map", "memory_after_mb", "memory_mb", "sim_rate")}, ensure_ascii=False))


def main():
    global SCALE, LIMIT_SCALE, IGPU, MINIMIZED, EXTRA_SETTINGS, SKIP_INTRO
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["all", "session", "report"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("--igpu", action="store_true")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--limit-scale", type=float, default=1.0)
    ap.add_argument("--minimized", action="store_true")
    ap.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE")
    # session port_probe only (tools/tests/port_probe.py): it has no entry in data/crew_cycle.json, its steps are its own
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--small", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--stash-user-pack", action="store_true")
    # the three sessions above: the neighbour's state/HUMAN_PLAYING is the author's flag for this run (tools/shared_game.py; read only)
    ap.add_argument("--human-flag-ours", action="store_true")
    # skip_intro=0|1 for every session (default 1: Session.new_campaign); the other names: session ship_panel only, a probe answer as an option
    ap.add_argument("--option", action="append", default=[], metavar="NAME=VALUE")
    # session crew_hire only (tools/tests/crew_hire_session.py BREAKS): the dry run with the mod broken on purpose in the fake; it must fail
    ap.add_argument("--break", dest="broken")
    args = ap.parse_args()
    SCALE, LIMIT_SCALE, IGPU, MINIMIZED, EXTRA_SETTINGS = args.scale, args.limit_scale, args.igpu, args.minimized, args.set
    SKIP_INTRO, rest = skip_intro_option(args.option)
    skip = ["--option", f"skip_intro={int(SKIP_INTRO)}"]
    if rest and not (args.what == "session" and args.name in ("ship_panel", "crew_hire", "crew_places")):
        raise SystemExit(f"--option {rest}: only skip_intro outside the sessions ship_panel, crew_hire and crew_places")
    if rest and args.name == "crew_hire" and any(not o.startswith("rail_probe=") for o in rest):
        raise SystemExit(f"--option {rest}: the session crew_hire takes skip_intro and rail_probe only")
    if rest and args.name == "crew_places" and any(not o.startswith("kinds=") for o in rest):
        raise SystemExit(f"--option {rest}: the session crew_places takes skip_intro and kinds only")
    if args.what == "session" and args.name == "crew_places":
        # the panel's other crew places in the game (tools/tests/crew_places_session.py): crew_hire's machinery, one kind set a launch
        sys.path.insert(0, str(TESTS))
        import crew_places_session
        extra = (["--dry-run"] if args.dry_run else []) + (["--small"] if args.small else []) + (["--stash-user-pack"] if args.stash_user_pack else []) + (["--human-flag-ours"] if args.human_flag_ours else [])
        if args.limit:
            extra += ["--limit", str(args.limit)]
        if args.broken:
            extra += ["--break", args.broken]
        for o in rest:      # kinds=a|b|c|d|e (tools/tests/crew_places_session.py KIND_SETS)
            extra += ["--option", o]
        return crew_places_session.main(extra + skip)
    if args.what == "session" and args.name == "port_probe":
        sys.path.insert(0, str(TESTS))
        import port_probe
        extra = (["--dry-run"] if args.dry_run else []) + (["--small"] if args.small else []) + (["--stash-user-pack"] if args.stash_user_pack else []) + (["--human-flag-ours"] if args.human_flag_ours else [])
        if args.limit:
            extra += ["--limit", str(args.limit)]
        return port_probe.main(extra + skip)
    if args.what == "session" and args.name == "ship_panel":
        # the new airship panel in the game (tools/tests/ship_session.py): the probe's machinery, its own steps, the same options
        sys.path.insert(0, str(TESTS))
        import ship_session
        extra = (["--dry-run"] if args.dry_run else []) + (["--small"] if args.small else []) + (["--stash-user-pack"] if args.stash_user_pack else []) + (["--human-flag-ours"] if args.human_flag_ours else [])
        if args.limit:
            extra += ["--limit", str(args.limit)]
        for o in rest:
            extra += ["--option", o]
        return ship_session.main(extra + skip)
    if args.what == "session" and args.name == "crew_hire":
        # the new panel's hire into the old crew mechanics (tools/tests/crew_hire_session.py): ship_panel's machinery, the battle of this file
        sys.path.insert(0, str(TESTS))
        import crew_hire_session
        extra = (["--dry-run"] if args.dry_run else []) + (["--small"] if args.small else []) + (["--stash-user-pack"] if args.stash_user_pack else []) + (["--human-flag-ours"] if args.human_flag_ours else [])
        if args.limit:
            extra += ["--limit", str(args.limit)]
        if args.broken:
            extra += ["--break", args.broken]
        for o in rest:      # rail_probe=0|1 (tools/tests/crew_hire_session.py PROBE)
            extra += ["--option", o]
        return crew_hire_session.main(extra + skip)
    if args.what == "report":
        report()
    elif args.what == "session":
        return 0 if run_session(args.name) else 1
    else:
        for name in SPEC["order"]:
            if not run_session(name):
                print("stopped at", name)
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
