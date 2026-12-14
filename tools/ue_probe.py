"""Read-only probe of Spyro Reignited Trilogy's memory through Unreal Engine 4 reflection.

Recon tool (step 1): finds the engine's name table (GNames) and object table (GObjects) by their shape, then lists
classes, their properties (name, type, offset) and live objects, so that the values the Rich Presence needs can be
found by NAME instead of hard-coded addresses.

The process is opened with PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION only. Nothing is written, nothing is
injected.

    python tools/ue_probe.py info
    python tools/ue_probe.py names <regex>
    python tools/ue_probe.py classes <regex>
    python tools/ue_probe.py props <ClassName>
    python tools/ue_probe.py objects <class regex> [--all]
    python tools/ue_probe.py dump <0xADDRESS | object name regex>
    python tools/ue_probe.py world
    python tools/ue_probe.py watch <0xADDRESS> [property ...]
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import struct
import sys
import time
from pathlib import Path

EXE_NAMES = ("spyro-win64-shipping.exe",)

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x2

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
ntdll = ctypes.WinDLL("ntdll")


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


class PROCESS_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("ExitStatus", ctypes.c_void_p), ("PebBaseAddress", ctypes.c_void_p),
                ("AffinityMask", ctypes.c_void_p), ("BasePriority", ctypes.c_void_p),
                ("UniqueProcessId", ctypes.c_void_p), ("InheritedFromUniqueProcessId", ctypes.c_void_p)]


k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
k32.OpenProcess.restype = wt.HANDLE
k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.ReadProcessMemory.restype = wt.BOOL
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.CloseHandle.argtypes = [wt.HANDLE]
ntdll.NtQueryInformationProcess.argtypes = [wt.HANDLE, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong,
                                            ctypes.POINTER(ctypes.c_ulong)]
ntdll.NtQueryInformationProcess.restype = ctypes.c_long

CACHE = Path(os.environ.get("LOCALAPPDATA", ".")) / "SpyroRPC" / "ue_probe_cache.json"


def find_process():
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    found = None
    ok = k32.Process32FirstW(snap, ctypes.byref(entry))
    while ok:
        if entry.szExeFile.lower() in EXE_NAMES:
            found = (entry.th32ProcessID, entry.szExeFile)
            break
        ok = k32.Process32NextW(snap, ctypes.byref(entry))
    k32.CloseHandle(snap)
    return found


def canonical(p):
    return 0x10000 <= p < 0x7FFFFFFFFFFF


class Proc:
    def __init__(self, pid):
        self.pid = pid
        self.h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not self.h:
            raise OSError(f"OpenProcess failed: error {ctypes.get_last_error()}")
        self.reads = 0

    def read(self, addr, size):
        if not addr or size <= 0 or not canonical(addr):
            return None
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t()
        self.reads += 1
        if not k32.ReadProcessMemory(self.h, addr, buf, size, ctypes.byref(got)) or got.value != size:
            return None
        return buf.raw

    def _u(self, fmt, addr):
        d = self.read(addr, struct.calcsize(fmt))
        return struct.unpack(fmt, d)[0] if d else None

    def u8(self, a): return self._u("<B", a)
    def u16(self, a): return self._u("<H", a)
    def i32(self, a): return self._u("<i", a)
    def u32(self, a): return self._u("<I", a)
    def u64(self, a): return self._u("<Q", a)
    def i64(self, a): return self._u("<q", a)
    def f32(self, a): return self._u("<f", a)
    def f64(self, a): return self._u("<d", a)

    def ptr(self, a):
        v = self.u64(a)
        return v if v and canonical(v) else None

    def image_base(self):
        pbi = PROCESS_BASIC_INFORMATION()
        st = ntdll.NtQueryInformationProcess(self.h, 0, ctypes.byref(pbi), ctypes.sizeof(pbi), None)
        if st != 0:
            raise OSError(f"NtQueryInformationProcess failed: {st:#x}")
        return self.u64(pbi.PebBaseAddress + 0x10)

    def sections(self, base):
        head = self.read(base, 0x1000)
        pe = struct.unpack_from("<I", head, 0x3C)[0]
        nsec = struct.unpack_from("<H", head, pe + 6)[0]
        stamp = struct.unpack_from("<I", head, pe + 8)[0]
        opt = struct.unpack_from("<H", head, pe + 20)[0]
        size_image = struct.unpack_from("<I", head, pe + 24 + 56)[0]
        secs = []
        for i in range(nsec):
            o = pe + 24 + opt + i * 40
            name = head[o:o + 8].rstrip(b"\0").decode("latin-1")
            vsize, va = struct.unpack_from("<II", head, o + 8)
            chars = struct.unpack_from("<I", head, o + 36)[0]
            secs.append((name, base + va, vsize, chars))
        return stamp, size_image, secs


class UE:
    """Names, objects and reflection, with offsets measured on live data where possible."""

    # UObject (stable across UE4)
    O_CLASS, O_NAME, O_OUTER, O_INDEX = 0x10, 0x18, 0x20, 0x0C
    # UField / UStruct / UProperty (UE 4.19 layout, checked in detect_layout)
    F_NEXT = 0x28
    S_SUPER, S_CHILDREN, S_SIZE = 0x30, 0x38, 0x40
    P_ARRAYDIM, P_ELEMSIZE, P_FLAGS, P_OFFSET = 0x30, 0x34, 0x38, 0x44
    P_EXTRA = 0x70  # PropertyClass / Struct / Inner / Enum / bool field size

    def __init__(self, proc: Proc, verbose=True):
        self.p = proc
        self.v = verbose
        self.base = proc.image_base()
        self.stamp, self.size_image, self.secs = proc.sections(self.base)
        self.names_cache = {}
        self.gnames = None  # address of TNameEntryArray
        self.gobjects = None  # address of FUObjectArray
        self.obj_layout = None  # ("fixed"|"chunked", items, max, num, item_size)
        self.objects_list = None

    # ---------------------------------------------------------------- discovery

    def writable_data(self):
        for name, start, size, chars in self.secs:
            if chars & 0x80000000 and chars & 0x40:  # MEM_WRITE + initialized data
                data = self.p.read(start, size)
                if data is None:  # read page by page
                    parts = []
                    for off in range(0, size, 0x1000):
                        parts.append(self.p.read(start + off, min(0x1000, size - off)) or b"\0" * min(0x1000, size - off))
                    data = b"".join(parts)
                yield name, start, data

    def discover(self):
        cached = self._cache_get()
        if cached:
            self.gnames = self.p.ptr(self.base + cached["gnames_rva"])
            self.gobjects = self.base + cached["gobjects_rva"]
            if self._check_gnames(self.gnames) and self._check_gobjects(self.gobjects):
                if self.v:
                    print(f"[cache] GNames ptr @ base+{cached['gnames_rva']:#x}, GObjects @ base+{cached['gobjects_rva']:#x}")
                return
        t = time.time()
        gnames_slot = None
        for name, start, data in self.writable_data():
            n = len(data) // 8
            qwords = struct.unpack_from(f"<{n}Q", data)
            for i, v in enumerate(qwords):
                if not (0x10000 <= v < 0x7FFFFFFFFFFF) or v & 7:
                    continue
                addr = start + i * 8
                if self.gobjects is None and i >= 2 and self._check_gobjects(addr - 0x10, quick=data, at=i * 8 - 0x10):
                    self.gobjects = addr - 0x10
                    if self.v:
                        print(f"GObjects found in {name} at base+{self.gobjects - self.base:#x} ({self.obj_layout[0]})")
                if gnames_slot is None and self._check_gnames(v):
                    gnames_slot = addr
                    self.gnames = v
                    if self.v:
                        print(f"GNames pointer found in {name} at base+{addr - self.base:#x}")
                if self.gobjects is not None and gnames_slot is not None:
                    break
            if self.gobjects is not None and gnames_slot is not None:
                break
        if self.v:
            print(f"scan took {time.time() - t:.1f}s, {self.p.reads} reads")
        if self.gobjects is None or gnames_slot is None:
            raise RuntimeError("GNames or GObjects not found")
        self._cache_put({"gnames_rva": gnames_slot - self.base, "gobjects_rva": self.gobjects - self.base})

    def _cache_key(self):
        return f"{self.size_image:#x}-{self.stamp:#x}"

    def _cache_get(self):
        try:
            return json.loads(CACHE.read_text(encoding="utf-8")).get(self._cache_key())
        except (OSError, ValueError):
            return None

    def _cache_put(self, value):
        try:
            data = json.loads(CACHE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data[self._cache_key()] = value
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(data, indent=1), encoding="utf-8")

    def _check_gnames(self, arr):
        """TNameEntryArray: FNameEntry** Chunks[128]; int32 NumElements; int32 NumChunks. Entry 0 is "None"."""
        if not arr:
            return False
        tail = self.p.read(arr + 0x400, 8)
        if not tail:
            return False
        num, chunks = struct.unpack("<ii", tail)
        if not (10_000 < num < 4_000_000) or not (1 <= chunks <= 128) or chunks < (num + 16383) // 16384:
            return False
        chunk0 = self.p.ptr(arr)
        e0 = self.p.ptr(chunk0) if chunk0 else None
        if not e0:
            return False
        raw = self.p.read(e0, 0x18)
        return raw is not None and raw[0x10:0x15] == b"None\0"

    def _check_gobjects(self, addr, quick=None, at=0):
        if quick is not None:
            if at < 0 or at + 0x30 > len(quick):
                return False
            head = quick[at:at + 0x30]
        else:
            head = self.p.read(addr, 0x30)
            if not head:
                return False
        first_gc, last_non_gc, max_not_gc = struct.unpack_from("<iii", head, 0)
        if not (-1 <= first_gc < 1_000_000 and -1 <= last_non_gc < 1_000_000 and 0 <= max_not_gc < 1_000_000):
            return False
        if head[0x0C] > 1:
            return False
        objects = struct.unpack_from("<Q", head, 0x10)[0]
        if not canonical(objects):
            return False
        # Fixed array (UE <= 4.19): Objects, MaxElements, NumElements
        max_e, num_e = struct.unpack_from("<ii", head, 0x18)
        if 1000 < num_e <= max_e <= 16_000_000 and self._check_items("fixed", objects, num_e, max_e):
            return True
        # Chunked array (UE 4.20+): Objects (chunk table), PreAllocated, MaxElements, NumElements, MaxChunks, NumChunks
        max_e, num_e, max_c, num_c = struct.unpack_from("<iiii", head, 0x20)
        if 1000 < num_e <= max_e <= 16_000_000 and 0 < num_c <= max_c and self._check_items("chunked", objects, num_e, max_e):
            return True
        return False

    def _check_items(self, kind, objects, num, mx):
        for item_size in (0x18, 0x10, 0x20):
            ok = True
            for i in range(1, 12):
                item = self._item_addr(kind, objects, i, item_size)
                obj = self.p.ptr(item) if item else None
                if not obj or self.p.i32(obj + self.O_INDEX) != i:
                    ok = False
                    break
            if ok:
                self.obj_layout = (kind, objects, mx, num, item_size)
                return True
        return False

    def _item_addr(self, kind, objects, i, item_size, chunk=65536):
        if kind == "fixed":
            return objects + i * item_size
        table = self.p.ptr(objects + (i // chunk) * 8)
        return table + (i % chunk) * item_size if table else None

    # ---------------------------------------------------------------- names

    def name(self, index):
        if index in self.names_cache:
            return self.names_cache[index]
        s = None
        if 0 <= index < 4_000_000 and self.gnames:
            chunk = self.p.ptr(self.gnames + (index // 16384) * 8)
            entry = self.p.ptr(chunk + (index % 16384) * 8) if chunk else None
            if entry:
                raw = self.p.read(entry, 0x10 + 256)
                if raw is None:
                    raw = self.p.read(entry, 0x10 + 64)
                if raw:
                    flag = struct.unpack_from("<i", raw, 0)[0]
                    body = raw[0x10:]
                    if flag & 1:  # wide
                        end = 0
                        while end + 1 < len(body) and (body[end] or body[end + 1]):
                            end += 2
                        s = body[:end].decode("utf-16-le", "replace")
                    else:
                        s = body.split(b"\0", 1)[0].decode("latin-1")
        self.names_cache[index] = s
        return s

    def fname(self, addr):
        d = self.p.read(addr, 8)
        if not d:
            return None
        idx, num = struct.unpack("<ii", d)
        base = self.name(idx)
        if base is None:
            return None
        return base if num == 0 else f"{base}_{num - 1}"

    # ---------------------------------------------------------------- objects

    def num_objects(self):
        head = self.p.read(self.gobjects + 0x10, 0x20)
        kind = self.obj_layout[0]
        return struct.unpack_from("<i", head, 0x0C if kind == "fixed" else 0x14)[0]

    def iter_objects(self):
        kind, objects, _mx, _num, item_size = self.obj_layout
        n = self.num_objects()
        if kind == "fixed":
            blob = self.p.read(objects, n * item_size)
            if blob:
                for i in range(n):
                    o = struct.unpack_from("<Q", blob, i * item_size)[0]
                    if canonical(o):
                        yield i, o
                return
        for i in range(n):
            item = self._item_addr(kind, objects, i, item_size)
            o = self.p.ptr(item) if item else None
            if o:
                yield i, o

    def obj_class(self, o):
        return self.p.ptr(o + self.O_CLASS)

    def obj_name(self, o):
        return self.fname(o + self.O_NAME)

    def obj_outer(self, o):
        return self.p.ptr(o + self.O_OUTER)

    def full_name(self, o, limit=12):
        parts = []
        cur = o
        while cur and limit:
            parts.append(self.obj_name(cur) or "?")
            cur = self.obj_outer(cur)
            limit -= 1
        return ".".join(reversed(parts))

    def class_name(self, o):
        c = self.obj_class(o)
        return self.obj_name(c) if c else None

    def all_objects(self):
        if self.objects_list is None:
            t = time.time()
            out = []
            for i, o in self.iter_objects():
                head = self.p.read(o, 0x28)
                if not head:
                    continue
                flags = struct.unpack_from("<i", head, 0x08)[0]
                cls = struct.unpack_from("<Q", head, 0x10)[0]
                nidx, nnum = struct.unpack_from("<ii", head, 0x18)
                outer = struct.unpack_from("<Q", head, 0x20)[0]
                out.append((i, o, flags, cls, nidx, nnum, outer))
            self.objects_list = out
            if self.v:
                print(f"[{len(out)} objects read in {time.time() - t:.1f}s]")
        return self.objects_list

    def find_class(self, name):
        """UClass or UScriptStruct object named `name` (exact)."""
        for i, o, flags, cls, nidx, nnum, outer in self.all_objects():
            if nnum == 0 and self.name(nidx) == name:
                cname = self.obj_name(cls) if cls else None
                if cname in ("Class", "ScriptStruct", "BlueprintGeneratedClass", "WidgetBlueprintGeneratedClass",
                             "AnimBlueprintGeneratedClass", "UserDefinedStruct"):
                    return o
        return None

    # ---------------------------------------------------------------- reflection

    def super_struct(self, s):
        return self.p.ptr(s + self.S_SUPER)

    def props(self, s, inherited=True):
        out = []
        chain = []
        cur = s
        while cur and len(chain) < 32:
            chain.append(cur)
            if not inherited:
                break
            cur = self.super_struct(cur)
        for st in reversed(chain):
            owner = self.obj_name(st)
            f = self.p.ptr(st + self.S_CHILDREN)
            guard = 0
            while f and guard < 2000:
                guard += 1
                kind = self.class_name(f) or "?"
                if kind.endswith("Property"):
                    raw = self.p.read(f + 0x30, 0x50)
                    if raw:
                        dim, esize = struct.unpack_from("<ii", raw, 0)
                        offset = struct.unpack_from("<i", raw, self.P_OFFSET - 0x30)[0]
                        extra = struct.unpack_from("<Q", raw, self.P_EXTRA - 0x30)[0] if len(raw) >= 0x48 else 0
                        out.append({"owner": owner, "name": self.obj_name(f), "kind": kind, "offset": offset,
                                    "size": esize, "dim": dim, "addr": f, "extra": extra})
                f = self.p.ptr(f + self.F_NEXT)
        return out

    def describe_type(self, prop):
        kind = prop["kind"]
        extra = prop["extra"] if canonical(prop["extra"]) else 0
        if kind in ("ObjectProperty", "ClassProperty", "WeakObjectProperty", "SoftObjectProperty",
                    "LazyObjectProperty", "StructProperty", "ByteProperty", "EnumProperty"):
            target = extra
            if kind == "EnumProperty":
                target = self.p.ptr(prop["addr"] + self.P_EXTRA + 8)
            if target:
                return f"{kind}<{self.obj_name(target)}>"
        if kind in ("ArrayProperty", "SetProperty"):
            inner = extra
            if inner:
                ip = {"kind": self.class_name(inner) or "?", "extra": self.p.u64(inner + self.P_EXTRA) or 0,
                      "addr": inner}
                return f"{kind}<{self.describe_type(ip)}>"
        if kind == "MapProperty":
            k = self.p.ptr(prop["addr"] + self.P_EXTRA)
            v = self.p.ptr(prop["addr"] + self.P_EXTRA + 8)
            return f"MapProperty<{self.class_name(k) if k else '?'},{self.class_name(v) if v else '?'}>"
        return kind

    def detect_layout(self):
        """Checks the UStruct / UProperty offsets on /Script/CoreUObject.Vector (X, Y, Z floats at 0, 4, 8)."""
        vec = self.find_class("Vector")
        if not vec:
            return "Vector struct not found"
        found = []
        for children in range(0x30, 0x90, 8):
            f = self.p.ptr(vec + children)
            names = []
            props = []
            while f and len(names) < 5:
                names.append(self.obj_name(f))
                props.append(f)
                f = self.p.ptr(f + self.F_NEXT)
            if names[:3] == ["X", "Y", "Z"]:
                for off in range(0x30, 0x70, 4):
                    vals = [self.p.i32(p + off) for p in props[:3]]
                    if vals == [0, 4, 8]:
                        found.append((children, off))
        if not found:
            return "layout NOT confirmed (Vector X/Y/Z not found)"
        children, off = found[0]
        self.S_CHILDREN = children
        self.P_OFFSET = off
        return f"UStruct.Children @ {children:#x}, UProperty.Offset @ {off:#x}"

    # ---------------------------------------------------------------- values

    def read_value(self, obj, prop, depth=0):
        a = obj + prop["offset"]
        k = prop["kind"]
        try:
            if k == "BoolProperty":
                raw = self.p.read(prop["addr"] + self.P_EXTRA, 4)
                if raw:
                    _fs, byte_off, byte_mask, _fm = raw
                    b = self.p.u8(a + byte_off)
                    return None if b is None else bool(b & byte_mask)
            if k == "ByteProperty":
                return self.p.u8(a)
            if k in ("IntProperty",):
                return self.p.i32(a)
            if k == "UInt32Property":
                return self.p.u32(a)
            if k == "Int64Property":
                return self.p.i64(a)
            if k == "UInt64Property":
                return self.p.u64(a)
            if k == "Int16Property":
                return struct.unpack("<h", self.p.read(a, 2))[0]
            if k == "UInt16Property":
                return self.p.u16(a)
            if k == "Int8Property":
                return struct.unpack("<b", self.p.read(a, 1))[0]
            if k == "FloatProperty":
                v = self.p.f32(a)
                return None if v is None else round(v, 3)
            if k == "DoubleProperty":
                return self.p.f64(a)
            if k == "NameProperty":
                return self.fname(a)
            if k == "EnumProperty":
                return self.p.u8(a)
            if k == "StrProperty":
                return self.read_fstring(a)
            if k in ("ObjectProperty", "ClassProperty"):
                o = self.p.ptr(a)
                return f"{o:#x} {self.class_name(o)} {self.obj_name(o)}" if o else None
            if k == "ArrayProperty":
                data = self.p.read(a, 16)
                if data:
                    ptr, num, mx = struct.unpack("<Qii", data)
                    return f"TArray num={num} max={mx} data={ptr:#x}"
            if k == "TextProperty":
                return self.read_ftext(a)
        except (TypeError, struct.error):
            return None
        return "…"

    def read_fstring(self, a, limit=512):
        d = self.p.read(a, 16)
        if not d:
            return None
        ptr, num, _mx = struct.unpack("<Qii", d)
        if not ptr or not (0 < num <= limit):
            return ""
        raw = self.p.read(ptr, num * 2)
        return raw.decode("utf-16-le", "replace").rstrip("\0") if raw else None

    def read_ftext(self, a):
        """FText -> TSharedRef<ITextData>: the display FString is usually right after the vtable/history. Best effort."""
        data = self.p.ptr(a)
        if not data:
            return None
        for off in (0x08, 0x10, 0x18, 0x20, 0x28, 0x30, 0x38, 0x40):
            s = self.read_fstring(data + off, 256)
            if s:
                return f"«{s}» (+{off:#x})"
        return None


def connect(verbose=True):
    found = find_process()
    if not found:
        sys.exit("Spyro-Win64-Shipping.exe is not running.")
    pid, exe = found
    p = Proc(pid)
    ue = UE(p, verbose)
    if verbose:
        print(f"{exe} PID {pid}, image base {ue.base:#x}, SizeOfImage {ue.size_image:#x}, PE stamp {ue.stamp:#x}")
    ue.discover()
    return ue


def cmd_info(ue, _a):
    for name, start, size, chars in ue.secs:
        print(f"  section {name:8} base+{start - ue.base:#010x} size {size:#x} chars {chars:#x}")
    print(f"GNames array {ue.gnames:#x}; GObjects {ue.gobjects:#x} layout {ue.obj_layout[0]} item {ue.obj_layout[4]:#x}")
    print("names 0..12:", [ue.name(i) for i in range(13)])
    print("objects:", ue.num_objects())
    print(ue.detect_layout())
    for i, o in list(ue.iter_objects())[:5]:
        print(f"  #{i} {o:#x} {ue.class_name(o)} {ue.full_name(o)}")


def cmd_names(ue, a):
    rx = re.compile(a.pattern, re.I)
    head = ue.p.read(ue.gnames + 0x400, 8)
    num = struct.unpack("<i", head[:4])[0]
    hits = 0
    for i in range(num):
        n = ue.name(i)
        if n and rx.search(n):
            print(f"{i:7} {n}")
            hits += 1
            if hits >= a.limit:
                break


def cmd_classes(ue, a):
    rx = re.compile(a.pattern, re.I)
    for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
        cname = ue.obj_name(cls) if cls else None
        if cname not in ("Class", "ScriptStruct", "BlueprintGeneratedClass", "WidgetBlueprintGeneratedClass",
                         "UserDefinedStruct", "Enum", "UserDefinedEnum"):
            continue
        n = ue.name(nidx)
        if n and rx.search(n):
            sup = ue.super_struct(o) if cname != "Enum" else None
            print(f"{cname:30} {ue.full_name(o)}  : {ue.obj_name(sup) if sup else ''}")


def cmd_props(ue, a):
    ue.detect_layout()
    c = ue.find_class(a.name)
    if not c:
        sys.exit(f"class {a.name} not found")
    for p in ue.props(c, inherited=not a.own):
        print(f"{p['owner']:28} +{p['offset']:#06x} [{p['size']:#x}{'x' + str(p['dim']) if p['dim'] > 1 else ''}] "
              f"{p['name']:40} {ue.describe_type(p)}")


def cmd_objects(ue, a):
    rx = re.compile(a.pattern, re.I)
    shown = 0
    for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
        cname = ue.obj_name(cls) if cls else ""
        if cname and rx.search(cname):
            name = ue.name(nidx) or ""
            if not a.all and name.startswith("Default__"):
                continue
            print(f"#{i:6} {o:#x} {cname:40} {ue.full_name(o)}")
            shown += 1
            if shown >= a.limit:
                break


def find_world(ue):
    """GameEngine -> GameViewport -> World, all by property name."""
    for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
        cname = ue.obj_name(cls) if cls else ""
        if cname.endswith("GameEngine") and not (ue.name(nidx) or "").startswith("Default__"):
            vp = get_prop(ue, o, "GameViewport")
            viewport = ue.p.ptr(o + vp["offset"]) if vp else None
            wp = get_prop(ue, viewport, "World") if viewport else None
            return ue.p.ptr(viewport + wp["offset"]) if wp else None
    return None


def follow(ue, path):
    """'World.GameState.PlayerArray[0].PawnPrivate' -> object address (each step by property name)."""
    steps = path.split(".")
    if steps[0] != "World":
        sys.exit("a path starts with World")
    cur = find_world(ue)
    for step in steps[1:]:
        if not cur:
            return None
        m = re.fullmatch(r"(.+?)(?:\[(\d+)\])?", step)
        name, index = m.group(1), m.group(2)
        p = get_prop(ue, cur, name)
        if not p:
            sys.exit(f"{ue.class_name(cur)} has no property {name!r}")
        if p["kind"] == "ArrayProperty":
            data = ue.p.ptr(cur + p["offset"])
            num = ue.p.i32(cur + p["offset"] + 8) or 0
            i = int(index or 0)
            cur = ue.p.ptr(data + i * 8) if data and i < num else None
        elif p["kind"] == "StructProperty":
            cur = cur + p["offset"]  # inline struct: keep its address (dump needs the struct type, see dump --struct)
        else:
            cur = ue.p.ptr(cur + p["offset"])
    return cur


def resolve(ue, target):
    if re.fullmatch(r"0x[0-9a-fA-F]+", target):
        return int(target, 16)
    if target.startswith("World"):
        o = follow(ue, target)
        if not o:
            sys.exit(f"{target} is null")
        return o
    rx = re.compile(target, re.I)
    for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
        n = ue.name(nidx) or ""
        if rx.search(n) and not n.startswith("Default__"):
            return o
    sys.exit(f"no object matches {target}")


def cmd_dump(ue, a):
    ue.detect_layout()
    o = resolve(ue, a.target)
    c = ue.obj_class(o)
    print(f"{o:#x} {ue.obj_name(c)} {ue.full_name(o)}")
    for p in ue.props(c):
        if p["kind"] in ("DelegateProperty", "MulticastDelegateProperty", "MulticastInlineDelegateProperty"):
            continue
        val = ue.read_value(o, p)
        print(f"  {p['owner']:26} +{p['offset']:#06x} {p['name']:38} {ue.describe_type(p):40} = {val}")


def get_prop(ue, obj, name):
    c = ue.obj_class(obj)
    for p in ue.props(c):
        if p["name"] == name:
            return p
    return None


def cmd_world(ue, _a):
    ue.detect_layout()
    engine = None
    for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
        cname = ue.obj_name(cls) if cls else ""
        if cname.endswith("GameEngine") and not (ue.name(nidx) or "").startswith("Default__"):
            engine = o
            break
    print("GameEngine:", hex(engine) if engine else None, ue.class_name(engine) if engine else "")
    if not engine:
        return
    for chain in (["GameViewport", "World"], ["GameInstance"] if False else []):
        cur = engine
        for step in chain:
            p = get_prop(ue, cur, step)
            if not p:
                print("  no property", step)
                cur = None
                break
            cur = ue.p.ptr(cur + p["offset"])
            print(f"  {step} -> {cur:#x} {ue.class_name(cur)} {ue.full_name(cur)}" if cur else f"  {step} -> null")
            if not cur:
                break
        if cur and chain and chain[-1] == "World":
            world = cur
            for step in ("PersistentLevel", "OwningGameInstance", "AuthorityGameMode", "GameState"):
                p = get_prop(ue, world, step)
                v = ue.p.ptr(world + p["offset"]) if p else None
                print(f"  World.{step} -> {hex(v) if v else None} {ue.class_name(v) if v else ''} "
                      f"{ue.full_name(v) if v else ''}")


def enum_names(ue, enum_obj):
    """UEnum (4.19): UField (0x30) + FString CppType (0x10) -> TArray<TPair<FName, int64>> Names at +0x40."""
    data = ue.p.read(enum_obj + 0x40, 16)
    if not data:
        return []
    ptr, num, _mx = struct.unpack("<Qii", data)
    out = []
    for i in range(min(num, 512)):
        raw = ue.p.read(ptr + i * 16, 16)
        if not raw:
            break
        nidx, nnum, value = struct.unpack("<iiq", raw)
        base = ue.name(nidx)
        out.append((value, base if nnum == 0 else f"{base}_{nnum - 1}"))
    return out


def cmd_enum(ue, a):
    rx = re.compile(a.pattern, re.I)
    for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
        cname = ue.obj_name(cls) if cls else ""
        if cname in ("Enum", "UserDefinedEnum") and rx.search(ue.name(nidx) or ""):
            print(f"{cname} {ue.full_name(o)}")
            for value, name in enum_names(ue, o):
                print(f"   {value:4} {name}")


def read_tmap(ue, addr, pair_size, elem_size=None):
    """TMap/TSet in memory: TSparseArray {TArray Data; TBitArray AllocationFlags (4 inline uint32, secondary ptr,
    NumBits, MaxBits); FirstFreeIndex; NumFreeIndices} then the hash. Returns the addresses of allocated pairs."""
    raw = ue.p.read(addr, 0x50)
    if not raw:
        return []
    data, num, _mx = struct.unpack_from("<Qii", raw, 0)
    inline = struct.unpack_from("<4I", raw, 0x10)
    secondary = struct.unpack_from("<Q", raw, 0x20)[0]
    num_bits = struct.unpack_from("<i", raw, 0x28)[0]
    if elem_size is None:
        elem_size = ((pair_size + 7) // 8) * 8 + 8
    # TInlineAllocator: once the bit array outgrows its 4 inline words, ALL the bits live in SecondaryData
    words = list(inline)
    if secondary:
        nw = (max(num_bits, 1) + 31) // 32
        sec = ue.p.read(secondary, nw * 4)
        words = list(struct.unpack(f"<{nw}I", sec)) if sec else []
    out = []
    for i in range(max(0, min(num, 100_000))):
        w = i // 32
        if w < len(words) and words[w] >> (i % 32) & 1:
            out.append(data + i * elem_size)
    return out


def cmd_floatmap(ue, a):
    """Dumps a TMap<FString, float> found by property path, e.g. World.GameState....globalFloatMap."""
    *obj_path, prop_name = a.path.split(".")
    o = resolve(ue, ".".join(obj_path))
    p = get_prop(ue, o, prop_name)
    for pair in read_tmap(ue, o + p["offset"], 0x14):
        key = ue.read_fstring(pair, 256)
        val = ue.p.f32(pair + 0x10)
        print(f"  {key!r:60} = {val}")


INVENTORY_TYPES = None


def inventory_names(ue):
    global INVENTORY_TYPES
    if INVENTORY_TYPES is None:
        INVENTORY_TYPES = {}
        for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
            if ue.name(nidx) == "EInventoryType" and ue.obj_name(cls) == "Enum":
                INVENTORY_TYPES = {v: n.split("::")[-1] for v, n in enum_names(ue, o)}
                break
    return INVENTORY_TYPES


def cmd_itemmap(ue, a):
    """Dumps a TMap<EInventoryType, int32> found by property path (…PhasmidLevelInventoryMonitor.itemMap)."""
    *obj_path, prop_name = a.path.split(".")
    o = resolve(ue, ".".join(obj_path))
    p = get_prop(ue, o, prop_name)
    names = inventory_names(ue)
    for pair in read_tmap(ue, o + p["offset"], 8, 16):
        key = ue.p.u8(pair)
        val = ue.p.i32(pair + 4)
        print(f"  {names.get(key, key)!s:28} = {val}")


def datatable_rows(ue, table):
    """UDataTable: RowStruct (UScriptStruct*) at 0x28, RowMap TMap<FName, uint8*> at 0x30. -> [(row name, address)]"""
    out = []
    for pair in read_tmap(ue, table + 0x30, 0x10, 0x18):
        out.append((ue.fname(pair), ue.p.ptr(pair + 8)))
    return out


def cmd_table(ue, a):
    """Dumps every row of a DataTable (address or name regex) with its row struct's properties."""
    ue.detect_layout()
    if re.fullmatch(r"0x[0-9a-fA-F]+", a.target):
        table = int(a.target, 16)
    else:
        rx = re.compile(a.target, re.I)
        table = None
        for i, o, flags, cls, nidx, nnum, outer in ue.all_objects():
            if ue.obj_name(cls) == "DataTable" and rx.search(ue.name(nidx) or ""):
                table = o
                print("table", ue.full_name(o))
                break
        if not table:
            sys.exit("no DataTable matches")
    row_struct = ue.p.ptr(table + 0x28)
    props = ue.props(row_struct)
    names = inventory_names(ue)
    print(f"row struct {ue.obj_name(row_struct)}: {[p['name'] for p in props]}")
    for row, addr in datatable_rows(ue, table):
        vals = []
        for p in props:
            if p["kind"] == "StructProperty" and "LevelProgressionScalarMap" in ue.describe_type(p):
                pairs = read_tmap(ue, addr + p["offset"], 8, 16)
                vals.append(p["name"] + "=" + str({names.get(ue.p.u8(x), ue.p.u8(x)): ue.p.f32(x + 4) for x in pairs}))
            else:
                vals.append(f"{p['name']}={ue.read_value(addr, p)}")
        print(f"  {row}: " + " | ".join(vals))


