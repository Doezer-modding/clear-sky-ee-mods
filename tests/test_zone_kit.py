"""Builds and checks the initial target-specific Zone Kit FOMODs.
python -I tests/test_zone_kit.py ["SoC game folder" ["CoP game folder"]]"""
import pathlib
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
SOC_ZIP = DIST / f'Zone Kit - Shadow of Chornobyl EE-{VERSION}.zip'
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
    assert info.findtext('Version') == VERSION
    plugins = ET.fromstring(archive.read('fomod/ModuleConfig.xml')).findall('.//plugin')
    assert {p.attrib['name'] for p in plugins} == {'No Intro Videos', 'Weapons Stay in Inventory on Death'}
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
