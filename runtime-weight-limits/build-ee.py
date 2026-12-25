"""Build standalone GOG Enhanced Edition console ports."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "dist"
ENTRY = "gamedata/scripts/ee_runtime_weight_limits.script"
TARGETS = {
    "SoC": dict(pe=0x198, timestamp=0x6A4A3BD2, image_size=0x13F4000, checksum=0x123F541,
                actor_vtable=0xC3DA98, wrapper=0, native=0x48, inventory=0x4B8, condition=0xD48,
                condition_actor=0x118, carry=0x94, walk=0x160),
    "CoP": dict(pe=0x190, timestamp=0x6A4A4E5C, image_size=0x14F0000, checksum=0x133A5ED,
                actor_vtable=0xCFCDE8, wrapper=0, native=0x48, inventory=0x528, condition=0xDA0,
                condition_actor=0x168, carry=0x94, walk=0x1E0),
}


def build():
    source = (HERE / "ee_runtime_weight_limits.script").read_text(encoding="ascii")
    DIST.mkdir(exist_ok=True)
    for label, layout in TARGETS.items():
        fields = ", ".join(f"{key} = {value:#x}" for key, value in layout.items())
        header = f'local BUILD = {{ name = "{label}", {fields} }}\n\n'
        output = DIST / f"Runtime-Weight-Limits-{label}-EE-0.1.0.zip"
        with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr(ENTRY, header + source)
        print(output)


if __name__ == "__main__":
    build()
