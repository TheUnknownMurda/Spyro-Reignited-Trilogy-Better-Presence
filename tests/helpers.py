"""Shared test helpers: settings, states, and the real game's memory replayed from tests/fixtures/."""

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from spyro_rpc.config import validate  # noqa: E402
from spyro_rpc.memory import Replay  # noqa: E402
from spyro_rpc.reader import Reader  # noqa: E402
from spyro_rpc.simulate import BASE  # noqa: E402
from spyro_rpc.state import Tracker  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"
DOCTOR_SHEMP = FIXTURES / "s1_doctor_shemp_in_play.json.gz"


def config(**changes) -> dict:
    cfg, problems = validate(changes)
    assert not problems, problems
    return cfg


def snap(at: float = 1000.0, **changes):
    return replace(BASE, at=at, **changes)


def tracker(start: float = 1000.0) -> Tracker:
    t = Tracker()
    t.game_started(start)
    return t


def replay_reader(fixture: Path = DOCTOR_SHEMP) -> tuple[Reader, Replay, Path]:
    """A Reader on a recording of the real game; the engine's places come from the recording (no scan)."""
    replay = Replay(fixture)
    folder = Path(tempfile.mkdtemp(prefix="spyrorpc-test-"))
    cache = folder / "unreal_cache.json"
    cache.write_text(json.dumps({replay.meta["build"]: replay.meta["cache"]}), encoding="utf-8")
    return Reader(replay, cache), replay, cache
