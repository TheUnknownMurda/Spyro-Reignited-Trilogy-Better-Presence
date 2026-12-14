"""Game state -> Discord activity. Pure: everything it needs (state, settings, language, time, idle time) is passed in.

    details     = where: the level and its world ("📍 Collines de pierre · Monde des Artisans"), or the main menu
    state       = what moves: a strong state (cutscene, pause, respawn, event, boss fight) or a rotating line
                  (this level's counters, the whole game's counters, lives and Sparx)
    large image = the official app's cover; tooltip: which game, who is played (when not Spyro), lives, Sparx,
                  skill points, time played
    small image = off by default (Sam's choice): with "character_images", who is played, and the vitals move to
                  its tooltip
    name        = "Spyro™ Reignited Trilogy", the official app's name, whatever the Discord application used
Nothing is written twice between the lines and the tooltips (README "Ce qui est affiché").
"""

from __future__ import annotations

import re

from . import data
from .i18n import EMOJI, number, plural, text
from .state import GameState

ACTIVITY_PLAYING = 0
PAD = chr(0x2800)  # blank Braille pattern: visible as nothing, not trimmed by Discord
MAX_TEXT = 128
MAX_URL = 256
STATUS_DISPLAY_TYPES = {"name": 0, "state": 1, "details": 2}


def _length(s: str) -> int:
    """Length the way Discord counts it (UTF-16 units: an emoji counts as 2)."""
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def truncate(value: str | None, maximum: int = MAX_TEXT, minimum: int = 2) -> str | None:
    """The one place every card text goes through (copied from Dead Rising 2 OTR Better Presence, MIT, same author).
    Line breaks become " | ", spaces are collapsed, a text longer than `maximum` is cut on a character boundary and
    ends with "…", one shorter than `minimum` is padded. Returns None for an empty text."""
    if value is None:
        return None
    s = str(value).encode("utf-16-le", "surrogatepass").decode("utf-16-le", "ignore")  # drop lone surrogates
    s = re.sub(r"\s*[\r\n]+\s*", " | ", s.strip())  # strip first: a blank text with a line break is no "|"
    s = re.sub(r"[\x00-\x1f\x7f]", "", s)
    s = re.sub(r"[ \t]+", " ", s).strip()
    if not s:
        return None
    if _length(s) > maximum:
        kept, length = [], 0
        for ch in s:
            length += _length(ch)
            if length > maximum - 1:
                break
            kept.append(ch)
        s = "".join(kept).rstrip() + "…"
    while _length(s) < minimum:
        s += PAD
    return s


def _url(value) -> str | None:
    if isinstance(value, str) and value.startswith("https://") and len(value) <= MAX_URL:
        return value
    return None


def _e(cfg: dict, key: str) -> str:
    return (EMOJI[key] + " ") if cfg.get("emoji", True) else ""


def _join(parts) -> str:
    return " · ".join(p for p in parts if p)


def _name(names: dict | None, lang: str) -> str | None:
    return (names or {}).get(lang) or (names or {}).get("en")


def place(s: GameState, cfg: dict, lang: str) -> str | None:
    """"Collines de pierre · Monde des Artisans", or "Monde des Artisans" in a homeworld."""
    entry = data.level(s.level)
    if entry is None:
        return None
    world = data.world_of(s.level)
    if entry["home"]:
        return _name(world["name"], lang) if world else _name(entry["name"], lang)
    level = _name(entry["name"], lang)
    if cfg["show_world"] and world:
        return _join([level, _name(world["name"], lang)])
    return level


def _count(cfg: dict, key: str, found, total, lang: str) -> str | None:
    if not total or found is None:
        return None
    return _e(cfg, key) + f"{number(lang, found)}/{number(lang, total)}"


