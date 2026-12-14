"""Read-only probe of the save data the game keeps in memory (FalconModuleSaveGame.saveDataMapArray).

    python tools/save_probe.py summary          one line per save section and level: collected items by type
    python tools/save_probe.py level <regex>    every saved object of the matching levels
"""

from __future__ import annotations

import collections
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ue_probe as u  # noqa: E402

# Struct sizes (from `ue_probe.py props`): PhasmidGameSaveObjectDataMap = 3 TMaps of 0x50
OBJMAP_SIZE = 0xF0
LEVEL_PAIR = 0x10 + OBJMAP_SIZE  # FString key + PhasmidGameSaveObjectDataMap
OBJ_PAIR = 0x10 + 0x10  # FString key + PhasmidObjectSaveDataList (TArray<PhasmidObjectSaveData>)
SAVE_DATA = 0x18  # PhasmidObjectSaveData: itemData (2 bytes, padded to 8) + itemParamList (TArray 0x10)


def elem(pair_size):
    return ((pair_size + 7) // 8) * 8 + 8


def save_game(ue):
    o = u.follow(ue, "World.GameState.FalconGameSaveComponent._falconSaveGame")
    if not o:
        sys.exit("no save game object (main menu?)")
    return o


def sections(ue, sg):
    p = u.get_prop(ue, sg, "saveDataMapArray")
    data, num, _ = struct.unpack("<Qii", ue.p.read(sg + p["offset"], 16))
    return [data + i * 0x50 for i in range(num)]


def levels(ue, section):
    for pair in u.read_tmap(ue, section, LEVEL_PAIR, elem(LEVEL_PAIR)):
        yield ue.read_fstring(pair, 512), pair + 0x10


def objects(ue, objmap):
    for pair in u.read_tmap(ue, objmap, OBJ_PAIR, elem(OBJ_PAIR)):
        key = ue.read_fstring(pair, 512)
        value = pair + 0x10
        data, num, _ = struct.unpack("<Qii", ue.p.read(value, 16))
        items = []
        for i in range(max(0, min(num, 64))):
            raw = ue.p.read(data + i * SAVE_DATA, SAVE_DATA)
            if raw:
                pdata, pnum, _ = struct.unpack_from("<Qii", raw, 8)
                params = []
                for j in range(max(0, min(pnum, 32))):
                    name = ue.read_fstring(pdata + j * 0x18, 128)
                    params.append((name, ue.p.f32(pdata + j * 0x18 + 0x10)))
                items.append((raw[0], raw[1], params))
        yield key, items


def gem_hashes(ue, objmap, names):
    out = {}
    for pair in u.read_tmap(ue, objmap + 0x50, 0x18, elem(0x18)):
        t = ue.p.u8(pair)
        data, num, _ = struct.unpack("<Qii", ue.p.read(pair + 8, 16))
        out[names.get(t, t)] = num
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    mode = sys.argv[1] if len(sys.argv) > 1 else "summary"
    rx = re.compile(sys.argv[2], re.I) if len(sys.argv) > 2 else None
    ue = u.connect(verbose=False)
    ue.detect_layout()
    names = u.inventory_names(ue)
    sg = save_game(ue)
    for si, section in enumerate(sections(ue, sg)):
        for level, objmap in levels(ue, section):
            counts = collections.Counter()
            collected = collections.Counter()
            rows = []
            for key, items in objects(ue, objmap):
                for t, c, _params in items:
                    counts[names.get(t, t)] += 1
                    if c:
                        collected[names.get(t, t)] += 1
                rows.append((key, [(names.get(t, t), c, params) for t, c, params in items]))
            gems = gem_hashes(ue, objmap, names)
            if mode == "summary":
                summary = ", ".join(f"{str(k).replace('EIT_', '')} {collected[k]}/{counts[k]}" for k in sorted(counts, key=str))
                print(f"[{si}] {level}: {summary} | gem hashes {gems}")
            elif rx and rx.search(level or ""):
                print(f"[{si}] {level} gem hashes {gems}")
                for key, items in rows:
                    print(f"     {key}: {items}")


if __name__ == "__main__":
    main()
