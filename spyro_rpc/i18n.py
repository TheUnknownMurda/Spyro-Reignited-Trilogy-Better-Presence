"""The card's own words, in French (default) and English. Names from the game (levels, worlds, bosses, dragons) come
from data.py, which takes them from the game's own text files."""

from __future__ import annotations

import ctypes

NARROW_NBSP = chr(0x202F)  # French thousands separator

STRINGS = {
    "fr": {
        "starting": "Lancement du jeu",
        "menu": "Menu principal",
        "in_game": "En jeu",
        "loading": "Chargement…",
        "paused": "En pause",
        "cutscene": "Cinématique",
        "respawn": "Réapparition…",
        "respawn_lives": "Réapparition… ({lives})",
        "idle": "Inactif",
        "fight": "Combat contre {boss}",
        "challenges": "Défis {n}/{of}",
        "record": "record {time}",
        "total": "Total : {what}",
        "lives_1": "{n} vie",
        "lives": "{n} vies",
        "sparx_4": "Sparx doré",
        "sparx_3": "Sparx bleu",
        "sparx_2": "Sparx vert",
        "sparx_1": "sans Sparx",
        "skill_points_1": "{n} point de compétence",
        "skill_points": "{n} points de compétence",
        "time_played": "{h} h {m:02d} de jeu",
        "event_dragon": "Dragon libéré : {name} !",
        "event_dragon_unnamed": "Dragon libéré !",
        "event_egg": "Œuf récupéré !",
        "event_orb": "Orbe obtenu !",
        "event_talisman": "Talisman obtenu !",
        "event_skill_point": "Point de compétence obtenu !",
        "event_all_gems": "Toutes les gemmes du niveau !",
        "event_flight_reward": "Défi réussi !",
        "thousands": NARROW_NBSP,
    },
    "en": {
        "starting": "Starting the game",
        "menu": "In the main menu",
        "in_game": "Playing",
        "loading": "Loading…",
        "paused": "Paused",
        "cutscene": "Cutscene",
        "respawn": "Respawning…",
        "respawn_lives": "Respawning… ({lives})",
        "idle": "Idle",
        "fight": "Fighting {boss}",
        "challenges": "Challenges {n}/{of}",
        "record": "best {time}",
        "total": "Total: {what}",
        "lives_1": "{n} life",
        "lives": "{n} lives",
        "sparx_4": "gold Sparx",
        "sparx_3": "blue Sparx",
        "sparx_2": "green Sparx",
        "sparx_1": "no Sparx",
        "skill_points_1": "{n} skill point",
        "skill_points": "{n} skill points",
        "time_played": "{h}h {m:02d} played",
        "event_dragon": "Dragon freed: {name}!",
        "event_dragon_unnamed": "Dragon freed!",
        "event_egg": "Egg recovered!",
        "event_orb": "Orb collected!",
        "event_talisman": "Talisman collected!",
        "event_skill_point": "Skill point acquired!",
        "event_all_gems": "All the level's gems!",
        "event_flight_reward": "Challenge complete!",
        "thousands": ",",
    },
}

EMOJI = {
    "place": "📍", "gems": "💎", "dragons": "🐉", "eggs": "🥚", "orbs": "🟢", "talismans": "🏺", "flight": "✈️",
    "speedway": "🏁", "record": "⏱️", "total": "🏆", "lives": "❤️", "sparx": "✨", "skill_points": "⭐",
    "time_played": "⌛", "paused": "⏸️", "cutscene": "🎬", "respawn": "💀", "idle": "💤", "loading": "⏳",
    "fight": "⚔️", "event_dragon": "🐉", "event_egg": "🥚", "event_orb": "🟢", "event_talisman": "🏺",
    "event_skill_point": "⭐", "event_all_gems": "💎", "event_flight_reward": "🎯",
}


def text(lang: str, key: str, **values) -> str:
    template = STRINGS.get(lang, STRINGS["fr"]).get(key) or STRINGS["fr"][key]
    return template.format(**values)


def number(lang: str, value: int) -> str:
    """4473 -> "4 473" (French, narrow no-break space) or "4,473" (English)."""
    return f"{value:,}".replace(",", text(lang, "thousands"))


def plural(lang: str, key: str, n: int) -> str:
    return text(lang, f"{key}_1" if n == 1 else key, n=number(lang, n))


def windows_language() -> str:
    """"fr" when Windows is displayed in French, else "en" (for "language": "auto")."""
    try:
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return "fr"
    return "fr" if lang_id & 0x3FF == 0x0C else "en"
