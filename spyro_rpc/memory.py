"""Read-only access to the game's memory (64-bit).

The process is opened with PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION only: nothing is ever written to it,
nothing is injected, no code runs inside the game. The Xbox / Game Pass version accepts these rights without
administrator (measured on Sam's PC on 2026-12-14, FINDINGS.md). The image base comes from the process' PEB, the
sections from the PE header in memory (the .exe file itself can't be read: Xbox games protect it).

Adapted from Crash Bandicoot N. Sane Trilogy Better Presence (crash_presence/memory/process.py, MIT, same author).
"""

from __future__ import annotations

import base64
import bisect
import ctypes
import ctypes.wintypes as wt
import gzip
import json
import struct
from dataclasses import dataclass
from pathlib import Path

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
LOWEST, HIGHEST = 0x10000, 0x7FFFFFFFFFFF  # user-mode addresses of a 64-bit process


class _PROCESS_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("ExitStatus", ctypes.c_void_p), ("PebBaseAddress", ctypes.c_void_p),
                ("AffinityMask", ctypes.c_void_p), ("BasePriority", ctypes.c_void_p),
                ("UniqueProcessId", ctypes.c_void_p), ("InheritedFromUniqueProcessId", ctypes.c_void_p)]


_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_ntdll = ctypes.WinDLL("ntdll")
_k32.OpenProcess.restype = wt.HANDLE
_k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_k32.ReadProcessMemory.restype = wt.BOOL
_k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t,
                                   ctypes.POINTER(ctypes.c_size_t)]
_k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
_k32.CloseHandle.argtypes = [wt.HANDLE]
_ntdll.NtQueryInformationProcess.argtypes = [wt.HANDLE, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong,
                                             ctypes.POINTER(ctypes.c_ulong)]
_ntdll.NtQueryInformationProcess.restype = ctypes.c_long


def canonical(address) -> bool:
    return isinstance(address, int) and LOWEST <= address < HIGHEST


class Memory:
    """A read-only window on one process. Every read returns None when the memory can't be read."""

    def __init__(self, pid: int):
        self.pid = pid
        self.handle = _k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        self.error = 0 if self.handle else ctypes.get_last_error()
        self.reads = 0

    @property
    def ok(self) -> bool:
        return bool(self.handle)

    def close(self) -> None:
        if self.handle:
            _k32.CloseHandle(self.handle)
            self.handle = None

    def alive(self) -> bool:
        code = wt.DWORD()
        return bool(self.handle) and bool(_k32.GetExitCodeProcess(self.handle, ctypes.byref(code))) \
            and code.value == STILL_ACTIVE

    def read(self, address: int, size: int) -> bytes | None:
        if not self.handle or not canonical(address) or size <= 0:
            return None
        buffer = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        self.reads += 1
        if not _k32.ReadProcessMemory(self.handle, address, buffer, size, ctypes.byref(got)) or got.value != size:
            return None
        return buffer.raw

    def image_base(self) -> int | None:
        """Where the game's .exe is loaded (ASLR moves it at every launch): PEB.ImageBaseAddress."""
        if not self.handle:
            return None
        info = _PROCESS_BASIC_INFORMATION()
        if _ntdll.NtQueryInformationProcess(self.handle, 0, ctypes.byref(info), ctypes.sizeof(info), None) != 0:
            return None
        raw = self.read(info.PebBaseAddress + 0x10, 8)
        return struct.unpack("<Q", raw)[0] if raw else None


@dataclass(frozen=True)
class Section:
    name: str
    start: int
    size: int
    writable: bool


@dataclass(frozen=True)
class Image:
    base: int
    size: int  # SizeOfImage
    stamp: int  # PE TimeDateStamp: with the size, identifies the game's build
    sections: tuple[Section, ...]

    @property
    def build(self) -> str:
        return f"{self.size:x}-{self.stamp:x}"