def cmd_watch(ue, a):
    ue.detect_layout()
    o = resolve(ue, a.target)
    c = ue.obj_class(o)
    props = [p for p in ue.props(c) if not a.props or p["name"] in a.props]
    props = [p for p in props if p["kind"] not in ("DelegateProperty", "MulticastDelegateProperty")]
    print(f"watching {len(props)} properties of {ue.full_name(o)} (Ctrl+C to stop)")
    last = {}
    while True:
        for p in props:
            v = ue.read_value(o, p)
            if last.get(p["name"], "<unset>") != v:
                print(f"{time.strftime('%H:%M:%S')} {p['name']} = {v}")
                last[p["name"]] = v
        time.sleep(a.interval)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    s = sub.add_parser("names"); s.add_argument("pattern"); s.add_argument("--limit", type=int, default=200)
    s = sub.add_parser("classes"); s.add_argument("pattern")
    s = sub.add_parser("props"); s.add_argument("name"); s.add_argument("--own", action="store_true")
    s = sub.add_parser("objects"); s.add_argument("pattern"); s.add_argument("--all", action="store_true")
    s.add_argument("--limit", type=int, default=200)
    s = sub.add_parser("dump"); s.add_argument("target")
    sub.add_parser("world")
    s = sub.add_parser("watch"); s.add_argument("target"); s.add_argument("props", nargs="*")
    s.add_argument("--interval", type=float, default=0.5)
    s = sub.add_parser("enum"); s.add_argument("pattern")
    s = sub.add_parser("floatmap"); s.add_argument("path")
    s = sub.add_parser("itemmap"); s.add_argument("path")
    s = sub.add_parser("table"); s.add_argument("target")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ue = connect()
    {"info": cmd_info, "names": cmd_names, "classes": cmd_classes, "props": cmd_props, "objects": cmd_objects,
     "dump": cmd_dump, "world": cmd_world, "watch": cmd_watch, "enum": cmd_enum,
     "floatmap": cmd_floatmap, "itemmap": cmd_itemmap, "table": cmd_table}[a.cmd](ue, a)


if __name__ == "__main__":
    main()
