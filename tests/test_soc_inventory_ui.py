"""Check the built SoC EE inventory ZIP against the original game's archive."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
import zipfile


ROOT = Path(__file__).resolve().parents[1]
GAME = Path(r"C:\Games\GOG Galaxy\Games\STALKER Shadow of Chornobyl - EE")
OUT = ROOT / "soc-inventory-ui" / "CoP-Inspired-Inventory-SOC-EE.zip"
UI = "gamedata/config/ui/"
TEXTURES = "gamedata/textures/"
LAYOUTS = ("inventory_new.xml", "inventory_new_16.xml", "inventory_new_c_16.xml")
BACK = "ui\\soc_cop_inventory_back"
CLEAR = "ui\\soc_cop_inventory_clear"


def bounds(node):
    return tuple(int(node.attrib[key]) for key in ("x", "y", "width", "height"))


def contains(outer, inner):
    x, y, w, h = outer
    ix, iy, iw, ih = inner
    return x <= ix and y <= iy and ix + iw <= x + w and iy + ih <= y + h


def overlaps(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


class InventoryUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(OUT) as archive:
            cls.files = {n.filename: archive.read(n) for n in archive.infolist() if not n.is_dir()}
            cls.zip_names = [n.filename for n in archive.infolist() if not n.is_dir()]
        originals = subprocess.check_output(
            ["node", "-e", """
const { openArchive } = require('./lib/xrdb')
const [game, ...files] = process.argv.slice(1)
const archive = openArchive(require('node:path').join(game, 'resources', 'configs.db'))
try {
  console.log(JSON.stringify(files.map(file => archive.read(file).toString('latin1'))))
} finally {
  archive.close()
}
""", "--", str(GAME), *(UI + name for name in LAYOUTS)],
            cwd=ROOT,
        )
        cls.layouts = {
            name: (ET.fromstring(before), ET.fromstring(cls.files[UI + name]))
            for name, before in zip(LAYOUTS, json.loads(originals))
        }

    def test_package_contains_only_inventory_layouts_and_private_art(self):
        self.assertCountEqual(self.zip_names, [
            *(UI + name for name in LAYOUTS),
            *(TEXTURES + name.replace("\\", "/") + ".dds" for name in (BACK, CLEAR)),
        ])
        for name, size in ((BACK, 1024), (CLEAR, 4)):
            data = self.files[TEXTURES + name.replace("\\", "/") + ".dds"]
            self.assertEqual(data[:4], b"DDS ")
            self.assertEqual(struct.unpack_from("<4I", data, 4), (124, 0x100F, size, size))
            self.assertEqual(len(data), 128 + size * size * 4)
            if name == CLEAR:
                self.assertFalse(any(data[128:]))
            else:
                self.assertGreater(len(set(data[128:])), 4)
                self.assertEqual(set(data[131::4]), {255})

    def test_native_widgets_actions_and_grid_parameters_are_kept(self):
        def behavior(root):
            for widget in root.iter():
                if widget.tag == "wnd_selector_info":
                    yield widget.tag, widget.get("wnd")
                    continue
                attrs = {k: v for k, v in widget.attrib.items() if k not in {"x", "y", "width", "height", "stretch"}}
                text = (widget.text or "").strip()
                if widget.tag == "texture" and text in {"ui_inventory_main", "ui_slots_belt", "ui_quickslots_belt", BACK, CLEAR}:
                    text = "inventory backdrop"
                yield widget.tag, len(widget), attrs, text

        for name, (original, changed) in self.layouts.items():
            with self.subTest(layout=name):
                self.assertEqual(list(behavior(original)), list(behavior(changed)))
                for node in changed.findall(".//wnd_selector_info"):
                    targets = {entry.get("wnd") for entry in changed.findall(".//wnd_selector_info")}
                    self.assertTrue(all(v in targets for k, v in node.attrib.items() if k != "wnd"))

    def test_interactive_areas_fit_and_do_not_overlap(self):
        for name, (_, root) in self.layouts.items():
            with self.subTest(layout=name):
                background = bounds(root.find("back"))
                self.assertEqual(root.findtext("back/texture"), BACK)
                bag = bounds(root.find("bag_static"))
                bx, by, bw, bh = bounds(root.find("dragdrop_bag"))
                bag_grid = (bag[0] + bx, bag[1] + by, bw, bh)
                self.assertTrue(contains(bag, bag_grid))
                self.assertGreater(bag[0], 680)
                item = bounds(root.find("descr_static"))
                self.assertLess(item[0] + item[2], 360)
                modes = root.findall("quickslots_enabled") + root.findall("quickslots_disabled")
                for mode in modes or [root]:
                    gear = [bounds(mode.find(f"dragdrop_{slot}")) for slot in ("pistol", "automatic")]
                    gear.append(bounds(root.find("dragdrop_outfit")))
                    self.assertTrue(all(360 < x and x + width < 682 for x, _, width, _ in gear))
                    belt = bounds(mode.find("dragdrop_belt"))
                    regions = [bag_grid, item, belt, *gear, bounds(root.find("outfit_info"))]
                    if mode.tag == "quickslots_enabled":
                        quick = bounds(root.find("dragdrop_quickslots"))
                        self.assertEqual(root.findtext("belt_quickslots/texture"), CLEAR)
                        self.assertGreaterEqual(bounds(root.find("quick_slot1_text"))[1], quick[1] + quick[3])
                        regions.append(quick)
                    for index, region in enumerate(regions):
                        self.assertTrue(contains(background, region), region)
                        self.assertFalse(any(overlaps(region, other) for other in regions[index + 1:]), region)


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        GAME = Path(sys.argv.pop(1))
    unittest.main()
