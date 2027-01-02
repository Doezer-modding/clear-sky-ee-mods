"""Regression checks for the Clear Sky EE Fix Pack Core fixes.

Run: python -I tests/test_fix_pack_core.py "C:\\path\\to\\STALKER Clear Sky - EE"
"""

import json
import pathlib
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile


ROOT = pathlib.Path(__file__).resolve().parent.parent
GAME = pathlib.Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else r"C:\Games\GOG Galaxy\Games\STALKER Clear Sky - EE"
)
CORE = ROOT / "fix-pack" / "pieces" / "Core fixes.zip"
FOMOD = ROOT / "fix-pack" / "Clear Sky EE Fix Pack.zip"


def read_node_archive(names):
    script = """
const {openArchive} = require(process.argv[1])
const archive = openArchive(process.argv[2])
const out = {}
for (const name of process.argv.slice(3)) {
  if (!archive.has(name)) throw new Error('missing ' + name)
  out[name] = archive.read(name).toString('base64')
}
console.log(JSON.stringify(out))
"""
    result = subprocess.run(
        ["node", "-e", script, str(ROOT / "lib" / "xrdb.js"),
         str(GAME / "resources" / "configs.db"), *names],
        check=True,
        capture_output=True,
        text=True,
    )
    import base64
    return {
        name: base64.b64decode(data).decode("latin1")
        for name, data in json.loads(result.stdout).items()
    }


with zipfile.ZipFile(CORE) as archive:
    assert archive.testzip() is None
    files = {
        name: archive.read(name).decode("latin1")
        for name in archive.namelist()
        if not name.endswith("/")
    }

required = {
    "gamedata/configs/scripts/limansk/lim_electro_fence_switcher.ltx",
    "gamedata/configs/scripts/military/mil_radio_button.ltx",
    "gamedata/configs/scripts/military/mil_quest_line.ltx",
    "gamedata/configs/misc/tm_agroprom.ltx",
    "gamedata/configs/gameplay/dialogs_escape.xml",
    "gamedata/configs/misc/squad_descr_agroprom.ltx",
    "gamedata/configs/scripts/limansk/lim_quest_line.ltx",
    "gamedata/configs/gameplay/dialogs_darkvalley.xml",
    "gamedata/scripts/dialogs_darkvalley.script",
    "gamedata/configs/misc/tm_sim.ltx",
    "gamedata/scripts/sim_combat.script",
    "gamedata/scripts/sr_robbery.script",
    "gamedata/scripts/dialogs.script",
    "gamedata/scripts/treasure_manager.script",
}
assert required <= files.keys()

# Save/load lever state survives a persisted switch state (f30e096).
assert "[ph_button@off]\nanim = off\non_info = {!black_screen} ph_idle@nil" in files[
    "gamedata/configs/scripts/limansk/lim_electro_fence_switcher.ltx"
]
radio = files["gamedata/configs/scripts/military/mil_radio_button.ltx"]
assert "[sr_idle@end]\non_info = {=black_screen} ph_button@off" in radio
assert "[ph_button@off]\nanim_blend = true" in radio

# Storyline/task fixes: Hog, Orest, Hound, SOS, Limansk, Yar.
military = files["gamedata/configs/scripts/military/mil_quest_line.ltx"]
assert "[sr_idle@after_freedom_talk]" in military
assert "is_squad_enemy_to_actor(mil_killer_invaders)" in military
tasks = files["gamedata/configs/misc/tm_agroprom.ltx"]
for info in (
    "agr_smart_terrain_6_4_simulation_task_complete",
    "agr_smart_terrain_2_3_simulation_task_complete",
    "agr_smart_terrain_4_2_simulation_task_complete",
):
    assert f"on_reversed = %+{info}%" in tasks
