"""Builds spyro_rpc/data/game_data.json from the game itself (run it with the game running, a save loaded):

- official names, French and English: the game's MenuLocalizations .locres (inside pakchunk0-WindowsNoEditor.pak);
- the levels of the three games: LevelMapTableG1/G2/G3 (in memory), with their world, boss and flight flags;
- what each level holds: PhasmidGameInventoryMonitor.gameMap (in memory), gem values: BP_Loot_BASE_C defaults;
- the EInventoryType and EFalconGameState enums (in memory).

    python tools/build_data.py ["C:\\XboxGames\\Spyro- Reignited Trilogy\\Content\\Falcon\\Content\\Paks"]

Read-only: the game's files and memory are only read.
"""

from __future__ import annotations

import collections
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ue_probe as u  # noqa: E402
from locres_dump import extract, parse_locres  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "spyro_rpc" / "data" / "game_data.json"
DEFAULT_PAKS = Path(r"C:\XboxGames\Spyro- Reignited Trilogy\Content\Falcon\Content\Paks")
LOCRES = "Falcon/Content/Localization/MenuLocalizations/{lang}/MenuLocalizations.locres"
LANGS = {"en": "en-US", "fr": "fr"}

# Treasure of the flight levels (Spyro 1) and speedways (Spyro 2 and 3), which hold no gems: their rewards are worth
# treasure. 300: measured (2 finished flight levels = 4300 - 3700, FINDINGS.md). 400: game totals 10 000 and 20 000
# minus the gems of the other levels, divided by 4 speedways (non vérifié en jeu).
FLIGHT_TREASURE = {1: 300, 2: 400, 3: 400}

# Spyro 3 bosses are not in BossDisplayNameTable: names taken from the official level names ("Donjon de Buzz",
# "Arène de Spike", "Puits de Brasier", "Repaire de la sorcière").
S3_BOSSES = {
    "LS308": {"en": "Buzz", "fr": "Buzz"},
    "LS317": {"en": "Spike", "fr": "Spike"},
    "LS326": {"en": "Scorch", "fr": "Brasier"},
    "LS335": {"en": "the Sorceress", "fr": "la Sorcière"},
}


def locres_tables(paks: Path) -> dict[str, dict]:
    pak = paks / "pakchunk0-WindowsNoEditor.pak"
    out = {}
    for lang, folder in LANGS.items():
        _version, rows = parse_locres(extract(str(pak), LOCRES.format(lang=folder)))
        out[lang] = {(ns, key): text for ns, key, text in rows}
    return out


def names(tables, namespace, key) -> dict | None:
    got = {lang: tables[lang].get((namespace, key)) for lang in LANGS}
    if not got["en"]:
        return None
    got["fr"] = got["fr"] or got["en"]
    return got


def find_object(ue, class_name):
    for _i, o, _flags, cls, nidx, _nnum, _outer in ue.all_objects():
        if ue.obj_name(cls) == class_name and not (ue.name(nidx) or "").startswith("Default__"):
            return o
    return None


def find_by_name(ue, object_name):
    for _i, o, _flags, _cls, nidx, nnum, _outer in ue.all_objects():
        if nnum == 0 and ue.name(nidx) == object_name:
            return o
    return None


