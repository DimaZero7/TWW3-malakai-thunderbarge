"""The shared game's paths and lock (tools/shared_game.py) against the neighbour's code: py -3.14 tools/tests/shared_game_test.py
Reads TWW3-batle-ai (never writes there) and fails if its lock, HUMAN_PLAYING, GPU lock or settings copy moved away from our constants.
The lock writer is tried on a temp folder only. Skips the neighbour's part with a message when that repo is absent. Prints a line a check."""
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import shared_game as sg  # noqa: E402

failed = 0


def check(name, ok, extra=""):
    global failed
    failed += 0 if ok else 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {extra}"))


def text(rel):
    return (sg.NEIGHBOUR_ROOT / rel).read_text(encoding="utf-8", errors="replace")


def rel(path):
    return path.relative_to(sg.NEIGHBOUR_ROOT).as_posix()


def neighbour():
    cfg, gpy, gps, launch, gpu = (text(p) for p in ("bridge/config.py", "ops/guard.py", "ops/guard.ps1",
                                                     "bridge/launcher/launch.ps1", "net/common/gpu.py"))
    state = re.search(r'^STATE\s*=\s*ROOT\s*/\s*"([^"]+)"', cfg, re.M)
    check("bridge/config.py STATE = ROOT / <our state folder>", state and state.group(1) == rel(sg.NEIGHBOUR_STATE), state and state.group(0))
    for name, path in (("LOCK", sg.LOCK), ("HUMAN", sg.HUMAN)):
        m = re.search(rf'^{name}\s*=\s*STATE\s*/\s*"([^"]+)"', gpy, re.M)
        check(f"ops/guard.py {name} = STATE / {path.name} (= our {rel(path)})", m and state and f"{state.group(1)}/{m.group(1)}" == rel(path), m and m.group(0))
    g_state = re.search(r"^\$GuardState\s*=.*'(\w+)'\)?\s*$", gps, re.M)
    check("ops/guard.ps1 $GuardState is the state folder", g_state and g_state.group(1) == sg.NEIGHBOUR_STATE.name, g_state and g_state.group(0))
    check("ops/guard.ps1 joins 'probe_game.lock' and 'HUMAN_PLAYING'", f"'{sg.LOCK.name}'" in gps and f"'{sg.HUMAN.name}'" in gps)
    l_state = re.search(r"^\$stateDir\s*=\s*Join-Path\s+\$repo\s+'([^']+)'", launch, re.M)
    l_lock = re.search(r"^\$lockFile\s*=\s*Join-Path\s+\$stateDir\s+'([^']+)'", launch, re.M)
    check("launch.ps1 reads <state>/probe_game.lock", l_state and l_lock and f"{l_state.group(1)}/{l_lock.group(1)}" == rel(sg.LOCK),
          (l_state and l_state.group(0), l_lock and l_lock.group(0)))
    check("launch.ps1 checks <state>/HUMAN_PLAYING", f"Join-Path $stateDir '{sg.HUMAN.name}'" in launch)
    # a lock it does not hold stops it: refused unless BAI_LOCK_HELD equals the lock's text (ours never sets it)
    # (since 11.2026 also unless the lock is a dead holder's: ops/guard.ps1 Test-GuardLockDead, a token « pid N id xxxxxxxx» of no process, or an
    # empty file older than 60 s; ours is neither, so it always stops them)
    check("launch.ps1 refuses a lock whose text is not its BAI_LOCK_HELD",
          re.search(r"-not \$env:BAI_LOCK_HELD -or .*-ne \$held\)(?: -and -not \(Test-GuardLockDead .*\))? \{ throw", launch) is not None)
    dead = re.search(r"\$Token -cnotmatch '([^']+)'", gps)
    check("ops/guard.ps1: our lock text is never a dead holder's token (non-empty, not its pid form)",
          dead is not None and sg.lock_text() and re.search(dead.group(1).replace("$", r"\Z"), sg.lock_text()) is None, dead and dead.group(1))
    check("ops/guard.ps1 slot locks state/probe_game.N.lock are among our marks", all(any(p.name == f"probe_game.{n}.lock" for _, p in sg.marks()) for n in (1, 2, 3))
          if "'probe_game.' + $Slot + '.lock'" in gps else True)
    backup = re.search(r"^\$prefsBackup\s*=\s*Join-Path\s+\$repo\s+'([^']+)'", launch, re.M)
    check("launch.ps1 $prefsBackup is our NEIGHBOUR_PREFS_BACKUP", backup and backup.group(1).replace("\\", "/") == rel(sg.NEIGHBOUR_PREFS_BACKUP), backup and backup.group(0))
    gl = re.search(r'^LOCK\s*=\s*ROOT\s*/\s*"(\w+)"\s*/\s*"([^"]+)"', gpu, re.M)
    check("net/common/gpu.py LOCK is our GPU_LOCK", gl and "/".join(gl.groups()) == rel(sg.GPU_LOCK), gl and gl.group(0))


