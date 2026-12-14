"""Recon: extract one file from a UE4 .pak (v4, zlib) and dump .locres entries as JSON lines. Read-only."""
import json
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pak_list import read_index  # noqa: E402

LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")


def extract(pak_path, wanted):
    version, _enc, mount, entries = read_index(pak_path)
    prefix = mount.replace("../../../", "")
    for name, offset, size, usize, method, enc, block_size, blocks in entries:
        if (prefix + name).lower() == wanted.lower() or name.lower() == wanted.lower():
            with open(pak_path, "rb") as fh:
                if method == 0:
                    # skip the serialized entry header in front of the data
                    header = 8 + 8 + 8 + 4 + 20 + (5 if version >= 3 else 0)
                    fh.seek(offset + header)
                    return fh.read(size)
                out = bytearray()
                for start, end in blocks:
                    fh.seek(start)
                    out += zlib.decompress(fh.read(end - start))
                return bytes(out[:usize])
    raise FileNotFoundError(wanted)


def fstring(buf, pos):
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        s = buf[pos:pos - n * 2].decode("utf-16-le").rstrip("\0")
        return s, pos - n * 2
    s = buf[pos:pos + n].decode("utf-8", "replace").rstrip("\0")
    return s, pos + n


def parse_locres(data):
    pos = 0
    version = 0
    if data[:16] == LOCRES_MAGIC:
        version = data[16]
        pos = 17
    out = []
    if version == 0:
        (ns_count,) = struct.unpack_from("<I", data, pos); pos += 4
        for _ in range(ns_count):
            ns, pos = fstring(data, pos)
            (kc,) = struct.unpack_from("<I", data, pos); pos += 4
            for _ in range(kc):
                key, pos = fstring(data, pos)
                pos += 4  # source hash
                text, pos = fstring(data, pos)
                out.append((ns, key, text))
        return version, out
    (strings_offset,) = struct.unpack_from("<q", data, pos); pos += 8
    if version >= 2:
        pos += 4  # entries count
    # localized strings array
    sp = strings_offset
    (sc,) = struct.unpack_from("<i", data, sp); sp += 4
    strings = []
    for _ in range(sc):
        s, sp = fstring(data, sp)
        if version >= 3:
            sp += 4  # refcount
        strings.append(s)
    (ns_count,) = struct.unpack_from("<I", data, pos); pos += 4
    for _ in range(ns_count):
        if version >= 2:
            pos += 4
        ns, pos = fstring(data, pos)
        (kc,) = struct.unpack_from("<I", data, pos); pos += 4
        for _ in range(kc):
            if version >= 2:
                pos += 4
            key, pos = fstring(data, pos)
            pos += 4  # source hash
            (idx,) = struct.unpack_from("<i", data, pos); pos += 4
            out.append((ns, key, strings[idx] if 0 <= idx < len(strings) else None))
    return version, out


if __name__ == "__main__":
    pak, inner, dest = sys.argv[1], sys.argv[2], sys.argv[3]
    data = extract(pak, inner)
    version, rows = parse_locres(data)
    with open(dest, "w", encoding="utf-8") as fh:
        for ns, key, text in rows:
            fh.write(json.dumps({"ns": ns, "key": key, "text": text}, ensure_ascii=False) + "\n")
    print(f"locres version {version}, {len(rows)} entries -> {dest}")
