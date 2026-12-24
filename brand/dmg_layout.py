#!/usr/bin/env python3
"""Ardia's disk image window (picture, arrow, icon places) for an app and volume with our name.
Usage: dmg_layout.py <ardia's scripts/dmg/DS_Store> <app name> <out>

Finder keeps that layout in a .DS_Store: one leaf block of (name, kind, value) records. Two hold Ardia's name: the place
of the app's icon, and the alias that finds the background picture."""
import plistlib
import struct
import sys

LEAF, SIZE = 0x2004, 0x2000  # Ardia's file has one leaf block, here


def records(block):
    at, found = 8, []
    for _ in range(struct.unpack(">I", block[4:8])[0]):
        size = struct.unpack(">I", block[at:at + 4])[0]
        name = block[at + 4:at + 4 + size * 2].decode("utf-16-be")
        at += 4 + size * 2
        kind, form = block[at:at + 4], block[at + 4:at + 8]
        at += 8
        size = {b"blob": 4 + struct.unpack(">I", block[at:at + 4])[0], b"long": 4, b"type": 4}[form]
        found.append((name, kind, form, block[at:at + size]))
        at += size
    return found


def alias(old, volume):
    """The same version 2 alias record with another volume name."""
    wide = volume.encode("utf-16-be")
    new = {0x00: volume.encode(), 0x02: f"{volume}:.background.tiff".encode(),
           0x0F: struct.pack(">H", len(volume)) + wide, 0x13: f"/Volumes/{volume}".encode()}
    head = bytearray(old[:150])
    head[10:38] = bytes([len(volume)]) + volume.encode().ljust(27, b"\0")
    out, at = b"", 150
    while (tag := struct.unpack(">H", old[at:at + 2])[0]) != 0xFFFF:
        size = struct.unpack(">H", old[at + 2:at + 4])[0]
        value = new.get(tag, old[at + 4:at + 4 + size])
        out += struct.pack(">HH", tag, len(value)) + value + b"\0" * (len(value) % 2)
        at += 4 + size + size % 2
    out += b"\xff\xff\0\0"
    head[4:6] = struct.pack(">H", len(head) + len(out))
    return bytes(head) + out


def main():
    source, app, target = sys.argv[1:]
    data = bytearray(open(source, "rb").read())
    out, renamed = [], 0
    for name, kind, form, value in records(bytes(data[LEAF:LEAF + SIZE])):
        if name == "Ardia.app":
            name, renamed = f"{app}.app", renamed + 1
        if kind == b"icvp":
            view = plistlib.loads(value[4:])
            view["backgroundImageAlias"] = alias(view["backgroundImageAlias"], app)
            body = plistlib.dumps(view, fmt=plistlib.FMT_BINARY)
            value, renamed = struct.pack(">I", len(body)) + body, renamed + 1
        out.append((name, kind, form, value))
    if renamed != 2:
        sys.exit("dmg_layout.py: Ardia's window layout changed; it no longer names the app and the picture once each")
    out.sort(key=lambda r: (r[0].lower(), r[1]))
    block = struct.pack(">II", 0, len(out)) + b"".join(
        struct.pack(">I", len(n)) + n.encode("utf-16-be") + k + f + v for n, k, f, v in out)
    data[LEAF:LEAF + SIZE] = block.ljust(SIZE, b"\0")
    open(target, "wb").write(data)


main()