assert "agr_smart_terrain_3_2_simulation_task_complete" not in tasks
hound = files["gamedata/configs/gameplay/dialogs_escape.xml"]
assert "<next>11</next>" in hound
assert "<dont_has_info>esc_wolf_novice_3</dont_has_info>" in hound
assert "<has_info>esc_wolf_novice_3</has_info>" in hound
assert "relationship = friend" in files[
    "gamedata/configs/misc/squad_descr_agroprom.ltx"
]
limansk = files["gamedata/configs/scripts/limansk/lim_quest_line.ltx"]
assert "{+lim_electro_fence_off} sr_idle@nil" in limansk
assert "on_info3 = {-lim_final_actor_find_transformer =actor_in_zone(" in limansk
yar = files["gamedata/configs/gameplay/dialogs_darkvalley.xml"]
assert "dialogs_darkvalley.has_pda_bloodsucker" in yar
assert "dialogs_darkvalley.hasnt_pda_bloodsucker" in yar
assert "function has_pda_bloodsucker()" in files[
    "gamedata/scripts/dialogs_darkvalley.script"
]

# Faction variants outrank generic tasks (a956833); resource/path tasks differ
# from ordinary eliminate tasks (26c380f).
sim_tasks = files["gamedata/configs/misc/tm_sim.ltx"]
expected_priorities = {
    "sim_take_reward_bandit": "2",
    "sim_defend_smart": "5",
    "sim_defend_smart_csky": "6",
    "sim_capture_smart": "2",
    "sim_capture_smart_csky": "3",
    "sim_eliminate_smart": "0",
    "sim_eliminate_smart_csky": "1",
}
for section, priority in expected_priorities.items():
    match = sim_tasks.split("[" + section, 1)[1].split("[", 1)[0]
    assert f"prior = {priority}" in match
assert (
    "target_cond = {!target_resource_smart !target_path_smart} true, false"
    in sim_tasks
)

# Script fixes (47d7bd7, 45c4ec9, 5dfd3ab, SRP stash accounting).
combat = files["gamedata/scripts/sim_combat.script"]
assert (
    'id ~= "esc_smart_terrain_5_9_military_2_squad"'
    in combat
)
robbery = files["gamedata/scripts/sr_robbery.script"]
assert robbery.count("npc_storage.robbery_zone_id = nil") == 2
dialogs = files["gamedata/scripts/dialogs.script"]
assert "local npc = who_is_npc(first_speaker, second_speaker)" in dialogs
assert "xr_wounded.unlock_medkit(npc)" in dialogs
assert (
    "who_is_npc(first_speaker, second_speaker):set_relation("
    "game_object.friend, db.actor)" in dialogs
)
treasure = files["gamedata/scripts/treasure_manager.script"]
assert "local found = false" in treasure
assert "if found == false then\n\t\treturn\n\tend" in treasure

# The package preserves existing Core-composition work and the no-format-change
# treasure save payload.
assert "actor_help" in files["gamedata/scripts/task_objects.script"]
assert "thread:w_bool(v.active==true)" in treasure
assert "thread:w_bool(v.treasure_cost == -1)" in treasure

ET.fromstring(files["gamedata/configs/gameplay/dialogs_escape.xml"])
ET.fromstring(files["gamedata/configs/gameplay/dialogs_darkvalley.xml"])

# The rebuilt installer must carry every byte from the piece, and its displayed
# Core description must advertise the newly composed fixes.
with zipfile.ZipFile(FOMOD) as installer:
    assert installer.testzip() is None
    for name in files:
        assert installer.read("options/Core fixes/" + name) == files[name].encode("latin1")
    module = ET.fromstring(installer.read("fomod/ModuleConfig.xml"))
    core_description = next(
        plugin.findtext("description")
        for plugin in module.findall(".//plugin")
        if plugin.attrib["name"] == "Core fixes"
    )
    assert "stranded Cordon/Agroprom/Limansk/Army Warehouses task transitions" in core_description
    assert "random faction rewards" in core_description

# Compare every newly introduced or modified file with the installed EE DB so a
# future package accidentally replacing a file with SRP's full tree is caught.
vanilla = read_node_archive(sorted(required))
for name in required:
    assert files[name] != vanilla[name], name

scripts = [name for name in required if name.endswith(".script")]
with tempfile.TemporaryDirectory() as tmp:
    extracted = []
    for name in scripts:
        path = pathlib.Path(tmp) / pathlib.Path(name).name
        path.write_bytes(files[name].encode("latin1"))
        extracted.append(str(path))
    subprocess.run(
        [sys.executable, "-I", str(ROOT / "tools" / "luacheck.py"), str(GAME), *extracted],
        check=True,
    )

print(f"Core fixes package checks passed ({len(required)} files).")