def writer():
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp) / "state"
        lock = state / "probe_game.lock"
        try:
            sg.take_lock(lock)
            check("no state folder: refused", False, "took the lock")
        except SystemExit as e:
            check("no state folder: refused, nothing created", not state.exists(), str(e))
        check("no state folder: busy", any("is missing" in r for r in sg.busy_reasons(state)))
        state.mkdir()
        token = sg.take_lock(lock)
        raw = lock.read_bytes()
        check("lock is one line «mtb, начало HH:MM» in UTF-8, no BOM", raw == (token + "\n").encode("utf-8") and sg.OUR_LOCK.match(token), raw)
        check("ops/guard.py reads it as the same text (utf-8-sig, strip)", lock.read_text(encoding="utf-8-sig").strip() == token)
        try:
            sg.take_lock(lock)
            check("second take refused", False)
        except SystemExit:
            check("second take refused (exclusive create)", True)
        check("release with another text keeps it", not sg.release_lock("mtb, начало 00:00", lock) and lock.exists())
        check("release with our text removes it", sg.release_lock(token, lock) and not lock.exists())
        lock.write_text("label live 2026-11-14T10:00:00 pid 1\n", encoding="utf-8")
        check("cleanup never removes the neighbour's lock", not sg.release_lock(None, lock) and lock.exists())


def human_flag():
    """--human-flag-ours: state/HUMAN_PLAYING alone stops nothing with it, everything else still does; the file is never touched."""
    import time
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state, build = root / "state", root / "build"
        state.mkdir(); build.mkdir()
        saved = {k: getattr(sg, k) for k in ("GPU_LOCK", "NEIGHBOUR_PREFS_BACKUP", "OLD_LOCK", "OLD_HUMAN", "HUMAN_OURS")}
        try:
            sg.GPU_LOCK, sg.NEIGHBOUR_PREFS_BACKUP = build / "gpu-train.lock", build / "preferences.script.backup.txt"
            sg.OLD_LOCK, sg.OLD_HUMAN = build / "steps" / "probe_game.lock", build / "steps" / "HUMAN_PLAYING"
            human = state / "HUMAN_PLAYING"
            human.write_text("set by the orchestrator: the owner took the game\n", encoding="utf-8")
            os_time = human.stat().st_mtime_ns
            fp = sg.human_fingerprint(human)
            sg.human_flag_ours(False)
            check("without the option: HUMAN_PLAYING refuses (as before)", any("HUMAN_PLAYING" in r for r in sg.busy_reasons(state)), sg.busy_reasons(state))
            check("without the option: no note", sg.human_note(human) is None)
            sg.human_flag_ours(True)
            check("with the option: HUMAN_PLAYING alone stops nothing", sg.busy_reasons(state) == [], sg.busy_reasons(state))
            note = sg.human_note(human) or ""
            check("with the option: the log line names the file and says it is not touched", str(human) in note and "not removed or changed" in note, note)
            for what, path in (("probe_game.lock", state / "probe_game.lock"), ("gpu-train.lock", sg.GPU_LOCK), ("the settings copy", sg.NEIGHBOUR_PREFS_BACKUP),
                               ("HUMAN_PLAYING at the old path", sg.OLD_HUMAN)):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x\n", encoding="utf-8")
                reasons = sg.busy_reasons(state)
                check(f"with the option: {what} still refuses", any(str(path) in r for r in reasons), reasons)
                path.unlink()
            check("no state folder still refuses with the option", any("is missing" in r for r in sg.busy_reasons(root / "nothing")))
            time.sleep(0.01)
            check("the option never changed HUMAN_PLAYING (size, mtime, sha256)", human.exists() and sg.human_fingerprint(human) == fp and human.stat().st_mtime_ns == os_time)
        finally:
            for k, v in saved.items():
                setattr(sg, k, v)
    # the launchers: the option reaches run_game.py; nothing of ours writes or removes HUMAN_PLAYING
    tools = REPO / "tools"
    rg = (tools / "run_game.py").read_text(encoding="utf-8")
    check("run_game.py takes --human-flag-ours and sets it before its busy check",
          '"--human-flag-ours"' in rg and rg.index("human_flag_ours(args.human_flag_ours)") < rg.index("busy = rb.busy_reasons()"))
    cc = (tools / "crew_cycle.py").read_text(encoding="utf-8")
    check("crew_cycle.py session … passes --human-flag-ours to the three sessions", cc.count('(["--human-flag-ours"] if args.human_flag_ours else [])') == 3)
    for name in ("port_probe.py", "ship_session.py", "crew_hire_session.py"):
        t = (tools / "tests" / name).read_text(encoding="utf-8")
        check(f"tests/{name}: its _session launch passes the option to run_game.py", '(["--human-flag-ours"] if args.human_flag_ours else [])' in t
              and 'sg.human_flag_ours(getattr(args, "human_flag_ours", False))' in t)
    writes = []
    for path in list(tools.glob("*.py")) + list((tools / "tests").glob("*.py")):
        if path.name == "shared_game_test.py":
            continue
        for no, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search(r"HUMAN\b.*\.(unlink|write_text|write_bytes|rename|replace)\(|(unlink|remove)\(.*HUMAN", line):
                writes.append(f"{path.name}:{no}")
    check("no tool of ours writes or removes HUMAN_PLAYING", not writes, writes)


def main():
    for what, path in sg.marks():
        check(f"{what} is inside the neighbour's repo", sg.NEIGHBOUR_ROOT in path.parents)
    check("our lock is written in the state folder", sg.LOCK.parent == sg.NEIGHBOUR_STATE)
    if (sg.NEIGHBOUR_ROOT / "bridge" / "config.py").exists():
        neighbour()
    else:
        print(f"skip the neighbour's code: {sg.NEIGHBOUR_ROOT} is absent")
    writer()
    human_flag()
    print("failed:", failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
