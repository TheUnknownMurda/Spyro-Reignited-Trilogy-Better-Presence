"""What the card needs, read from the game's memory by property names (FINDINGS.md):

    GEngine.GameViewport.World
        .GameState (FalconGameState_C)
            .theCurrentGameState      menu / loading / in play / pause / cutscene / respawning
            ."current level"          "/LS102_StoneHill/Maps/"
            .levelStartingTreasure    the game's gem count when the level started (checked against our sum)
            .FalconGameSaveComponent._falconSaveGame.saveDataMapArray[section]
                .levelObjectMap["Global"]          lives, skill points, time played
                .levelObjectMap["/LS102_…/Maps/"]  .objectDataMap: dragons, eggs, orbs, talismans, flight rewards
                                                   .gemCollectionMap: gems by colour
        .OwningGameInstance.LocalPlayers[0].PlayerController.Pawn
            class name -> who is played; .AbilitySystem.SpawnedAttributes -> HealthCurrent / HealthMax (Sparx)

The game's own gem counter reads the same save object (HudGemCountWidget.SaveGame), so these are the values the
player sees. Struct sizes and the layout of every TMap come from the game's reflection too.
"""

from __future__ import annotations

import logging
import struct
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import data
from .memory import Reads, canonical
from .unreal import S_SIZE, Unreal

log = logging.getLogger("spyrorpc")

GAME_SCAN_SECONDS = 15  # every level of the game is summed again at most this often (the current one: every read)

T = data.TYPES
DRAGON, EGG, S3_EGG, S3_BONUS_EGG = T["Dragon"], T["Egg"], T["S3Egg"], T["S3BonusEgg"]
ORB, TALISMAN = T["S2GreenOrb"], T["Talisman"]
FLIGHT_REWARDS = (T["S1FlightReward"], T["S2FlightReward"])
FLIGHT_RESULT, LIFE, SKILL_POINT, TIME_PLAYED = T["FlightResult"], T["Life"], T["SkillPoint"], T["TimePlayed"]


@dataclass
class Snapshot:
    """One reading of the game. None: not readable right now (menu, loading, or the game changed)."""

    at: float = 0.0
    ready: bool = False  # the engine is found (False: the game is still starting)
    game_state: int | None = None  # EFalconGameState
    level: str | None = None  # "/LS102_StoneHill/Maps/"
    start_treasure: int | None = None  # levelStartingTreasure
    character: str | None = None  # data.CHARACTERS key
    health: float | None = None  # Sparx: 4 = gold … (non vérifié)
    health_max: float | None = None
    lives: int | None = None
    skill_points: int | None = None
    time_played: float | None = None  # seconds, as saved
    level_gems: int | None = None  # treasure found in the current level
    level_found: dict = field(default_factory=dict)  # dragons, eggs, orbs, talismans, flight_rewards
    dragon_names: tuple = ()  # dragons freed in the current level (save names: "Lindar"…)
    flight_best: float | None = None  # best time of the current flight level, seconds
    game_gems: int | None = None  # treasure found in the whole game
    game_found: dict | None = None  # dragons, eggs, orbs, talismans over the whole game

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class LevelData:
    gems: int = 0
    found: Counter = field(default_factory=Counter)
    dragon_names: tuple = ()
    flight_best: float | None = None
    lives: int | None = None
    skill_points: int | None = None
    time_played: float | None = None