def _clock(seconds: float) -> str:
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def level_line(s: GameState, cfg: dict, lang: str) -> str | None:
    """This level's counters: "💎 173/300 · 🐉 0/1", or a flight level's challenges and record."""
    entry = data.level(s.level)
    if entry is None or s.level_gems is None:
        return None
    totals, found = entry["totals"], s.level_found or {}
    parts = []
    if entry["flight"]:
        if cfg["show_flight"] and totals.get("flight_rewards"):
            icon = "flight" if entry["game"] == 1 else "speedway"
            parts.append(_e(cfg, icon) + text(lang, "challenges", n=found.get("flight_rewards", 0),
                                              of=totals["flight_rewards"]))
            if s.flight_best:
                parts.append(_e(cfg, "record") + text(lang, "record", time=_clock(s.flight_best)))
    elif cfg["show_gems"]:
        parts.append(_count(cfg, "gems", s.level_gems, totals.get("gems"), lang))
    if cfg["show_dragons"]:
        parts.append(_count(cfg, "dragons", found.get("dragons", 0), totals.get("dragons"), lang))
    if cfg["show_eggs"]:
        parts.append(_count(cfg, "eggs", found.get("eggs", 0), totals.get("eggs"), lang))
    if cfg["show_orbs"]:
        parts.append(_count(cfg, "orbs", found.get("orbs", 0), totals.get("orbs"), lang))
    if cfg["show_talismans"]:
        parts.append(_count(cfg, "talismans", found.get("talismans", 0), totals.get("talismans"), lang))
    return _join(parts) or None


def game_line(s: GameState, cfg: dict, lang: str) -> str | None:
    """The whole game: "🏆 Total : 💎 4 473/14 000 · 🐉 38/80 · 🥚 7/12"."""
    info = data.GAMES.get(str(s.game)) if s.game else None
    if info is None or s.game_gems is None:
        return None
    totals, found = info["totals"], s.game_found or {}
    parts = [_count(cfg, "gems", s.game_gems, totals.get("gems"), lang) if cfg["show_gems"] else None]
    for key in ("dragons", "eggs", "orbs", "talismans"):
        if cfg[f"show_{key}"]:
            parts.append(_count(cfg, key, found.get(key, 0), totals.get(key), lang))
    what = _join(parts)
    return _e(cfg, "total") + text(lang, "total", what=what) if what else None


def vitals_line(s: GameState, cfg: dict, lang: str) -> str | None:
    """"❤️ 26 vies · ✨ Sparx bleu" (Sparx: 4 gold, 3 blue, 2 green, 1 gone; non vérifié en jeu)."""
    parts = []
    if cfg["show_lives"] and s.lives is not None:
        parts.append(_e(cfg, "lives") + plural(lang, "lives", s.lives))
    if cfg["show_sparx"] and s.health is not None and s.character == "spyro":
        level = int(round(s.health))
        if 1 <= level <= 4:
            parts.append(_e(cfg, "sparx") + text(lang, f"sparx_{level}"))
    return _join(parts) or None


def _strong_state(s: GameState, cfg: dict, lang: str, idle: float) -> tuple[str | None, str | None]:
    """(text, kind) of a state that wins over the rotation, or (None, None)."""
    if s.cutscene:
        return _e(cfg, "cutscene") + text(lang, "cutscene"), "cutscene"
    if s.paused and cfg["show_idle"] and idle >= cfg["idle_minutes"] * 60:
        return _e(cfg, "idle") + text(lang, "idle"), "idle"
    if s.paused and cfg["show_pause"]:
        return _e(cfg, "paused") + text(lang, "paused"), "paused"
    if s.respawning:
        if cfg["show_lives"] and s.lives is not None:
            return _e(cfg, "respawn") + text(lang, "respawn_lives", lives=plural(lang, "lives", s.lives)), "respawn"
        return _e(cfg, "respawn") + text(lang, "respawn"), "respawn"
    if s.event is not None and cfg["show_events"]:
        kind = s.event.kind
        if kind == "dragon":
            name = s.event.values.get("name")
            line = text(lang, "event_dragon", name=data.dragon_name(name, lang)) if name else \
                text(lang, "event_dragon_unnamed")
        else:
            line = text(lang, f"event_{kind}")
        return _e(cfg, f"event_{kind}") + line, "event:" + kind
    entry = data.level(s.level)
    if entry and entry.get("arena") and entry.get("boss_name"):
        return _e(cfg, "fight") + text(lang, "fight", boss=_name(entry["boss_name"], lang)), "fight"
    return None, None


def _rotation(s: GameState, cfg: dict, lang: str) -> list[str]:
    makers = {"level": level_line, "game": game_line, "vitals": vitals_line}
    lines = [makers[item](s, cfg, lang) for item in cfg["state_rotation"]]
    return [line for line in lines if line]


