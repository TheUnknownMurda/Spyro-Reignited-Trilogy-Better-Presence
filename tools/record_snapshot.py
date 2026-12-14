"""Records the memory the reader uses for one reading of the running game, for the tests (tests/fixtures/).

    python tools/record_snapshot.py tests/fixtures/<name>.json.gz "what is on screen"

Only the bytes the reader reads are kept (names, the engine's objects, the save kept in memory): never the player's
name, nothing else. The reading's result is stored with them: tests/test_reader.py checks the reader gives it again.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from spyro_rpc import system  # noqa: E402
from spyro_rpc.memory import Memory, Recorder  # noqa: E402
from spyro_rpc.reader import Reader  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = Path(sys.argv[1])
    note = sys.argv[2] if len(sys.argv) > 2 else ""
    game = system.find_game()
    if not game:
        sys.exit("Le jeu n'est pas lancé.")
    memory = Memory(game.pid)
    cache = Path(os.environ["LOCALAPPDATA"]) / "SpyroRPC" / "unreal_cache.json"
    Reader(memory, cache).snapshot()  # finds the engine (and fills the cache) without recording the scan
    recorder = Recorder(memory)
    reader = Reader(recorder, cache)
    snap = reader.snapshot()
    entry = json.loads(cache.read_text(encoding="utf-8"))[reader.ue.image.build]
    result = snap.as_dict()
    result.pop("at")
    meta = {"note": note, "recorded": time.strftime("%Y-%m-%d %H:%M"), "image_base": reader.ue.image.base,
            "build": reader.ue.image.build, "cache": entry, "snapshot": result}
    out.parent.mkdir(parents=True, exist_ok=True)
    recorder.save(out, meta)
    size = sum(len(b) for b in recorder.blocks.values())
    print(f"{out}: {len(recorder.blocks)} blocs, {size} octets")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    memory.close()


if __name__ == "__main__":
    main()
