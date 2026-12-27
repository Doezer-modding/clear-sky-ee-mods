"""Builds and checks the initial target-specific Zone Kit FOMODs.
python -I tests/test_zone_kit.py ["SoC game folder" ["CoP game folder"]]"""
import base64
import pathlib
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOC = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                   r'C:\Games\GOG Galaxy\Games\STALKER Shadow of Chornobyl - EE')
COP = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else
                   r'C:\Games\GOG Galaxy\Games\STALKER Call of Prypiat - EE')
DIST = ROOT / 'dist'
VERSION = '0.4.0'
SOC_VERSION = '0.7.3'
SOC_ZIP = DIST / f'Zone Kit - Shadow of Chornobyl EE-{SOC_VERSION}.zip'
COP_ZIP = DIST / f'Zone Kit - Call of Prypiat EE-{VERSION}.zip'


def build(game, folder):
    subprocess.run(['node', str(ROOT / 'build-zone-kit.js'), '--game', game, str(folder)],
                   cwd=ROOT, check=True)


def keep_item(archive):
    script = archive.read(
        'options/keep-weapons-on-death/gamedata/scripts/death_manager.script').decode('latin1')
    return script.split('function keep_item(npc, item)', 1)[1].split('\nend', 1)[0]


def ltx_sections(text):
    sections = {}
    current = None
    for line in text.splitlines():
        if line.lstrip().startswith('['):
            current = line.lstrip()[1:].split(']', 1)[0]
            sections[current] = {}
        elif current and '=' in line and not line.lstrip().startswith(';'):
            key, value = line.split('=', 1)
            sections[current][key.strip()] = value.split(';', 1)[0].strip()
    return sections


build('soc', SOC)
build('cop', COP)

