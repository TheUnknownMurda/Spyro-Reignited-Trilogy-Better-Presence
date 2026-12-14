"""config.json: created on first run, every key optional. Unknown or wrong values are reported in plain words and
replaced by the default; the program never stops because of a setting. (Pattern from Dead Rising 2 OTR Better
Presence, MIT, same author.)"""

from __future__ import annotations

import copy
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("spyrorpc")

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
EXAMPLE_PATH = ROOT / "config.example.json"

SAM_CLIENT_ID = "1581824617524240386"  # Sam's application "Spyro Reignited Trilogy" (Sam's choice, 2026-12-14)
OFFICIAL_CLIENT_ID = "1124351995663368222"  # Discord's own "Spyro™ Reignited Trilogy" (detectable list)
ROTATION_ITEMS = ("level", "game", "vitals")
TIMERS = ("session", "level", "none")
TITLES = ("official", "app", "game")
STATUS_DISPLAY = ("name", "state", "details")
LANGUAGES = ("fr", "en", "auto")

STARTER = {"_comment": "Tes réglages. Mets ici seulement les clés que tu veux changer (toutes les clés et leur rôle : "
                       "README > Configuration)."}

DEFAULTS: dict = {
    "client_id": SAM_CLIENT_ID,
    "language": "fr",
    "title": "official",  # the name shown after "Joue à": the official app's "Spyro™ Reignited Trilogy"
    "status_display": "name",
    "timer": "session",
    "emoji": True,
    "images": True,
    "cover_image": "",  # empty: the official app's icon, the "S" (Sam's choice)
    "game_images": {},  # {"1": "https://…", "2": "https://…", "3": "https://…"}
    "character_images": False,  # Sam's choice (2026-12-14): no small image
    "buttons": [],
    "state_rotation": ["level", "game"],
    "rotate_seconds": 20,
    "idle_minutes": 10,
    "show_world": True,
    "show_gems": True,
    "show_dragons": True,
    "show_eggs": True,
    "show_orbs": True,
    "show_talismans": True,
    "show_flight": True,
    "show_lives": True,
    "show_sparx": True,
    "show_skill_points": True,
    "show_time_played": True,
    "show_character": True,
    "show_events": True,
    "show_pause": True,
    "show_idle": True,
    "card_owner": "companion",
    "poll_seconds": 1,
}


def _problem(key: str, value, expected: str) -> str:
    return f'config.json : "{key}" = {json.dumps(value, ensure_ascii=False)} n\'est pas valide ({expected}) ; ' \
           f'valeur par défaut utilisée.'


def _is_url(value) -> bool:
    return isinstance(value, str) and value.startswith("https://") and len(value) <= 256


CHOICES = {"language": LANGUAGES, "timer": TIMERS, "title": TITLES, "status_display": STATUS_DISPLAY,
           "card_owner": ("companion", "game")}


def validate(raw: dict) -> tuple[dict, list[str]]:
    cfg = copy.deepcopy(DEFAULTS)
    problems: list[str] = []
    if not isinstance(raw, dict):
        return cfg, ["config.json ne contient pas un objet JSON ; réglages par défaut utilisés."]
    for key, value in raw.items():
        if key.startswith("_"):
            continue
        if key not in DEFAULTS:
            problems.append(f'config.json : clé inconnue "{key}" (ignorée).')
            continue
        default = DEFAULTS[key]
        if key in CHOICES:
            if value not in CHOICES[key]:
                problems.append(_problem(key, value, " / ".join(f'"{c}"' for c in CHOICES[key])))
                continue
        elif key == "cover_image":
            if not (value == "" or _is_url(value)):
                problems.append(_problem(key, value, 'un lien "https://…" de 256 caractères au plus, ou ""'))
                continue
        elif key == "game_images":
            if not isinstance(value, dict) or not all(k in ("1", "2", "3") and _is_url(v) for k, v in value.items()):
                problems.append(_problem(key, value, '{"1": "https://…", "2": "https://…", "3": "https://…"}'))
                continue
        elif key == "state_rotation":
            if not isinstance(value, list) or not value or any(item not in ROTATION_ITEMS for item in value):
                problems.append(_problem(key, value, "une liste parmi " + ", ".join(ROTATION_ITEMS)))
                continue
        elif key == "buttons":
            if not isinstance(value, list) or len(value) > 2 or not all(
                    isinstance(b, dict) and isinstance(b.get("label"), str) and 0 < len(b["label"]) <= 32
                    and _is_url(b.get("url")) for b in value):
                problems.append(_problem(key, value, '2 boutons au plus : {"label": 32 caractères au plus, '
                                                     '"url": "https://…"}'))
                continue
        elif key == "client_id":
            if not (isinstance(value, str) and value.isdigit()):
                problems.append(_problem(key, value, "un ID d'application Discord, chiffres seulement, entre guillemets"))
                continue
        elif isinstance(default, bool):
            if not isinstance(value, bool):
                problems.append(_problem(key, value, "true ou false"))
                continue
        elif isinstance(default, (int, float)):
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                problems.append(_problem(key, value, "un nombre positif"))
                continue
        cfg[key] = value
    cfg["rotate_seconds"] = max(5, cfg["rotate_seconds"])
    cfg["idle_minutes"] = max(1, cfg["idle_minutes"])
    cfg["poll_seconds"] = min(5, max(0.5, cfg["poll_seconds"]))
    return cfg, problems


def load(path: Path | None = None, create: bool = True) -> tuple[dict, list[str]]:
    path = path or CONFIG_PATH
    if not path.exists():
        if create:
            try:
                # Only the keys you change go here: a full copy would freeze today's defaults
                path.write_text(json.dumps(STARTER, indent=2, ensure_ascii=False), encoding="utf-8")
                log.info("%s créé (réglages par défaut).", path.name)
            except OSError as e:
                return copy.deepcopy(DEFAULTS), [f"Impossible de créer {path} : {e}"]
        return validate({})
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        return copy.deepcopy(DEFAULTS), [f"{path.name} n'est pas du JSON valide ({e}) ; réglages par défaut utilisés."]
    except OSError as e:
        return copy.deepcopy(DEFAULTS), [f"Impossible de lire {path} : {e} ; réglages par défaut utilisés."]
    return validate(raw)


def stamp(path: Path) -> tuple[int, int] | None:
    """Changes whenever the file is saved (None: no file)."""
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size


def reload(path: Path) -> tuple[dict | None, list[str]]:
    """For the running program, after config.json was saved: the new settings, or None when the file can't be used
    right now (half saved, broken JSON). The settings in use then stay, unlike load() which falls back to defaults."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        return None, [f"{path.name} n'est pas du JSON valide ({e}) ; réglages inchangés."]
    except OSError as e:
        return None, [f"Impossible de lire {path} : {e} ; réglages inchangés."]
    return validate(raw)


def log_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "SpyroRPC"


def cache_path() -> Path:
    """Where the engine's places are kept for each build of the game (found once, read at every launch)."""
    return log_dir() / "unreal_cache.json"
