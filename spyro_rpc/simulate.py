"""A fake game that goes through every situation of the card (python -m spyro_rpc --simulate [--dry-run]).

The values come from Sam's game read on 2026-12-14 (FINDINGS.md): Spyro 1, 4 300 gems at the start of Doctor Shemp,
38 dragons, 7 eggs, 3 skill points, 26 lives. Spyro 2 and 3 values are made up (not played yet in this profile).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from .reader import Snapshot

BASE = Snapshot(
    ready=True, game_state=3, level="/LS102_StoneHill/Maps/", start_treasure=4300, character="spyro", health=4.0,
    health_max=4.0, lives=26, skill_points=3, time_played=7237.7, level_gems=182,
    level_found={"dragons": 3, "eggs": 0}, dragon_names=("Astor", "Gavin", "Gildas"), game_gems=4473,
    game_found={"dragons": 38, "eggs": 7},
)


@dataclass
class Step:
    title: str
    changes: dict = field(default_factory=dict)
    seconds: float = 12.0
    idle: float = 0.0
    ready: bool = True
    closed: bool = False


def scenario() -> list[Step]:
    return [
        Step("Jeu en cours de lancement (moteur pas encore trouvé)", ready=False, seconds=6),
        Step("Menu principal", {"game_state": 0, "level": None}),
        Step("Chargement de Collines de pierre", {"game_state": 2}, seconds=6),
        Step("En jeu : Collines de pierre (Spyro 1)", {}, seconds=45),
        Step("Dragon libéré : Lindar", {"level_found": {"dragons": 4, "eggs": 0},
                                        "dragon_names": ("Astor", "Gavin", "Gildas", "Lindar")}, seconds=8),
        Step("Toutes les gemmes du niveau", {"level_gems": 200, "level_found": {"dragons": 4, "eggs": 0},
                                             "dragon_names": ("Astor", "Gavin", "Gildas", "Lindar"),
                                             "game_gems": 4491, "game_found": {"dragons": 39, "eggs": 7}}, seconds=8),
        Step("Menu pause", {"game_state": 4}),
        Step("Inactif depuis 12 minutes, en pause", {"game_state": 4}, idle=720),
        Step("Cinématique", {"game_state": 5}),
        Step("Spyro tombe : réapparition", {"game_state": 6, "lives": 25, "health": 1.0}, seconds=6),
        Step("Monde des Pacifiques (monde)", {"level": "/LS107_PeacekeeperHome/Maps/", "level_gems": 200,
                                              "level_found": {"dragons": 3, "eggs": 1}, "dragon_names": ()},
             seconds=25),
        Step("Vol de jour (niveau de vol, 3 défis sur 5)", {"level": "/LS105_Sunnyflight/Maps/", "level_gems": 180,
                                                            "level_found": {"flight_rewards": 3},
                                                            "flight_best": 104.2, "dragon_names": ()}, seconds=25),
        Step("Spyro 2 : Lueur (orbes, talisman)", {"level": "/LS202_Glimmer/Maps/", "level_gems": 312,
                                                   "level_found": {"orbs": 2, "talismans": 1}, "dragon_names": (),
                                                   "game_gems": 1250, "game_found": {"orbs": 7, "talismans": 2},
                                                   "skill_points": 1}, seconds=45),
        Step("Spyro 2 : combat contre Ripto", {"level": "/LS227_RiptosArena/Maps/", "level_gems": 0,
                                               "level_found": {}, "dragon_names": (), "game_gems": 9800,
                                               "game_found": {"orbs": 60, "talismans": 14}}),
        Step("Spyro 3 : Alpe de Sheila, avec Sheila", {"level": "/LS306_SheilasAlp/Maps/", "character": "sheila",
                                                       "level_gems": 300, "level_found": {"eggs": 2},
                                                       "dragon_names": (), "game_gems": 5200,
                                                       "game_found": {"eggs": 31}, "skill_points": 2},
             seconds=25),
        Step("Spyro 3 : Circuit du port (circuit)", {"level": "/LS334_HarborSpeedway/Maps/", "level_gems": 240,
                                                     "level_found": {"flight_rewards": 3, "eggs": 1},
                                                     "flight_best": 87.1, "dragon_names": (), "game_gems": 5440,
                                                     "game_found": {"eggs": 32}}, seconds=25),
        Step("Jeu fermé : la carte disparaît", closed=True, seconds=4),
    ]


def snapshot_at(step: Step, now: float) -> Snapshot | None:
    if step.closed:
        return None
    if not step.ready:
        return Snapshot(at=now)
    return replace(BASE, at=now, **step.changes)