class Reads:
    """Typed reads and Unreal strings on top of anything with read(address, size): Memory, a recording, a fake."""

    def __init__(self, source):
        self.source = source

    def read(self, address: int | None, size: int) -> bytes | None:
        if not canonical(address):
            return None
        return self.source.read(address, size)

    def _unpack(self, fmt: str, address: int | None):
        data = self.read(address, struct.calcsize(fmt))
        return struct.unpack(fmt, data)[0] if data else None

    def u8(self, address):
        return self._unpack("<B", address)

    def i32(self, address):
        return self._unpack("<i", address)

    def u32(self, address):
        return self._unpack("<I", address)

    def u64(self, address):
        return self._unpack("<Q", address)

    def f32(self, address):
        value = self._unpack("<f", address)
        return value if value is None or value == value else None  # NaN is not a value

    def ptr(self, address) -> int | None:
        value = self.u64(address)
        return value if canonical(value) else None

    def array(self, address) -> tuple[int | None, int]:
        """A TArray (data pointer, count, capacity) -> (data, count); (None, 0) when empty or unreadable."""
        raw = self.read(address, 16)
        if not raw:
            return None, 0
        data, num, capacity = struct.unpack("<Qii", raw)
        if not canonical(data) or not 0 < num <= max(capacity, 0) or num > 1_000_000:
            return None, 0
        return data, num

    def fstring(self, address, limit: int = 512) -> str | None:
        """An FString (TArray of UTF-16 characters, ending with a 0). "" when empty, None when unreadable."""
        raw = self.read(address, 16)
        if not raw:
            return None
        data, num, _capacity = struct.unpack("<Qii", raw)
        if num == 0:
            return ""
        if not canonical(data) or not 0 < num <= limit:
            return None
        text = self.read(data, num * 2)
        return text.decode("utf-16-le", "replace").split("\0", 1)[0] if text else None

    def image(self, base: int | None) -> Image | None:
        head = self.read(base, 0x1000) if base else None
        if not head or head[:2] != b"MZ":
            return None
        pe = struct.unpack_from("<I", head, 0x3C)[0]
        if pe + 0x200 > len(head) or head[pe:pe + 4] != b"PE\0\0":
            return None
        count = struct.unpack_from("<H", head, pe + 6)[0]
        stamp = struct.unpack_from("<I", head, pe + 8)[0]
        optional = struct.unpack_from("<H", head, pe + 20)[0]
        size = struct.unpack_from("<I", head, pe + 24 + 56)[0]
        sections = []
        for i in range(min(count, 32)):
            at = pe + 24 + optional + i * 40
            if at + 40 > len(head):
                break
            name = head[at:at + 8].rstrip(b"\0").decode("latin-1")
            vsize, va = struct.unpack_from("<II", head, at + 8)
            flags = struct.unpack_from("<I", head, at + 36)[0]
            sections.append(Section(name, base + va, vsize, bool(flags & 0x80000000) and bool(flags & 0x40)))
        return Image(base, size, stamp, tuple(sections))


class Recorder:
    """Wraps a source and keeps every successful read: tools/record_snapshot.py saves them for the tests."""

    def __init__(self, source):
        self.source = source
        self.blocks: dict[int, bytes] = {}

    def image_base(self):
        return self.source.image_base()

    def read(self, address, size):
        data = self.source.read(address, size)
        if data is not None:
            old = self.blocks.get(address)
            if old is None or len(old) < len(data):
                self.blocks[address] = data
        return data

    def save(self, path: Path, meta: dict | None = None) -> None:
        payload = {"meta": meta or {}, "blocks": {f"{a:x}": base64.b64encode(d).decode("ascii")
                                                  for a, d in sorted(self.blocks.items())}}
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            json.dump(payload, fh)


class Replay:
    """Serves the reads of a recording: any read that falls inside a recorded block; anything else fails, like an
    unmapped page. Lets the tests run the real reader on the real game's memory, without the game."""

    def __init__(self, path: Path):
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            payload = json.load(fh)
        self.meta = payload.get("meta", {})
        blocks = sorted((int(a, 16), base64.b64decode(d)) for a, d in payload["blocks"].items())
        self.starts = [a for a, _ in blocks]
        self.datas = [d for _, d in blocks]

    def image_base(self):
        return self.meta.get("image_base")

    def read(self, address, size):
        i = bisect.bisect_right(self.starts, address) - 1
        while i >= 0:
            start, data = self.starts[i], self.datas[i]
            if start + len(data) >= address + size:
                return data[address - start:address - start + size]
            if start + 0x100000 < address:  # blocks are small: no need to look further back
                break
            i -= 1
        return None
