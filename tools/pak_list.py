"""Recon: list the files inside an Unreal Engine 4 .pak (version 3-4 index, unencrypted). Read-only."""
import struct
import sys


def read_fstring(buf, pos):
    (n,) = struct.unpack_from("<i", buf, pos)
    pos += 4
    if n == 0:
        return "", pos
    if n < 0:
        raw = buf[pos:pos + (-n) * 2]
        pos += (-n) * 2
        return raw.decode("utf-16-le").rstrip("\0"), pos
    raw = buf[pos:pos + n]
    pos += n
    return raw.decode("latin-1").rstrip("\0"), pos


def read_index(path):
    with open(path, "rb") as fh:
        fh.seek(-45, 2)
        footer = fh.read(45)
        encrypted, magic, version, index_offset, index_size = struct.unpack_from("<BIiqq", footer, 0)
        assert magic == 0x5A6F12E1, hex(magic)
        fh.seek(index_offset)
        index = fh.read(index_size)
    pos = 0
    mount, pos = read_fstring(index, pos)
    (count,) = struct.unpack_from("<i", index, pos)
    pos += 4
    entries = []
    for _ in range(count):
        name, pos = read_fstring(index, pos)
        offset, size, usize, method = struct.unpack_from("<qqqi", index, pos)
        pos += 28
        pos += 20  # sha1
        blocks = []
        if version >= 3:
            if method != 0:
                (nb,) = struct.unpack_from("<i", index, pos)
                pos += 4
                for _b in range(nb):
                    blocks.append(struct.unpack_from("<qq", index, pos))
                    pos += 16
            enc, block_size = struct.unpack_from("<BI", index, pos)
            pos += 5
        else:
            enc, block_size = 0, 0
        entries.append((name, offset, size, usize, method, enc, block_size, blocks))
    return version, encrypted, mount, entries


if __name__ == "__main__":
    path = sys.argv[1]
    version, encrypted, mount, entries = read_index(path)
    print(f"version={version} encrypted_index={encrypted} mount={mount!r} entries={len(entries)}")
    pattern = sys.argv[2].lower() if len(sys.argv) > 2 else None
    for e in entries:
        if pattern is None or pattern in e[0].lower():
            print(f"{e[3]:>12} m={e[4]} enc={e[5]}  {e[0]}")
