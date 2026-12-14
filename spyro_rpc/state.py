"""Readings -> the state of the game the card tells: phase, place, counters, and short events (a dragon freed…).

EFalconGameState (read from the game, FINDINGS.md): 0 MainMenu, 1 LevelLoadingDirect, 2 LevelLoadingPortal,
3 InPlay, 4 PausedMenu, 5 InCutscene, 6 Respawning, 7 LevelUnloading.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from . import data
from .reader import Snapshot

EVENT_SECONDS = 20  # an event (dragon freed…) stays on the card this long
MAX_EVENT_STEP = 3  # a jump bigger than this between two readings is a save being loaded, not something found

S = data.GAME_STATES
MENU, PLAY, PAUSED, CUTSCENE, RESPAWNING = S["MainMenu"], S["InPlay"], S["PausedMenu"], S["InCutscene"], S["Respawning"]
LOADING = {S["LevelLoadingDirect"], S["LevelLoadingPortal"], S["LevelUnloading"]}


@dataclass
class Event:
    kind: str  # "dragon", "egg", "orb", "talisman", "skill_point", "all_gems", "flight_reward"
    values: dict
    until: float


@dataclass
class GameState:
    phase: str = "closed"  # closed / starting / menu / loading / play
    game: int | None = None  # 1, 2, 3
    level: str | None = None  # "/LS102_StoneHill/Maps/"
    paused: bool = False
    cutscene: bool = False
    respawning: bool = False
    character: str | None = None
    health: float | None = None
    health_max: float | None = None
    lives: int | None = None
    skill_points: int | None = None
    time_played: float | None = None
    level_gems: int | None = None
    level_found: dict = field(default_factory=dict)
    flight_best: float | None = None
    game_gems: int | None = None
    game_found: dict | None = None
    session_start: float | None = None
    level_start: float | None = None
    event: Event | None = None


class Tracker:
    def __init__(self):
        self.state = GameState()
        self._seen = None  # (level, dragons, found, gems, skill points) of the last reading in play

    def game_started(self, start_time: float) -> None:
        self.state = GameState(phase="starting", session_start=start_time)
        self._seen = None

    def game_closed(self) -> None:
        self.state = GameState()
        self._seen = None

    def update(self, snap: Snapshot | None, now: float) -> None:
        s = self.state
        if s.phase == "closed":
            return
        if s.event is not None and now >= s.event.until:
            s.event = None
        if snap is None or not snap.ready:
            s.phase = "starting"
            return
        gs = snap.game_state
        if gs is None or gs == MENU:
            s.phase = "menu"
            s.paused = s.cutscene = s.respawning = False
            s.event = None
            self._seen = None
            return
        s.phase = "loading" if gs in LOADING else "play"
        s.paused, s.cutscene, s.respawning = gs == PAUSED, gs == CUTSCENE, gs == RESPAWNING
        if snap.level and snap.level != s.level:
            s.level, s.level_start, s.event = snap.level, now, None
            s.flight_best = None
            self._seen = None
        s.game = data.game_of(s.level) or s.game
        # Unreadable for a moment (loading): the last known values stay
        for name in ("character", "health", "health_max", "lives", "skill_points", "time_played", "game_gems",
                     "game_found", "flight_best"):
            value = getattr(snap, name)
            if value is not None:
                setattr(s, name, value)
        if snap.level_gems is not None and snap.level == s.level:
            s.level_gems, s.level_found = snap.level_gems, dict(snap.level_found)
        if s.phase == "play" and snap.level == s.level and snap.level_gems is not None:
            self._events(snap, now)

    def _events(self, snap: Snapshot, now: float) -> None:
        seen = (snap.level, frozenset(snap.dragon_names), Counter(snap.level_found), snap.level_gems,
                snap.skill_points)
        before, self._seen = self._seen, seen
        if before is None or before[0] != seen[0]:
            return
        _level, dragons, found, gems, skill_points = seen
        _level0, dragons0, found0, gems0, skill_points0 = before
        event = None
        totals = (data.level(snap.level) or {}).get("totals", {})
        if totals.get("gems") and gems0 is not None and gems0 < totals["gems"] <= gems:
            event = ("all_gems", {})
        for kind in ("flight_rewards", "talismans", "orbs", "eggs"):
            if 0 < found.get(kind, 0) - found0.get(kind, 0) <= MAX_EVENT_STEP:
                event = ({"flight_rewards": "flight_reward"}.get(kind, kind.rstrip("s")), {})
        if skill_points is not None and skill_points0 is not None and 0 < skill_points - skill_points0 <= MAX_EVENT_STEP:
            event = ("skill_point", {})
        new_dragons = sorted(dragons - dragons0)
        if new_dragons and len(new_dragons) <= MAX_EVENT_STEP:
            event = ("dragon", {"name": new_dragons[-1]})
        elif 0 < found.get("dragons", 0) - found0.get("dragons", 0) <= MAX_EVENT_STEP and event is None:
            event = ("dragon", {"name": None})
        if event is not None:
            self.state.event = Event(event[0], event[1], now + EVENT_SECONDS)
