"""Generate the render-only fishing-net variants used above reef additions.

Requires PyFFI (as does Tools/NifTools). Pass the original vanilla Nets.nif;
the four later-era models are already in UnpackedArt. Gameplay models and
boat geometry are unchanged. Only net and buoy vertices gain clearance.
"""
from pathlib import Path
import argparse
import time

if not hasattr(time, "clock"):
    time.clock = time.perf_counter  # PyFFI 2.2 supports older Python releases.

from pyffi.formats.nif import NifFormat


def generate(vanilla_nets, root):
    sources = {"Ancient": vanilla_nets}
    for era in ("Medieval", "Renaissance", "Industrial", "Modern"):
        sources[era] = root / ("UnpackedArt/art/structures/improvements/nets/nets_%s.nif" % era.lower())
    output = root / "Assets/Art/Structures/Improvements/Nets"
    output.mkdir(parents=True, exist_ok=True)
    for era, source in sources.items():
        data = NifFormat.Data()
        with source.open("rb") as stream:
            data.read(stream)
        changed = 0
        for node in data.get_global_iterator():
            if isinstance(node, NifFormat.NiTriBasedGeom) and node.name in (b"Editable Poly", b"Buoys"):
                for vertex in node.data.vertices:
                    vertex.z += 16.0
                node.data.update_center_radius()
                if node.skin_instance:
                    node.update_skin_center_radius()
                changed += 1
        assert changed >= 2, (source, changed)
        target = output / ("Nets_Above_Reef_%s.nif" % era)
        with target.open("wb") as stream:
            data.write(stream)
        checked = NifFormat.Data()
        with target.open("rb") as stream:
            checked.read(stream)
        assert len(list(data.get_global_iterator())) == len(list(checked.get_global_iterator()))
        print("Generated %s: %d net/buoy meshes" % (target.name, changed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vanilla_nets", type=Path)
    arguments = parser.parse_args()
    generate(arguments.vanilla_nets, Path(__file__).resolve().parents[1])
