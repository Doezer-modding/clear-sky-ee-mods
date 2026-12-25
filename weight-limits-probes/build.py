from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
TARGETS = {
    "soc": ("SoC", "C737C57AC480B321D8732F05B8A007AFB8D6CCE4A514E3DEE3A7A3D480C2A8E6"),
    "cop": ("CoP", "EFDBBED8D6AE769D2410DAA4087858E3BB0B80A2EFF49A05C673EB507534C9D9"),
}


def build():
    source = (HERE / "ee_weight_probe.script").read_text(encoding="ascii")
    dist = HERE.parent / "dist"
    dist.mkdir(exist_ok=True)
    for key, (label, digest) in TARGETS.items():
        zip_path = dist / f"{label}-EE-Weight-Probe.zip"
        header = f'local TARGET = "{label}"\nlocal EXPECTED_SHA256 = "{digest}"\n\n'
        with ZipFile(zip_path, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr(f"gamedata/scripts/{key}_ee_weight_probe.script", header + source)
        print(zip_path)


if __name__ == "__main__":
    build()