with zipfile.ZipFile(SOC_ZIP) as archive:
    assert archive.testzip() is None
    info = ET.fromstring(archive.read('fomod/info.xml'))
    assert info.findtext('Version') == SOC_VERSION
    plugins = ET.fromstring(archive.read('fomod/ModuleConfig.xml')).findall('.//plugin')
    assert {p.attrib['name'] for p in plugins} == {
        'No Intro Videos', 'Weapons Stay in Inventory on Death', 'Smaller Player Icon',
        'Only Allies on Minimap', 'Move Faster Through Water', 'Real Weapon Names',
        'Job Rewards in Job List', 'Easier Stealth', 'Strong Stealth: Darkness Hides You'}
    groups = ET.fromstring(archive.read('fomod/ModuleConfig.xml')).findall('.//group')
    stealth_group = next(g for g in groups if g.attrib['name'] == 'Stealth')
    assert stealth_group.attrib['type'] == 'SelectAtMostOne'
    assert {p.attrib['name'] for p in stealth_group.findall('.//plugin')} == {
        'Easier Stealth', 'Strong Stealth: Darkness Hides You'}
    assert all(p.find('typeDescriptor/type').attrib['name'] == 'Optional' for p in plugins)
    raw_xml = archive.read(
        'options/no-intro-videos/gamedata/config/ui/ui_movies.xml').decode('latin1')
    xml = ET.fromstring(f'<root>{raw_xml}</root>')
    logo = xml.find('intro_logo')
    story = xml.find('intro_game')
    assert logo is not None and not logo.findall('.//item[@type="video"]')
    assert logo.findtext('.//texture') == r'intro\intro_back'
    assert story is not None and story.findall('.//item[@type="video"]')
    keep = keep_item(archive)
    assert keep.count('npc:transfer_item(item, npc)') == 2
    assert keep.count('item:unload_magazine()') == 2
    spots = archive.read(
        'options/smaller-player-icon/gamedata/config/ui/map_spots.xml').decode('latin1')
    assert '<actor_level_spot x="0" y="0" width="36" height="36" stretch="1"' in spots
    assert '<actor_level_spot_p x="0" y="0" width="36" height="36" stretch="1"' in spots
    relations = archive.read(
        'options/only-allies-on-minimap/gamedata/config/ui/map_spots_relations.xml').decode('latin1')
    assert '<enemy_mini_spot width="0" height="0"' in relations
    assert '<neutral_mini_spot width="0" height="0"' in relations
    assert '<friend_mini_spot width="4" height="4"' in relations
    vanilla_mtl = None
    for name in (SOC / 'resources').glob('resources.db*'):
        mtl = subprocess.run(['node', '-e', (
            "const a=require('./lib/xrdb').openArchive(process.argv[1]);"
            "if(a.has('gamedata/gamemtl.xr'))process.stdout.write(a.read('gamedata/gamemtl.xr').toString('base64'))")
            , str(name)], cwd=ROOT, check=True, capture_output=True, text=True).stdout
        if mtl:
            vanilla_mtl = base64.b64decode(mtl)
            break
    patched_mtl = archive.read('options/faster-water/gamedata/gamemtl.xr')
    diff = [i for i, (a, b) in enumerate(zip(vanilla_mtl, patched_mtl)) if a != b]
    assert len(vanilla_mtl) == len(patched_mtl) and diff and diff[-1] - diff[0] < 4
    assert abs(struct.unpack_from('<f', vanilla_mtl, diff[0])[0] - 0.8) < 1e-6
    assert abs(struct.unpack_from('<f', patched_mtl, diff[0])[0] - 0.92) < 1e-6
    weapons = archive.read(
        'options/real-weapon-names/gamedata/config/text/eng/string_table_enc_weapons.xml').decode('latin1')
    assert '<string id="wpn-ak74">' in weapons and 'AK-74' in weapons
    rus = archive.read(
        'options/real-weapon-names/gamedata/config/text/rus/string_table_enc_weapons.xml').decode('cp1251')
    assert 'АК-74' in rus
    tasks = archive.read(
        'options/job-rewards/gamedata/scripts/task_manager.script').decode('latin1')
    assert tasks.count('zone_kit_reward_text(') == 2
    stealth = ltx_sections(archive.read(
        'options/easier-stealth/gamedata/config/creatures/m_stalker.ltx').decode('latin1'))
    assert stealth['stalker_vision_free']['visibility_threshold'] == '225.0'
    assert stealth['stalker_vision_free']['luminocity_factor'] == '1.0'
    assert stealth['stalker_vision_danger']['visibility_threshold'] == '180.0'
    assert stealth['stalker_vision_danger']['luminocity_factor'] == '1.0'
    assert stealth['stalker_sound_perceive']['npc'] == '0.37'
    assert stealth['stalker']['eye_range'] == '80'
    strong = ltx_sections(archive.read(
        'options/strong-stealth/gamedata/config/creatures/m_stalker.ltx').decode('latin1'))
    assert strong['stalker_vision_free']['luminocity_factor'] == '4.0'
    assert strong['stalker_vision_danger']['luminocity_factor'] == '0.5'
    assert strong['stalker_vision_danger']['visibility_threshold'] == '120.0'
    assert strong['stalker_vision_danger']['max_view_distance'] == '1.0'
    assert strong['stalker_vision_free']['visibility_threshold'] == '225.0'
    assert strong['stalker_sound_perceive']['npc'] == '0.2'
    zombied = ltx_sections(archive.read(
        'options/strong-stealth/gamedata/config/creatures/m_stalker_zombied.ltx').decode('latin1'))
    assert zombied['stalker_zombied_vision_free']['luminocity_factor'] == '4.0'
    assert zombied['stalker_zombied_vision_danger']['luminocity_factor'] == '0.5'
    assert zombied['stalker_zombied_vision_danger']['time_quant'] == '0.005'
    assert not any(n.startswith('options/easier-stealth/') and 'zombied' in n for n in archive.namelist())
    logic = archive.read('options/strong-stealth/gamedata/scripts/xr_logic.script').decode('latin1')
    assert 'npc:relation(db.actor) ~= game_object.enemy and distance_between(npc, db.actor) <= 30' in logic
    assert 'xr_logic.see_actor(self.npc)' in archive.read(
        'options/strong-stealth/gamedata/scripts/xr_meet.script').decode('latin1')
    assert 'xr_logic.see_actor(self.npc)' in archive.read(
        'options/strong-stealth/gamedata/scripts/xr_wounded.script').decode('latin1')
    assert not any(n.startswith('options/easier-stealth/gamedata/scripts/') for n in archive.namelist())