@dataclass
class SaveLayout:
    """Where things are inside the save structs, from the game's reflection (measured values as fallback)."""

    section_size: int = 0x50  # PhasmidGameSaveLevelObjectMap
    level_map: int = 0x0  # .levelObjectMap: TMap<FString, PhasmidGameSaveObjectDataMap>
    level_value: int = 0x10
    level_element: int = 0x108
    object_map: int = 0x0  # PhasmidGameSaveObjectDataMap.objectDataMap: TMap<FString, PhasmidObjectSaveDataList>
    object_value: int = 0x10
    object_element: int = 0x28
    gem_map: int = 0x50  # .gemCollectionMap: TMap<EInventoryType, GemHashArray>
    gem_value: int = 0x8
    gem_element: int = 0x20
    item_list: int = 0x0  # PhasmidObjectSaveDataList.saveDataList: TArray<PhasmidObjectSaveData>
    item_size: int = 0x18
    item_type: int = 0x0  # PhasmidObjectSaveData.itemData.ItemType
    item_collected: int = 0x1  # .itemData.collected
    item_params: int = 0x8  # .itemParamList.saveParams: TArray<PhasmidSaveParam>
    param_size: int = 0x18
    param_name: int = 0x0
    param_value: int = 0x10


def save_layout(ue: Unreal, save_array_prop) -> SaveLayout:
    """The layout of the save structs, from their reflection; any part that can't be read keeps the measured value."""
    lay = SaveLayout()
    try:
        section = ue.struct_of(save_array_prop)
        lay.section_size = ue.r.i32(section + S_SIZE) or lay.section_size
        level_map = ue.prop(section, "levelObjectMap")
        lay.level_map = level_map[0]
        lay.level_value, lay.level_element, _k, object_struct = ue.map_layout(level_map)
        object_map = ue.prop(object_struct, "objectDataMap")
        gem_map = ue.prop(object_struct, "gemCollectionMap")
        lay.object_map, lay.gem_map = object_map[0], gem_map[0]
        lay.object_value, lay.object_element, _k, list_struct = ue.map_layout(object_map)
        lay.gem_value, lay.gem_element, _k, _v = ue.map_layout(gem_map)
        item_list = ue.prop(list_struct, "saveDataList")
        lay.item_list = item_list[0]
        item_struct = ue.struct_of(item_list)
        lay.item_size = ue.r.i32(item_struct + S_SIZE) or lay.item_size
        item_data = ue.prop(item_struct, "itemData")
        inventory_struct = ue.struct_of(item_data)
        lay.item_type = item_data[0] + ue.prop(inventory_struct, "ItemType")[0]
        lay.item_collected = item_data[0] + ue.prop(inventory_struct, "collected")[0]
        param_list = ue.prop(item_struct, "itemParamList")
        params = ue.prop(ue.struct_of(param_list), "saveParams")
        lay.item_params = param_list[0] + params[0]
        param_struct = ue.struct_of(params)
        lay.param_size = ue.r.i32(param_struct + S_SIZE) or lay.param_size
        lay.param_name = ue.prop(param_struct, "paramName")[0]
        lay.param_value = ue.prop(param_struct, "paramValue")[0]
    except (TypeError, IndexError):
        log.warning("Disposition de la sauvegarde illisible : valeurs mesurées le 2026-12-14 utilisées.")
        return SaveLayout()
    return lay


