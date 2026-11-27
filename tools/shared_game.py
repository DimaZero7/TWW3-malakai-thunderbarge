"""The game installation shared with the neighbouring project TWW3-batle-ai (CLAUDE.md, «Общая игра с TWW3-batle-ai»).
The ONE place of its paths: every launcher of ours imports them from here.

The neighbour's own rule (read only, see tools/tests/shared_game_test.py, which fails if these drift):
  state/probe_game.lock   one runner holds the game; the text is the holder's token. bridge/launcher/launch.ps1 and
                          ops/guard.* refuse unless their BAI_LOCK_HELD equals that text, so any non-empty line of ours blocks them.
  state/HUMAN_PLAYING     the user plays.
  build/gpu-train.lock    the GPU lock of the training (net/common/gpu.py).
  build/preferences.script.backup.txt   the launcher's copy of the user's preferences.script.txt while its game runs.
The old folder build/steps/ is gone; a file there still counts as busy (a half-moved state).

We write only LOCK, one line «mtb, начало HH:MM», created atomically, and remove it only while it still says what we wrote.
Nothing else is created in the neighbour's tree: without its state/ folder we refuse to launch (the neighbour could not see us).

--human-flag-ours (the author's decision 27.11.2026): the neighbour's session set state/HUMAN_PLAYING on purpose to keep ITS agents off the game
while we work. With the option (HUMAN_OURS = True, set by human_flag_ours()) that one file does not stop our launch; it is logged, read only, never
removed or changed (human_fingerprint() before and after: the run says it is the same file). Without the option the refusal is as before. Every
other mark (the lock, the GPU lock, the settings copy, HUMAN_PLAYING at the old path) and the tasklist check stay.
"""
import hashlib
import os
import re
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NEIGHBOUR_ROOT = REPO.parent / "TWW3-batle-ai"
NEIGHBOUR_STATE = NEIGHBOUR_ROOT / "state"                                       # bridge/config.py STATE, ops/guard.py STATE
LOCK = NEIGHBOUR_STATE / "probe_game.lock"                                       # ops/guard.py LOCK, launch.ps1 $lockFile
HUMAN = NEIGHBOUR_STATE / "HUMAN_PLAYING"                                        # ops/guard.py HUMAN
GPU_LOCK = NEIGHBOUR_ROOT / "build" / "gpu-train.lock"                           # net/common/gpu.py LOCK
NEIGHBOUR_PREFS_BACKUP = NEIGHBOUR_ROOT / "build" / "preferences.script.backup.txt"  # launch.ps1 $prefsBackup
OLD_STEPS = NEIGHBOUR_ROOT / "build" / "steps"                                   # before the neighbour's move: only read
OLD_LOCK = OLD_STEPS / "probe_game.lock"
OLD_HUMAN = OLD_STEPS / "HUMAN_PLAYING"

OUR_LOCK = re.compile(r"^mtb, начало \d\d:\d\d$")


def marks():
    """[(what, path)]: every file whose presence means the game is not ours to start."""
    # the neighbour's launcher slots (ops/guard.ps1, since 11.2026): state/probe_game.1..3.lock, each a runner holding one slot of the game
    return [("probe_game.lock", LOCK)] + [(f"launcher slot {n} lock", NEIGHBOUR_STATE / f"probe_game.{n}.lock") for n in (1, 2, 3)] + [
            ("HUMAN_PLAYING", HUMAN), ("gpu-train.lock", GPU_LOCK),
            ("the neighbour's settings copy", NEIGHBOUR_PREFS_BACKUP),
            ("probe_game.lock at the old path", OLD_LOCK), ("HUMAN_PLAYING at the old path", OLD_HUMAN)]


HUMAN_OURS = False      # --human-flag-ours: state/HUMAN_PLAYING is the author's flag for this project's run (module docstring)


def human_flag_ours(on=True):
    """Sets HUMAN_OURS for this process (the launchers' --human-flag-ours)."""
    global HUMAN_OURS
    HUMAN_OURS = bool(on)
    return HUMAN_OURS


def human_waived(what, path, ours=None):
    """True when this mark does not stop us: HUMAN_PLAYING in the state folder (never the old path) with --human-flag-ours."""
    ours = HUMAN_OURS if ours is None else ours
    return bool(ours) and what == "HUMAN_PLAYING" and Path(path).name == HUMAN.name


def human_fingerprint(path=None):
    """(size, mtime_ns, sha256) of HUMAN_PLAYING, None when absent: read only, to show it was not changed by the run."""
    path = Path(path) if path else HUMAN
    try:
        st, data = path.stat(), path.read_bytes()
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns, hashlib.sha256(data).hexdigest()]


def human_note(path=None):
    """The log line of a launch with --human-flag-ours (None without the option or the file)."""
    path = Path(path) if path else HUMAN
    if not HUMAN_OURS or not path.exists():
        return None
    try:
        first = path.read_text(encoding="utf-8-sig", errors="replace").strip().splitlines()[:1]
    except OSError:
        first = []
    return (f"{path} exists and is taken as ours (--human-flag-ours, the author's decision 27.11.2026): launching; the file is read only, "
            f"not removed or changed; it says «{first[0][:160] if first else ''}»; fingerprint {human_fingerprint(path)}")


def busy_reasons(state=None, human_ours=None):
    """Why we may not start the game, from the files alone ([] when free). state: the folder of LOCK and HUMAN_PLAYING (tests); human_ours: as
    HUMAN_OURS (None: the module's)."""
    given = state is not None
    state = Path(state) if given else NEIGHBOUR_STATE
    reasons = []
    for what, path in marks():
        if given and path.parent == NEIGHBOUR_STATE:
            path = state / path.name
        if path.exists() and not human_waived(what, path, human_ours):
            reasons.append(f"{path} exists")
    if not state.is_dir():
        reasons.append(f"{state} is missing: our lock would be invisible to the neighbour, not creating it there")
    return reasons


def lock_text(now=None):
    return f"mtb, начало {(now or datetime.now()):%H:%M}"


def take_lock(lock=None):
    """Writes our lock (exclusive create) and returns its text; raises SystemExit if it cannot be ours."""
    lock = Path(lock) if lock else LOCK
    if not lock.parent.is_dir():
        raise SystemExit(f"not launching: {lock.parent} is missing, the neighbour would not see our lock (not creating it)")
    text = lock_text()
    try:
        fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        raise SystemExit(f"not launching: {lock} exists ({read_lock(lock)!r})") from None
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return text


def read_lock(lock=None):
    try:
        return Path(lock or LOCK).read_text(encoding="utf-8-sig").strip()
    except OSError:
        return None


def release_lock(text=None, lock=None):
    """Removes the lock only while it says `text` (or, with no text, any line of ours: a cleanup after a crash). True if removed."""
    lock = Path(lock) if lock else LOCK
    now = read_lock(lock)
    if now is None or not (now == text if text else OUR_LOCK.match(now)):
        return False
    lock.unlink()
    return True


def describe():
    """Lines for a dry run: what is checked and where the lock would go."""
    lines = ["shared game (tools/shared_game.py):"]
    for what, path in marks():
        waived = path.exists() and human_waived(what, path)
        lines.append(f"  check {what}: {path} -> {'EXISTS' if path.exists() else 'absent'}"
                     + (" (taken as ours: --human-flag-ours; read only, not removed)" if waived else ""))
    lines.append(f"  state folder {NEIGHBOUR_STATE}: {'present' if NEIGHBOUR_STATE.is_dir() else 'MISSING (launch refused)'}")
    lines.append(f"  lock would be written to {LOCK} = «{lock_text()}»")
    return lines
