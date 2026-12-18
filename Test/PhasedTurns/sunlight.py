"""Extract a local workload from Sunlight88 post 28. The save is never uploaded."""
import collections
import hashlib
import mmap
import re
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

SHA = "0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c"


def records(data, name):
    name = (name + "::write").encode("ascii")
    tag = b"\xfe\xff\xff\xff\x01" + bytes([len(name)]) + name
    return [m.end() for m in re.finditer(re.escape(tag), data)]


def field(data, first, current, key, fmt):
    offset = data.find(key, first, first + 30000)
    if offset < 0 or data[offset-13:offset-9] != b"\xff"*4:
        raise ValueError(key)
    tag = data[offset-9:offset-5]
    pos = offset + len(key) if first == current else data.find(tag, current, current + 18000)
    if current != first:
        following = struct.pack("<I", int.from_bytes(tag, "little") + 1)
        while pos >= 0:
            end = pos + 4 + struct.calcsize("<" + fmt)
            if data[end:end+4] == following or data[end:end+4] == b"\xfe\xff\xff\xff":
                break
            pos = data.find(tag, pos+1, current + 18000)
    if pos < 0 or data[pos:pos+4] != tag:
        raise ValueError((key,current))
    return struct.unpack_from("<" + fmt, data, pos + 4)[0]


def export(data, target):
    cities, plots, players, deals, units = [records(data, t) for t in
        ("CvCity", "CvPlot", "CvPlayer", "CvDeal", "CvUnit")]
    sizes = tuple(map(len, (cities, plots, players, deals, units)))
    if sizes != (382, 13824, 51, 1200, 14671):
        raise ValueError(sizes)
    live = []
    for i, pos in enumerate(players):
        # Unused NPC slots can contain only a short placeholder object.
        if i+1 < len(players) and players[i+1]-pos < 1000:
            continue
        pid = field(data, players[0], pos, b"CvPlayer::m_eID", "i")
        alive = field(data, players[0], pos, b"CvPlayer::m_bAlive", "B")
        if not 0 <= pid < 51 or alive not in (0,1):
            raise ValueError((i, pid, alive))
        if alive:
            live.append(pid)
    if len(set(live)) != len(live): raise ValueError(live)
    edges = []
    for pos in deals:
        pair = tuple(field(data, deals[0], pos, b"CvDeal::m_e"+side+b"Player", "i")
                     for side in (b"First", b"Second"))
        if not all(0 <= x < 51 for x in pair):
            raise ValueError(pair)
        edges.append(pair)
    rows = []
    tag = data.find(b"CvCity::m_paiNumBonuses", cities[0], cities[1])
    header = data[tag-9:tag-5] + struct.pack("<ii", 2, 902)
    for pos in cities:
        owner = field(data, cities[0], pos, b"CvCity::m_eOwner", "i")
        start = data.find(header, pos, pos+30000)
        if owner not in live or start < 0:
            raise ValueError((owner, start))
        values = struct.unpack_from("<902i", data, start+len(header))
        rows.append((owner,)+values)
    with target.open("w", encoding="ascii") as out:
        print(len(plots), len(rows), 902, len(live), len(edges), file=out)
        print(*live, file=out)
        for row in edges+rows:
            print(*row, file=out)
    print("plots cities players deals units", sizes)
    print("live",live,"cities by player",dict(collections.Counter(row[0] for row in rows)))


def main(path, target):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            data = z.read("Test.CivBeyondSwordSave")
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Expected the original unmodified Sunlight88 Test save from post #28")
    pos = data.index(b"\x00\x00\x01\x00\x78\x9c")
    decoder = zlib.decompressobj()
    with tempfile.TemporaryFile() as raw:
        while pos < len(data):
            length, = struct.unpack_from("<I",data,pos)
            pos += 4
            if not 0 < length <= 65536:
                break
            raw.write(decoder.decompress(data[pos:pos+length]))
            pos += length
        raw.flush()
        with mmap.mmap(raw.fileno(), 0, access=mmap.ACCESS_READ) as buf:
            export(buf, target)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