class Reader:
    """Takes snapshots of the running game. Nothing is cached that the game could move, except the engine's place."""

    def __init__(self, source, cache_path: Path | None = None, clock=time.monotonic):
        self.r = Reads(source)
        self.cache_path = cache_path
        self.clock = clock
        self.ue: Unreal | None = None
        self.layout: SaveLayout | None = None
        self._levels: dict[str, LevelData] = {}  # last full scan, per level path
        self._scan_key = None
        self._next_scan = 0.0
        self._warned: set[str] = set()

    def _warn_once(self, key: str, message: str, *args) -> None:
        if key not in self._warned:
            self._warned.add(key)
            log.warning(message, *args)

    def ready(self) -> bool:
        if self.ue is None:
            image = self.r.image(getattr(self.r.source, "image_base", lambda: None)())
            if image is None:
                return False
            self.ue = Unreal(self.r, image, self.cache_path)
        return self.ue.locate()

    # ------------------------------------------------------------------ one reading
    def snapshot(self, now: float | None = None) -> Snapshot:
        s = Snapshot(at=time.time() if now is None else now)
        if not self.ready():
            return s
        s.ready = True
        ue = self.ue
        world = ue.follow(ue.engine, "GameViewport", "World")
        if world is None:
            return s
        gs = ue.obj(world, "GameState")
        if gs is not None:
            s.game_state = ue.r.u8(ue.at(gs, "theCurrentGameState"))
            s.level = ue.fname(ue.at(gs, "current level")) or None
            if s.level == "None":
                s.level = None
            s.start_treasure = ue.r.i32(ue.at(gs, "levelStartingTreasure"))
            self._read_save(ue, gs, s)
        self._read_player(ue, ue.obj(world, "OwningGameInstance"), s)
        return s

    @staticmethod
    def _read_player(ue: Unreal, instance: int | None, s: Snapshot) -> None:
        players, count = ue.r.array(ue.at(instance, "LocalPlayers"))
        player = ue.r.ptr(players) if players and count else None
        pawn = ue.follow(player, "PlayerController", "Pawn")
        if pawn is None:
            return
        s.character = data.character_of(ue.class_chain(pawn))
        sets, count = ue.r.array(ue.at(ue.obj(pawn, "AbilitySystem"), "SpawnedAttributes"))
        for i in range(min(count, 16) if sets else 0):
            attribute_set = ue.r.ptr(sets + i * 8)
            if ue.class_name(attribute_set) == "PhasmidHealthSystemAttributeSet":
                s.health = ue.r.f32(ue.at(attribute_set, "HealthCurrent"))
                s.health_max = ue.r.f32(ue.at(attribute_set, "HealthMax"))
                break

    # ------------------------------------------------------------------ the save kept in memory
    def _read_save(self, ue: Unreal, gs: int, s: Snapshot) -> None:
        save = ue.follow(gs, "FalconGameSaveComponent", "_falconSaveGame")
        array_prop = ue.field(save, "saveDataMapArray")
        if save is None or array_prop is None:
            return
        if self.layout is None:
            self.layout = save_layout(ue, array_prop)
        lay = self.layout
        first, count = ue.r.array(save + array_prop[0])
        sections = [self._level_maps(ue, first + i * lay.section_size) for i in range(min(count, 16))] if first else []
        game = data.game_of(s.level)
        chosen = None
        for levels in sections:  # the section that holds the current level…
            if s.level in levels:
                chosen = levels
                break
        if chosen is None and game:  # …else the one with levels of the same game
            prefix = f"/LS{game}"
            chosen = next((levels for levels in sections if any(p.startswith(prefix) for p in levels)), None)
        if chosen is None:
            return
        if "Global" in chosen:
            glob = self._level_data(ue, chosen["Global"], None)
            s.lives, s.skill_points, s.time_played = glob.lives, glob.skill_points, glob.time_played
        current = self._level_data(ue, chosen[s.level], s.level) if s.level in chosen else LevelData()
        if s.level:
            s.level_gems = current.gems
            s.level_found = dict(current.found)
            s.dragon_names = current.dragon_names
            s.flight_best = current.flight_best
        if not game:
            return
        # The whole game: every level again from time to time, the current one at every reading
        mono = self.clock()
        key = (tuple(sorted(chosen)), game)  # a new level saved, or another game: sum everything again now
        if key != self._scan_key or mono >= self._next_scan:
            self._scan_key, self._next_scan = key, mono + GAME_SCAN_SECONDS
            prefix = f"/LS{game}"
            # The current level too: once Spyro leaves it, it must still count (seen on 2026-12-14: the total
            # dropped from 4 600 to 4 400 for 15 s after leaving the Peace Keepers' world)
            self._levels = {path: self._level_data(ue, objmap, path) for path, objmap in chosen.items()
                            if path.startswith(prefix)}
        gems, found = current.gems if s.level else 0, Counter(current.found if s.level else {})
        for path, level_data in self._levels.items():
            if path != s.level:
                gems += level_data.gems
                found.update(level_data.found)
        found.pop("flight_rewards", None)
        s.game_gems, s.game_found = gems, dict(found)

    def _level_maps(self, ue: Unreal, section: int) -> dict[str, int]:
        """{level path or "Global": address of its PhasmidGameSaveObjectDataMap} for one save section."""
        lay = self.layout
        out = {}
        for element in ue.map_elements(section + lay.level_map, lay.level_element, limit=512):
            path = ue.r.fstring(element, 128)
            if path:
                out[path] = element + lay.level_value
        return out

    def _level_data(self, ue: Unreal, objmap: int, path: str | None) -> LevelData:
        lay, r = self.layout, ue.r
        out = LevelData()
        for element in ue.map_elements(objmap + lay.gem_map, lay.gem_element, limit=64):
            raw = r.read(element, lay.gem_value + 16)
            if raw:
                kind = raw[0]
                _data, count, _capacity = struct.unpack_from("<Qii", raw, lay.gem_value)
                out.gems += data.GEM_VALUES.get(kind, 0) * max(0, min(count, 10_000))
        names = []
        for element in ue.map_elements(objmap + lay.object_map, lay.object_element, limit=5000):
            items, count = r.array(element + lay.object_value + lay.item_list)
            raw = r.read(items, count * lay.item_size) if items and count <= 64 else None
            if not raw:
                continue
            for i in range(count):
                item = raw[i * lay.item_size:(i + 1) * lay.item_size]
                kind, collected = item[lay.item_type], item[lay.item_collected] != 0
                if kind == DRAGON and collected:
                    out.found["dragons"] += 1
                    first = self._params(item, 1)
                    if first and first[0][0]:
                        names.append(first[0][0])
                elif kind in (EGG, S3_EGG, S3_BONUS_EGG) and collected:
                    out.found["eggs"] += 1
                elif kind == ORB and collected:
                    out.found["orbs"] += 1
                elif kind == TALISMAN and collected:
                    out.found["talismans"] += 1
                elif kind in FLIGHT_REWARDS and collected:
                    out.found["flight_rewards"] += 1
                elif kind == FLIGHT_RESULT and collected:
                    for name, value in self._params(item, 4):
                        if name == "best time" and value and value > 0:
                            out.flight_best = value
                elif kind == LIFE and path is None:
                    first = self._params(item, 1)
                    out.lives = int(first[0][1]) if first and first[0][1] is not None else None
                elif kind == TIME_PLAYED and path is None:
                    first = self._params(item, 1)
                    out.time_played = first[0][1] if first else None
                elif kind == SKILL_POINT and path is None:
                    _data, params = struct.unpack_from("<Qi", item, lay.item_params)
                    out.skill_points = max(0, min(params, 100))
        out.dragon_names = tuple(sorted(names))
        entry = data.level(path)
        rewards = out.found.get("flight_rewards", 0)
        if entry and entry["flight"] and rewards:  # flight levels and speedways: their rewards are treasure
            total = entry["totals"]["flight_rewards"] or 5
            out.gems += round(data.FLIGHT_TREASURE.get(entry["game"], 0) * min(rewards, total) / total)
        return out

    def _params(self, item: bytes, limit: int) -> list[tuple[str | None, float | None]]:
        lay, r = self.layout, self.ue.r
        array, count = struct.unpack_from("<Qi", item, lay.item_params)
        if not canonical(array) or not 0 < count <= 64:
            return []
        raw = r.read(array, min(count, limit) * lay.param_size)
        if not raw:
            return []
        out = []
        for i in range(min(count, limit)):
            name = r.fstring(array + i * lay.param_size + lay.param_name, 64)
            value = struct.unpack_from("<f", raw, i * lay.param_size + lay.param_value)[0]
            out.append((name, value if value == value else None))
        return out
