# CoP-inspired inventory for Shadow of Chornobyl EE

A standalone layout and reskin for the native SoC EE inventory. It moves the
backpack and money to the right, groups weapons and armour in the centre, and
puts the artefact belt, existing quick slots and item details on the left.
The art is original; the build uses no Call of Prypiat files.

The mod supplies 4:3, 16:9 and 16:9 controller layouts. It does not add quick
slots to the base 4:3 layout, change equipment capacity, or replace the trade,
loot or upgrade interfaces. Item placement, equipment and inventory actions
remain native. The layout uses SoC's inventory, not CoP's actor menu.

## Build and check locally

From the repository root:

```powershell
node build-soc-inventory-ui.js
python -I tests\test_soc_inventory_ui.py
```

For a non-default install, pass the SoC EE game directory to both commands.
The builder reads `resources\configs.db` and writes
`dist\CoP-Inspired-Inventory-SOC-EE-1.0.0.zip`. It does not write to the game.
The tests check the release archive in `soc-inventory-ui\`. When preparing an
update, replace that archive with the newly built ZIP before running the tests.

## Install and remove

Install the ZIP as a standalone mod in Vortex. It replaces the three
`gamedata\config\ui\inventory_new*.xml` layouts and adds two uniquely named
textures. Use only one mod that replaces those layouts, or make a compatibility
patch. Disable the mod and redeploy to remove it. For a manual install, first
back up any existing loose replacements for those three files; restore those
backups and remove only the added files when uninstalling.

## In-game acceptance checks

- Compare at 4:3 and 16:9 with mouse and keyboard, and 16:9 with a controller.
  Check header/money/weight text, item descriptions, character stats, buttons
  and controller focus. Try a long localized label to check clipping.
- Equip and remove a pistol, long gun, outfit and artefact; scroll a crowded
  backpack, split a stack, use the context menu, and test the quick-slot row
  both enabled and disabled where it exists.
- Open trade, loot a body and search a container to confirm those screens are
  unchanged. No runtime or Vortex validation is implied by the offline tests.
