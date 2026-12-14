"""Unreal Engine 4.19 reflection, read from outside the game.

Every UObject knows its class, and every class lists its properties with their names and offsets. Once the engine's
name table (GNames) and the engine object (GEngine) are found, any value can be reached by property NAMES, e.g.
GEngine.GameViewport.World.GameState."current level": no address or offset is written in this program.

GNames and GEngine are found by their shape in the .exe's writable data (FINDINGS.md: 0.4 s the first time), then
their places are kept in %LOCALAPPDATA%\\SpyroRPC\\unreal_cache.json for this build of the game.

Layouts measured on the game's UE 4.19 build (FINDINGS.md, tools/ue_probe.py):
    UObject: ClassPrivate 0x10, NamePrivate 0x18 (FName: index, number), OuterPrivate 0x20
    UField.Next 0x28; UStruct: SuperStruct 0x30, Children 0x38, PropertiesSize 0x40, MinAlignment 0x44
    UProperty: ElementSize 0x34, Offset_Internal 0x44; then PropertyClass / Struct / Inner / KeyProp 0x70, ValueProp 0x78
    FNameEntry (TNameEntryArray, chunks of 16384): flags 0x0 (bit 0: UTF-16), text 0x10
"""

from __future__ import annotations

import json
import logging
import struct
from pathlib import Path

from .memory import Image, Reads, canonical

log = logging.getLogger("spyrorpc")

O_CLASS, O_NAME, O_OUTER = 0x10, 0x18, 0x20
F_NEXT = 0x28
S_SUPER, S_CHILDREN, S_SIZE, S_ALIGN = 0x30, 0x38, 0x40, 0x44
P_ELEMENT_SIZE, P_OFFSET, P_EXTRA, P_EXTRA2 = 0x34, 0x44, 0x70, 0x78
NAMES_PER_CHUNK = 16384
NAME_TABLE_TAIL = 128 * 8  # TNameEntryArray: 128 chunk pointers, then NumElements and NumChunks


def _align(value: int, alignment: int) -> int:
    return (value + alignment - 1) // alignment * alignment if alignment > 1 else value


