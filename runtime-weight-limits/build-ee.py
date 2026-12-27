"""Build the GOG Enhanced Edition ports: python -I build-ee.py [SoC|CoP]..."""

import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "dist"
SCRIPT = "ee_runtime_weight_limits.script"
VERSIONS = {"SoC": "0.2.4", "CoP": "0.2.5"}
TARGETS = {
    "SoC": dict(pe=0x198, timestamp=0x6A4A3BD2, image_size=0x13F4000, checksum=0x123F541,
                actor_vtable=0xC3DA98, wrapper=0, native=0x48, inventory=0x4B8, condition=0xD48,
                condition_actor=0x118, carry=0x94, walk=0x160),
    "CoP": dict(pe=0x190, timestamp=0x6A4A4E5C, image_size=0x14F0000, checksum=0x133A5ED,
                actor_vtable=0xCFCDE8, wrapper=0, native=0x48, inventory=0x528, condition=0xDA0,
                condition_actor=0x168, carry=0x94, walk=0x1E0),
}
COP_ADAPTER = """local runtime_weight_limits = {
    current = function() return ee_runtime_weight_limits.limits() end,
    set = function(value) return ee_runtime_weight_limits.configure(value) end,
    reset = function() return ee_runtime_weight_limits.clear() end,
}

"""
# per game: UI script source, text put before it, patch manifest, README
PATCHES = {
    "SoC": ("weight_limits_ui_soc.script", "", "soc-script-patches.json", "SOC-PATCH.txt"),
    "CoP": ("weight_limits_ui.script", COP_ADAPTER, "cop-script-patches.json", "COP-PATCH.txt"),
}


def patch(archive, label, backend):
    ui, prefix, manifest, readme = PATCHES[label]
    archive.writestr(f"payload/{SCRIPT}", backend)
    archive.writestr("payload/weight_limits_ui.script", prefix + (HERE / ui).read_text(encoding="ascii"))
    archive.write(HERE / "weight_limits_ui.xml", "payload/weight_limits_ui.xml")
    archive.write(HERE / "ee_weight_limits_settings.script", "payload/ee_weight_limits_settings.script")
    archive.write(HERE / manifest, "xray-script-patches.json")
    archive.writestr("README.txt", (HERE / readme).read_text(encoding="ascii").replace("@VERSION@", VERSIONS[label]))


def build(labels=TARGETS):
    source = (HERE / SCRIPT).read_text(encoding="ascii")
    DIST.mkdir(exist_ok=True)
    for label in labels:
        fields = ", ".join(f"{key} = {value:#x}" for key, value in TARGETS[label].items())
        header = f'local BUILD = {{ name = "{label}", {fields} }}\n\n'
        output = DIST / f"Runtime-Weight-Limits-{label}-EE-{VERSIONS[label]}.zip"
        with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
            patch(archive, label, header + source)
        print(output)


if __name__ == "__main__":
    build(sys.argv[1:] or TARGETS)