def enum_values(ue, enum_name):
    for _i, o, _flags, cls, nidx, _nnum, _outer in ue.all_objects():
        if ue.name(nidx) == enum_name and ue.obj_name(cls) == "Enum":
            return {name.split("::")[-1]: value for value, name in u.enum_names(ue, o)}
    raise SystemExit(f"enum {enum_name} not found")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    paks = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PAKS
    tables = locres_tables(paks)
    ue = u.connect(verbose=False)
    ue.detect_layout()

    inventory = enum_values(ue, "EInventoryType")
    game_states = enum_values(ue, "EFalconGameState")
    type_name = {v: k.replace("EIT_", "") for k, v in inventory.items()}

    # Gem values, from the loot base class defaults
    loot = find_by_name(ue, "Default__BP_Loot_BASE_C")
    p = u.get_prop(ue, loot, "InventoryLootToValue_Map")
    gem_values = {type_name[ue.p.u8(x)]: ue.p.i32(x + 4) for x in u.read_tmap(ue, loot + p["offset"], 8, 16)}

    # What each level holds
    monitor = find_object(ue, "PhasmidGameInventoryMonitor")
    p = u.get_prop(ue, monitor, "gameMap")
    holds = {}
    for pair in u.read_tmap(ue, monitor + p["offset"], 0x60):
        key = ue.read_fstring(pair, 64)  # "LS102_ART_MASTER"
        inv = {type_name[ue.p.u8(x)]: ue.p.i32(x + 4) for x in u.read_tmap(ue, pair + 0x10, 8, 16)}
        holds[key.split("_")[0]] = inv

    levels, worlds = {}, {}
    games = {}
    for game in (1, 2, 3):
        table = find_by_name(ue, f"LevelMapTableG{game}")
        row_struct = ue.p.ptr(table + 0x28)
        props = {q["name"]: q for q in ue.props(row_struct)}
        for _row, addr in u.datatable_rows(ue, table):
            path = ue.read_fstring(addr + props["LevelPath"]["offset"], 128)
            home = ue.fname(addr + props["homeLevel"]["offset"])
            display = ue.read_fstring(addr + props["DisplayName"]["offset"], 128)
            boss = ue.read_value(addr, props["bossLevel"]) or path.strip("/").split("_")[0] in S3_BOSSES
            flight = ue.read_value(addr, props["flightLevel"])
            excluded = ue.read_value(addr, props["excludeFromGameProgressionCompletion"])
            level_id = path.strip("/").split("_")[0]  # "LS102"
            inv = holds.get(level_id, {})
            gems = sum(gem_values.get(t, 0) * n for t, n in inv.items())
            flight_rewards = inv.get("S1FlightReward", 0) + inv.get("S2FlightReward", 0)
            entry = {
                "id": level_id,
                "game": game,
                "key": display,
                "name": names(tables, "LevelDisplayNameTable", display) or {"en": display, "fr": display},
                "world": None if home in (None, "None") else home,
                "home": home in (None, "None"),
                "boss": bool(boss),
                "flight": bool(flight),
                "bonus": bool(excluded),
                "totals": {
                    "gems": gems + (FLIGHT_TREASURE[game] if flight_rewards else 0),
                    "dragons": inv.get("Dragon", 0),
                    "eggs": inv.get("Egg", 0) if game == 1 else inv.get("S3Egg", 0) + inv.get("S3BonusEgg", 0),
                    "orbs": inv.get("S2GreenOrb", 0),
                    "talismans": inv.get("Talisman", 0),
                    "flight_rewards": flight_rewards,
                },
            }
            boss_name = names(tables, "BossDisplayNameTable", display) or S3_BOSSES.get(level_id)
            if boss_name:
                entry["boss_name"] = boss_name
            entry["arena"] = bool(boss) and gems == 0 and not flight_rewards
            levels[path] = entry
            if entry["home"]:
                world = names(tables, "WorldDisplayNameTable", display)
                worlds[path] = {"name": world or entry["name"]}
        game_levels = [e for e in levels.values() if e["game"] == game]
        totals = collections.Counter()
        for e in game_levels:
            totals.update({k: v for k, v in e["totals"].items() if k != "flight_rewards"})
        games[str(game)] = {"totals": dict(totals), "levels": len(game_levels)}

    titles = {"1": "Spyro The Dragon", "2": "Spyro 2: Ripto's Rage!", "3": "Spyro: Year of the Dragon"}
    for g, title in titles.items():
        games[g]["title"] = title  # the game's own text (same in French and English)

    data = {
        "_source": "Generated by tools/build_data.py from Spyro Reignited Trilogy (Xbox PC v1.0.1.0): "
                   "MenuLocalizations .locres (pakchunk0), LevelMapTableG1-3, PhasmidGameInventoryMonitor, "
                   "BP_Loot_BASE_C. Names (c) Activision / Toys for Bob, used for a fan project.",
        "games": games,
        "levels": levels,
        "worlds": worlds,
        "gem_values": gem_values,
        "flight_treasure": {str(k): v for k, v in FLIGHT_TREASURE.items()},
        "inventory_types": {k.replace("EIT_", ""): v for k, v in inventory.items()},
        "game_states": {k: v for k, v in game_states.items() if not k.endswith("_MAX")},
        "dragons": {k: v for (ns, k) in tables["en"] if ns == "DragonNameTable"
                    for v in [names(tables, ns, k)]},
        "orbs": {k: v for (ns, k) in tables["en"] if ns == "GreenOrbTable" for v in [names(tables, ns, k)]},
        "talismans": {k: v for (ns, k) in tables["en"] if ns == "TalismanNameTable"
                      for v in [names(tables, ns, k)]},
        "texts": {key: names(tables, ns, k) for key, (ns, k) in {
            "menu": ("RichPresence", "RICH_PRESENCE_KEY_MENU"),
            "game_over": ("LoadingScreenTitles", "Game Over"),
            "loading": ("LoadingScreenTitles", "Loading"),
        }.items()},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    print(f"{OUT}: {len(levels)} levels, {len(worlds)} worlds")
    for g in ("1", "2", "3"):
        print(f"  Spyro {g}: {games[g]}")


if __name__ == "__main__":
    main()
