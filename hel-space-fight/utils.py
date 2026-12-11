# utils.py - paths, constants, safe save/load and error logging
import json
import os
import sys
import tempfile
import time
import traceback

APP_NAME = "hel-space-fight"
WIDTH, HEIGHT, FPS = 800, 600, 60


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


# --------------------------------------------------------------------------
# Paths (independent of the current working directory)
# --------------------------------------------------------------------------
def base_dir():
    if hasattr(sys, "_MEIPASS"):  # PyInstaller bundle
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def get_asset_path(filename):
    return os.path.join(base_dir(), "assets", filename)


_user_dir = None


def user_data_dir():
    """Writable per-user folder for the save file and crash log.

    The game may be installed under /usr/share (read-only for normal users),
    so nothing is ever written next to the game files.
    """
    global _user_dir
    if _user_dir:
        return _user_dir
    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        root = os.path.expanduser("~/Library/Application Support")
    else:
        root = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    for path in (os.path.join(root, APP_NAME), os.path.join(tempfile.gettempdir(), APP_NAME)):
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, ".write_test")
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
            _user_dir = path
            return path
        except OSError:
            continue
    _user_dir = tempfile.gettempdir()
    return _user_dir


def log_error(message):
    """Append to crash.log; never raises."""
    try:
        with open(os.path.join(user_data_dir(), "crash.log"), "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), message))
    except Exception:
        pass
    try:
        print(message, file=sys.stderr)
    except Exception:
        pass


def log_exception(context):
    log_error("%s\n%s" % (context, traceback.format_exc()))


# --------------------------------------------------------------------------
# Save data (validated, atomic writes, corruption-proof)
# --------------------------------------------------------------------------
DEFAULTS = {
    "high_score": 0,
    "best_wave": 0,
    "games_played": 0,
    "music_volume": 0.6,
    "sfx_volume": 0.7,
    "difficulty": 1,       # 0 easy, 1 normal, 2 hard
    "screen_shake": True,
    "fullscreen": False,
}


def _num(value, default, lo, hi, as_int=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        return default
    value = clamp(value, lo, hi)
    return int(value) if as_int else float(value)


def sanitize(raw):
    data = dict(DEFAULTS)
    if not isinstance(raw, dict):
        return data
    data["high_score"] = _num(raw.get("high_score"), 0, 0, 10 ** 9, True)
    data["best_wave"] = _num(raw.get("best_wave"), 0, 0, 10 ** 6, True)
    data["games_played"] = _num(raw.get("games_played"), 0, 0, 10 ** 9, True)
    data["music_volume"] = _num(raw.get("music_volume"), DEFAULTS["music_volume"], 0.0, 1.0)
    data["sfx_volume"] = _num(raw.get("sfx_volume"), DEFAULTS["sfx_volume"], 0.0, 1.0)
    data["difficulty"] = _num(raw.get("difficulty"), 1, 0, 2, True)
    data["screen_shake"] = bool(raw.get("screen_shake", True))
    data["fullscreen"] = bool(raw.get("fullscreen", False))
    return data


def _save_path():
    return os.path.join(user_data_dir(), "save.json")


def load_save():
    path = _save_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            return sanitize(json.load(f))
    except FileNotFoundError:
        return dict(DEFAULTS)
    except Exception:
        log_exception("Save file unreadable, starting fresh")
        try:
            os.replace(path, path + ".bak")
        except OSError:
            pass
        return dict(DEFAULTS)


def write_save(data):
    path = _save_path()
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(sanitize(data), f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # atomic: a crash never leaves a half-written save
        return True
    except Exception:
        log_exception("Could not write save file")
        return False