with zipfile.ZipFile(COP_ZIP) as archive:
    assert archive.testzip() is None
    info = ET.fromstring(archive.read('fomod/info.xml'))
    assert info.findtext('Version') == VERSION
    config = ET.fromstring(archive.read('fomod/ModuleConfig.xml'))
    plugins = {p.attrib['name'] for p in config.findall('.//plugin')}
    assert plugins == {'No Intro Videos', 'No Weapon Sway When Strafing', 'Box Loot Fix', 'Only Allies on Map',
                       'Weapons Stay in Inventory on Death', 'Easier Stealth'}
    assert all(p.find('typeDescriptor/type').attrib['name'] == 'Optional' for p in config.findall('.//plugin'))
    tutorials = archive.read(
        'options/no-intro-videos/gamedata/configs/ui/game_tutorials.xml').decode('latin1')
    logo = tutorials.split('<intro_logo>', 1)[1].split('</intro_logo>', 1)[0]
    story = tutorials.split('<intro_game>', 1)[1].split('</intro_game>', 1)[0]
    assert r'intro\intro_gsc' not in logo and r'intro\intro_back' in logo
    assert 'console_only="1"' in logo
    assert r'intro\cop_intro_movie' in story
    squads = archive.read(
        'options/only-allies-on-map/gamedata/scripts/sim_squad_scripted.script').decode('latin1')
    assert 'alife_presentation_squad_neutral' not in squads
    assert 'spot = "alife_presentation_squad_friend"' in squads
    for path in (
        'options/no-weapon-sway/gamedata/anims/camera_effects/actor_move/strafe_left.anm',
        'options/no-weapon-sway/gamedata/anims/camera_effects/actor_move/strafe_right.anm'
    ):
        assert len(archive.read(path)) == 323
    ltx = archive.read(
        'options/box-loot-fix/gamedata/configs/misc/ph_box_items_by_communities.ltx'
    ).decode('latin1')
    sections = {name.split(':', 1)[0]: keys for name, keys in ltx_sections(ltx).items()}
    assert sections['small_box_generic']['ammo_pkm_100'] == '0.05'
    assert sections['small_box_nato']['ammo_pkm_100'] == '0'
    assert sections['small_box_science']['medkit_army'] == '0'
    keep = keep_item(archive)
    weapon = keep.split('set_weapon_drop_condition(item)', 1)[1].split('\n\treturn', 1)[0]
    assert 'ipairs({2, 3})' in weapon and 'npc:transfer_item(item, npc)' in weapon
    assert keep.count('transfer_item') == 1
    stealth = ltx_sections(archive.read(
        'options/easier-stealth/gamedata/configs/creatures/m_stalker.ltx').decode('latin1'))
    assert stealth['stalker_vision_free']['visibility_threshold'] == '120.0'
    assert stealth['stalker_vision_free']['max_view_distance'] == '0.6'
    assert stealth['stalker_vision_free']['transparency_threshold'] == '0.7'
    assert stealth['stalker_vision_danger']['visibility_threshold'] == '60.0'
    assert stealth['stalker_vision_danger']['max_view_distance'] == '0.8'
    assert stealth['stalker_vision_danger']['luminocity_factor'] == '1.0'
    assert stealth['stalker_sound_perceive']['npc'] == '0.37'
    assert stealth['stalker_sound_perceive']['weapon'] == '2'
    assert stealth['stalker']['eye_range'] == '100'

assert SOC_ZIP.with_suffix('.fomod').read_bytes() == SOC_ZIP.read_bytes()
assert COP_ZIP.with_suffix('.fomod').read_bytes() == COP_ZIP.read_bytes()
print('Zone Kit package checks passed.')