class Unreal:
    """Names, objects and properties of one running game. Every read returns None when it fails."""

    def __init__(self, reads: Reads, image: Image, cache_path: Path | None = None):
        self.r = reads
        self.image = image
        self.cache_path = cache_path
        self.gnames: int | None = None
        self.engine: int | None = None
        self._names: dict[int, str | None] = {}
        self._props: dict[tuple[int, str], tuple | None] = {}
        self._class_names: dict[int, str | None] = {}

    # ------------------------------------------------------------------ finding the engine
    def locate(self) -> bool:
        """True once GNames and GEngine are known. Uses the cache for this build, else scans the .exe's data."""
        if self.gnames and self.engine:
            return True
        cached = self._cache_get()
        if cached:
            gnames = self.r.ptr(self.image.base + cached["gnames_slot"])
            engine = self.r.ptr(self.image.base + cached["engine_slot"])
            if self._is_name_table(gnames):
                self.gnames = gnames
                if self._is_engine(engine):
                    self.engine = engine
                    return True
        return self._scan()

    def _scan(self) -> bool:
        gnames_slot = engine_slot = None
        for section in self.image.sections:
            if not section.writable or section.size > 64 * 1024 * 1024:
                continue
            data = self.r.read(section.start, section.size)
            if data is None:
                continue
            count = len(data) // 8
            values = struct.unpack_from(f"<{count}Q", data)
            if self.gnames is None:
                for i, value in enumerate(values):
                    if canonical(value) and not value & 7 and self._is_name_table(value):
                        self.gnames, gnames_slot = value, section.start + i * 8
                        break
            if self.gnames is not None and self.engine is None:
                for i, value in enumerate(values):
                    if canonical(value) and not value & 7 and self._is_engine(value):
                        self.engine, engine_slot = value, section.start + i * 8
                        break
        if self.gnames and self.engine:
            if gnames_slot is None:  # found through the cache, GEngine moved
                gnames_slot = self.image.base + self._cache_get()["gnames_slot"]
            self._cache_put({"gnames_slot": gnames_slot - self.image.base, "engine_slot": engine_slot - self.image.base})
            log.info("Moteur Unreal trouvé (GNames base+%#x, GEngine base+%#x).", gnames_slot - self.image.base,
                     engine_slot - self.image.base)
            return True
        return False

    def _is_name_table(self, table: int | None) -> bool:
        if not canonical(table):
            return False
        tail = self.r.read(table + NAME_TABLE_TAIL, 8)
        if not tail:
            return False
        num, chunks = struct.unpack("<ii", tail)
        if not 10_000 < num < 4_000_000 or not 1 <= chunks <= 128 or chunks < (num + NAMES_PER_CHUNK - 1) // NAMES_PER_CHUNK:
            return False
        entry = self.r.ptr(self.r.ptr(table))
        raw = self.r.read(entry, 0x15) if entry else None
        return raw is not None and raw[0x10:0x15] == b"None\0"

    def _is_engine(self, obj: int | None) -> bool:
        return canonical(obj) and self.class_name(obj) == "GameEngine"

    def _cache_get(self) -> dict | None:
        try:
            entry = json.loads(self.cache_path.read_text(encoding="utf-8")).get(self.image.build)
        except (OSError, ValueError, AttributeError):
            return None
        if isinstance(entry, dict) and isinstance(entry.get("gnames_slot"), int) \
                and isinstance(entry.get("engine_slot"), int):
            return entry
        return None

    def _cache_put(self, entry: dict) -> None:
        if self.cache_path is None:
            return
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        data[self.image.build] = entry
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(data, indent=1), encoding="utf-8")
        except OSError:
            pass

    # ------------------------------------------------------------------ names and objects
    def name(self, index: int) -> str | None:
        if index in self._names:
            return self._names[index]
        text = None
        if self.gnames and 0 <= index < 4_000_000:
            chunk = self.r.ptr(self.gnames + (index // NAMES_PER_CHUNK) * 8)
            entry = self.r.ptr(chunk + (index % NAMES_PER_CHUNK) * 8) if chunk else None
            raw = self.r.read(entry, 0x10 + 128) if entry else None
            if raw is None and entry:
                raw = self.r.read(entry, 0x10 + 32)
            if raw:
                body = raw[0x10:]
                if struct.unpack_from("<i", raw, 0)[0] & 1:  # UTF-16 name
                    end = next((i for i in range(0, len(body) - 1, 2) if body[i] == body[i + 1] == 0), len(body))
                    text = body[:end].decode("utf-16-le", "replace")
                else:
                    text = body.split(b"\0", 1)[0].decode("latin-1")
        if text is not None:  # a failed read is tried again next time
            self._names[index] = text
        return text

    def fname(self, address: int | None) -> str | None:
        raw = self.r.read(address, 8) if address else None
        if not raw:
            return None
        index, number = struct.unpack("<ii", raw)
        base = self.name(index)
        if base is None:
            return None
        return base if number == 0 else f"{base}_{number - 1}"

    def obj_name(self, obj: int | None) -> str | None:
        return self.fname(obj + O_NAME) if canonical(obj) else None

    def obj_class(self, obj: int | None) -> int | None:
        return self.r.ptr(obj + O_CLASS) if canonical(obj) else None

    def class_name(self, obj: int | None) -> str | None:
        cls = self.obj_class(obj)
        if cls is None:
            return None
        if cls not in self._class_names:
            name = self.obj_name(cls)
            if name is None:
                return None
            self._class_names[cls] = name
        return self._class_names[cls]

    def class_chain(self, obj: int | None) -> list[str]:
        """The object's class and its parents, nearest first ("BP_CPS1999_Playable_C", "BP_Base_Playable_C"…)."""
        names, cls = [], self.obj_class(obj)
        while cls and len(names) < 16:
            names.append(self.obj_name(cls) or "?")
            cls = self.r.ptr(cls + S_SUPER)
        return names

    # ------------------------------------------------------------------ properties
    def prop(self, struct_ptr: int | None, name: str):
        """(offset, kind, element size, property address) of a property of a class or struct, parents included."""
        if not canonical(struct_ptr):
            return None
        key = (struct_ptr, name)
        if key in self._props:
            return self._props[key]
        found, owner, depth = None, struct_ptr, 0
        while owner and found is None and depth < 32:
            field, guard = self.r.ptr(owner + S_CHILDREN), 0
            while field and guard < 4000:
                if self.obj_name(field) == name:
                    kind = self.class_name(field) or "?"
                    raw = self.r.read(field + P_ELEMENT_SIZE, P_OFFSET + 4 - P_ELEMENT_SIZE)
                    if raw and kind.endswith("Property"):
                        size = struct.unpack_from("<i", raw, 0)[0]
                        offset = struct.unpack_from("<i", raw, P_OFFSET - P_ELEMENT_SIZE)[0]
                        found = (offset, kind, size, field)
                    break
                field, guard = self.r.ptr(field + F_NEXT), guard + 1
            owner, depth = self.r.ptr(owner + S_SUPER), depth + 1
        if found is not None:
            self._props[key] = found
        return found

    def field(self, obj: int | None, name: str):
        return self.prop(self.obj_class(obj), name)

    def at(self, obj: int | None, name: str) -> int | None:
        """Address of a property's value inside an object (or a struct when obj is a (struct_ptr, address) pair)."""
        if isinstance(obj, tuple):
            struct_ptr, base = obj
            found = self.prop(struct_ptr, name)
        else:
            base, found = obj, self.field(obj, name)
        return base + found[0] if found and canonical(base) else None

    def obj(self, obj, name: str) -> int | None:
        return self.r.ptr(self.at(obj, name))

    def follow(self, obj, *names: str) -> int | None:
        for name in names:
            obj = self.obj(obj, name)
            if obj is None:
                return None
        return obj

    def struct_of(self, prop) -> int | None:
        """The UScriptStruct of a StructProperty, or of an ArrayProperty's / MapProperty's struct elements."""
        if prop is None:
            return None
        offset, kind, size, address = prop
        if kind == "StructProperty":
            return self.r.ptr(address + P_EXTRA)
        if kind == "ArrayProperty":
            inner = self.r.ptr(address + P_EXTRA)
            return self.r.ptr(inner + P_EXTRA) if self.class_name(inner) == "StructProperty" else None
        return None

    def _key_value(self, address: int) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        """Of a MapProperty: ((size, alignment, struct), (size, alignment, struct)) of its key and value."""
        out = []
        for slot in (P_EXTRA, P_EXTRA2):
            prop = self.r.ptr(address + slot)
            kind = self.class_name(prop) or ""
            size = self.r.i32(prop + P_ELEMENT_SIZE) or 0
            struct_ptr = 0
            if kind == "StructProperty":
                struct_ptr = self.r.ptr(prop + P_EXTRA) or 0
                alignment = self.r.i32(struct_ptr + S_ALIGN) or 8
            elif kind == "NameProperty":
                alignment = 4
            elif kind in ("BoolProperty", "ByteProperty", "EnumProperty", "Int8Property"):
                alignment = 1 if size == 1 else min(size, 8)
            else:
                alignment = min(max(size, 1), 8)
            out.append((size, alignment, struct_ptr))
        return out[0], out[1]

    def map_layout(self, prop) -> tuple[int, int, int, int] | None:
        """(value offset in a pair, element size, key struct, value struct) of a TMap property: computed from the
        key's and value's sizes and alignments, the way the engine lays out TSetElement<TPair<K, V>>."""
        if prop is None or prop[1] != "MapProperty":
            return None
        (ksize, kalign, kstruct), (vsize, valign, vstruct) = self._key_value(prop[3])
        if not ksize or not vsize:
            return None
        pair_align = max(kalign, valign, 1)
        value_offset = _align(ksize, valign)
        pair_size = _align(value_offset + vsize, pair_align)
        element = _align(pair_size + 8, max(pair_align, 4))  # + FSetElementId HashNextId + int32 HashIndex
        return value_offset, element, kstruct, vstruct

    def map_elements(self, address: int | None, element_size: int, limit: int = 20_000) -> list[int]:
        """Addresses of the used elements of a TMap / TSet: TSparseArray {TArray Data; TBitArray AllocationFlags
        (4 inline words, SecondaryData, NumBits, MaxBits); …}. Once the bits outgrow the 4 inline words, all of
        them are in SecondaryData (FINDINGS.md)."""
        raw = self.r.read(address, 0x30) if address else None
        if not raw:
            return []
        data, num, _capacity = struct.unpack_from("<Qii", raw, 0)
        if not canonical(data) or not 0 < num <= limit:
            return []
        words = list(struct.unpack_from("<4I", raw, 0x10))
        secondary = struct.unpack_from("<Q", raw, 0x20)[0]
        if secondary:
            count = (num + 31) // 32
            bits = self.r.read(secondary, count * 4) if canonical(secondary) else None
            if bits is None:
                return []
            words = list(struct.unpack(f"<{count}I", bits))
        return [data + i * element_size for i in range(num) if i // 32 < len(words) and words[i // 32] >> (i % 32) & 1]

    def bool_at(self, obj, name: str) -> bool | None:
        """A BoolProperty can be a single bit of a byte: its byte offset and mask are read from the property."""
        if isinstance(obj, tuple):
            found, base = self.prop(obj[0], name), obj[1]
        else:
            found, base = self.field(obj, name), obj
        if not found or found[1] != "BoolProperty":
            return None
        info = self.r.read(found[3] + P_EXTRA, 4)
        if not info:
            return None
        _field_size, byte_offset, byte_mask, _field_mask = info
        value = self.r.u8(base + found[0] + byte_offset)
        return None if value is None else bool(value & byte_mask)