def _large_text(s: GameState, cfg: dict, lang: str, with_vitals: bool) -> str:
    info = data.GAMES.get(str(s.game)) if s.game else None
    parts = [info["title"] if info else "Spyro Reignited Trilogy"]
    if info and s.phase in ("play", "loading"):
        character = data.CHARACTERS.get(s.character or "")
        if with_vitals:  # no small image: who is played (when not Spyro) and the vitals come here
            if character and s.character != "spyro" and cfg["show_character"]:
                parts.append(_name(character["name"], lang))
            parts.append(vitals_line(s, cfg, lang))
        if cfg["show_skill_points"] and s.skill_points:
            parts.append(_e(cfg, "skill_points") + plural(lang, "skill_points", s.skill_points))
        if cfg["show_time_played"] and s.time_played and s.time_played >= 60:
            minutes = int(s.time_played // 60)
            parts.append(_e(cfg, "time_played") + text(lang, "time_played", h=minutes // 60, m=minutes % 60))
    return _join(parts)


def build_activity(s: GameState, cfg: dict, lang: str, now: float, idle: float = 0.0
                   ) -> tuple[dict | None, tuple | None]:
    """The activity to show (None: no card) and a key: when the key changes, the card goes out quickly."""
    if s.phase == "closed":
        return None, None
    activity: dict = {"type": ACTIVITY_PLAYING}
    assets: dict = {}
    state = None
    if s.phase == "starting":
        details, key = text(lang, "starting"), ("starting",)
    elif s.phase == "menu":
        details, key = text(lang, "menu"), ("menu",)
        state = _name(data.TEXTS.get("menu"), lang)  # the game's own words: "Décide à quel jeu Spyro jouer"
    else:
        where = place(s, cfg, lang)
        info = data.GAMES.get(str(s.game)) if s.game else None
        details = _e(cfg, "place") + where if where else (info["title"] if info else text(lang, "in_game"))
        if s.phase == "loading":
            state, kind = _e(cfg, "loading") + text(lang, "loading"), "loading"
        else:
            # Keyboard/mouse idle counts only while paused: someone playing with a controller isn't idle
            state, kind = _strong_state(s, cfg, lang, idle)
            if state is None:
                lines = _rotation(s, cfg, lang)
                state = lines[int(now // cfg["rotate_seconds"]) % len(lines)] if lines else None
        key = (s.phase, s.level, kind)

    if cfg["images"]:
        game_images = cfg.get("game_images") or {}
        assets["large_image"] = _url(game_images.get(str(s.game))) or _url(cfg.get("cover_image")) \
            or data.COVER_IMAGE
        info = data.CHARACTERS.get(s.character or "")
        small = cfg["character_images"] and cfg["show_character"] and info and s.phase in ("play", "loading")
        vitals_in_rotation = "vitals" in cfg["state_rotation"]
        assets["large_text"] = _large_text(s, cfg, lang, with_vitals=not small and not vitals_in_rotation)
        if small:
            assets["small_image"] = data.TWEMOJI.format(info["emoji"])
            assets["small_text"] = _join([_name(info["name"], lang),
                                          None if vitals_in_rotation else vitals_line(s, cfg, lang)])

    activity["details"] = truncate(details)
    activity["state"] = truncate(state)
    if cfg["title"] == "official":
        activity["name"] = data.OFFICIAL_NAME  # "Joue à Spyro™ Reignited Trilogy", like the game on its own
    elif cfg["title"] == "game" and s.game and str(s.game) in data.GAMES:
        activity["name"] = truncate(data.GAMES[str(s.game)]["title"])
    start = s.level_start if cfg["timer"] == "level" and s.level_start else s.session_start
    if cfg["timer"] != "none" and start:
        activity["timestamps"] = {"start": int(start)}
    if assets:
        for k in ("large_text", "small_text"):
            if k in assets:
                assets[k] = truncate(assets[k])
        activity["assets"] = {k: v for k, v in assets.items() if v}
    if cfg["buttons"]:
        activity["buttons"] = [{"label": truncate(b["label"], 32, 1), "url": b["url"]} for b in cfg["buttons"][:2]]
    display = STATUS_DISPLAY_TYPES.get(cfg["status_display"], 0)
    if display:
        activity["status_display_type"] = display
    return {k: v for k, v in activity.items() if v is not None}, key
