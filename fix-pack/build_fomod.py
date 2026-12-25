import shutil
"""Builds "Clear Sky EE Fix Pack.zip", one FOMOD installer, from the separate zips beside this file.
Run: python build_fomod.py   (needs node, the game, and the extension's lib folder)"""
import json, os, re, subprocess, zipfile
from xml.sax.saxutils import escape, quoteattr

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, '..', '..', '..', 'extensions', 'csee_vortex_extension', 'stalker-clear-sky-ee', 'lib')
CONFIGS = r'C:\Games\GOG Galaxy\Games\STALKER Clear Sky - EE\resources\configs.db'
VERSION = '1.3.0'
OUT = os.path.join(HERE, 'Clear Sky EE Fix Pack.zip')  # committed: the publish workflow uploads it


def files(zip_name):
    if zip_name.startswith('mods/'):  # a standalone mod of this repository: take its built files
        root = os.path.join(HERE, '..', zip_name)
        out = {os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/'): open(os.path.join(d, f), 'rb').read()
               for d, _, fs in os.walk(root) for f in fs}
        assert out, zip_name
        return out
    with zipfile.ZipFile(os.path.join(HERE, 'pieces', zip_name)) as z:
        out = {n: z.read(n) for n in z.namelist() if not n.endswith('/')}
    if zip_name == 'Alternative ballistics.zip':
        # comment out the canned death animations so bodies fall as ragdolls
        name = 'gamedata/configs/creatures/m_stalker.ltx'
        out[name], n = re.subn(rb'(?m)^(kill_\w+)', rb';\1', out[name])
        assert n == 6, n
    return out


# Two options that change the same settings file get a pre-merged copy: node applies both
# to the game's own file, the second winning where they set the same value
MERGE = r'''
const [lib, db] = process.argv.slice(1), ltx = require(lib + '/ltx'), {openArchive} = require(lib + '/xrdb')
const A = openArchive(db), out = {}
for (const [name, a, b] of JSON.parse(require('fs').readFileSync(0, 'utf8'))) {
  const game = A.read(name.toLowerCase()).toString('latin1')
  const [x, y] = [a, b].map(t => Buffer.from(t, 'base64').toString('latin1'))
  const merged = ltx.mergeInto(x, game, y)  // start from the first file, so lines it comments out stay out
  for (const [key, s] of ltx.diff(game, y).changes)
    if (!ltx.same(ltx.parse(merged).get(key)?.value ?? null, s.value)) throw new Error('lost ' + key + ' in ' + name)
  const clash = ltx.conflicts(game, [{name: 'a', text: x}, {name: 'b', text: y}]).map(c => c.key)
  for (const [key, s] of ltx.diff(game, x).changes)
    if (!clash.includes(key) && !ltx.same(ltx.parse(merged).get(key)?.value ?? null, s.value)) throw new Error('lost ' + key + ' in ' + name)
  out[name] = {data: Buffer.from(merged, 'latin1').toString('base64'), clash}
}
console.log(JSON.stringify(out))
'''


def merge(*zip_names):
    """Merges the files that the options share, one option after the other (the last wins)"""
    import base64
    contents = [files(z) for z in zip_names]
    shared = {n for i, a in enumerate(contents) for b in contents[:i] for n in a.keys() & b.keys() if a[n] != b[n]}
    acc = dict(contents[0])
    for second, b in zip(zip_names[1:], contents[1:]):
        jobs = [[n, base64.b64encode(acc[n]).decode(), base64.b64encode(b[n]).decode()]
                for n in sorted(acc.keys() & b.keys()) if acc[n] != b[n]]
        r = subprocess.run(['node', '-e', MERGE, LIB, CONFIGS], input=json.dumps(jobs),
                           capture_output=True, text=True, check=True)
        for n in b.keys() - acc.keys():
            acc[n] = b[n]
        for name, m in json.loads(r.stdout).items():
            if m['clash']:
                print(f'{name}: {second} wins for {m["clash"]}')
            acc[name] = base64.b64decode(m['data'])
    return {n: acc[n] for n in sorted(shared)}


def opt(name, text, zip_name=None, flag=None, default=False, priority=0):
    return dict(name=name, text=text, zip=zip_name, flag=flag, default=default, priority=priority)


STEPS = [
    ('Fixes', [('Fixes', 'SelectAny', [
        opt('Core fixes', 'Fixes original game bugs and rare crashes. Crashes: remark behaviour, a mutant dying with no known killer, backpack, relations, corpse removal, camp and squad checks, NPCs set up before the player, NPCs leaving mid-dialogue, a full smart terrain, the Garbage basement mugging. Bugs: NPCs ignoring the RG-6 grenade launcher, the electronic stabilizer taking 2 rounds off the SPAS-12 and Maverick 88, forgotten faction capture tasks (they now fail if the squad leader dies), the mechanic upgrade task not cancelling after a load, the Red Forest compass task completing at once, a task credited for attacking the faction that gave it, Wolf and Wild Napr dying offline, mutant aggression, market squads, patrol voices, mercenaries sounding like loners (voice lines). Changes spawn, NPC and task logic and touches every NPC that spawns: untested mid-save; start a new game to be safe, and untick it if people stand idle or the game crashes on load.', 'Core fixes.zip', 'core', default=True),
        opt('Offline squad fight damage fix', 'Fixes offline squad fights sometimes dealing zero damage. Slightly changes how fast the offline faction war moves. Changes the pace of the game; untested mid-save.', 'Offline squad fight damage fix.zip', 'offline'),
        opt('Agroprom base attack fix', 'At the Agroprom stalker base (trader Thrush, mechanic Aydar) and the Duty base (barman Kolobok), they now keep their hands up once enemies take the base, instead of going back to normal. Changes NPC behaviour files: untested mid-save; start a new game to be safe.', 'Base attack fix.zip', default=True),
        opt('Box loot fix', 'PKM ammo can drop from boxes; science boxes stop giving army medkits. Safe: only affects boxes you have not opened yet.', 'Box loot fix.zip', default=True),
        opt('Garbage crow shooting record fix', 'In the crow shooting game run by Flayer at the Garbage bandit base, the record no longer rises by itself, so it can be beaten. Safe: can be added or removed mid-game.', 'crow record fix.zip', default=True),
        opt('Quest titles fix', 'Fetch quests keep their own names. Includes the crash fix for the same file. Safe: only changes displayed titles.', 'quest titles fix.zip', default=True, priority=1),
        opt('Red Forest autosave', 'Saves once as before_red_forest when you first arrive. Safe: adds one extra save file.', 'Red Forest autosave.zip', 'redforest', default=True),
        opt('Drag mutant corpses (experimental)', 'Flesh, boar, snork and tushkano. Experimental: the models may not support it and may glitch. Safe to remove mid-game.', 'drag mutant corpses.zip', 'drag')])]),
    ('World', [
        ('Emissions', 'SelectExactlyOne', [
            opt('Emissions unchanged', 'As your game has them. No change.', flag='emissions-unchanged', default=True),
            opt('Less frequent emissions', 'The chance no longer climbs after each miss. Makes the game easier. Safe: can be changed any time.', 'Less frequent emissions.zip'),
            opt('No emissions', 'No random emissions; story ones should still happen. Makes the game easier. Safe: can be changed any time.', 'No emissions.zip')]),
        ('Squads on the PDA map', 'SelectExactlyOne', [
            opt('Markers unchanged', 'All squads shown. No change.', flag='markers-unchanged', default=True),
            opt('No enemy map markers', 'Hides enemies and mutants; friends and neutrals stay. Makes the game harder. Safe: display only; can be changed any time.', 'No enemy map markers.zip', priority=1),
            opt('Only allies on map', 'Shows friendly squads only. Makes the game harder. Safe: display only; can be changed any time.', 'Only allies on map.zip', priority=1)]),
        ('Other', 'SelectAny', [
            opt('Easier stealth', 'Enemies are slower to spot you, see less far and through less cover, more so in the dark, and hear footsteps less. Changes difficulty. Safe: can be added or removed mid-game.', 'Easier stealth.zip', 'stealth'),
            opt('Weaker machine gun nests', 'Mounted guns are less deadly. Changes difficulty. Safe: can be added or removed mid-game.', 'Weaker machine gun nests.zip'),
            opt('Less grenade spam', 'Characters drop grenades less often. Changes difficulty slightly; only affects characters spawned afterwards.', 'Less grenade spam.zip', 'grenades'),
            opt('Move faster through water', 'Water slows you down less. Changes gameplay slightly. Safe to add or remove; replaces a game binary (gamemtl.xr), so it clashes with other mods that change it.', 'Move faster through water.zip'),
            opt('Prefilled stashes', 'Stashes hold loot before they are marked. Changes saved stash data: back up saves and do not remove it mid-save.', 'Prefilled stashes.zip'),
            opt('Weapons stay in inventory on death', 'Dead characters keep their weapon instead of dropping it. Not 100% reliable; arms may look odd on corpses. Safe to remove mid-game.', 'No weapon dropping on death.zip')])]),
    ('Weapons', [('Weapons', 'SelectAny', [
        opt('Alternative ballistics', 'New damage and ammunition values in 64 files. Changes balance and difficulty. Back up saves; a new game gives the intended result.', 'Alternative ballistics.zip', 'ballistics'),
        opt('Restored pistol ironsights', 'Aim down pistol sights again. Safe: can be added or removed mid-game; may clash with other ironsight mods.', 'Restored pistol ironsights.zip', 'pistols'),
        opt('No weapon sway when strafing', 'Steadier view when walking sideways. Safe: can be added or removed mid-game.', 'No weapon sway when strafing.zip'),
        opt('Real weapon names', 'English and Russian only. Safe: text only.', 'Real weapon names.zip')])]),
    ('Interface', [('Interface', 'SelectAny', [
        opt('Smaller player icon', 'A smaller arrow for you on the PDA map. Safe: interface only.', 'Smaller player icon.zip'),
        opt('Smaller crosshair', 'A smaller crosshair. Safe: can be added or removed mid-game.', 'Smaller crosshair.zip', 'crosshair'),
        opt('Smaller inventory icons', 'More room in the inventory. Safe: interface only.', 'Smaller inventory icons.zip'),
        opt('No enemy minimap markers', 'Hides enemy dots on the minimap. Makes the game harder. Safe: interface only.', 'No enemy minimap markers.zip'),
        opt('No intro videos', 'Skips the logos at start. Safe: can be added or removed any time.', 'No intro videos.zip', 'nointro')]),
        ('Last Save button', 'SelectExactlyOne', [
            opt('Last Save button: none', 'The main menu is unchanged. No change.', default=True),
            opt('Last Save button: standard', 'Shows "Last save" at the top of the main menu from startup; Enter on the main page loads your newest save. Replaces the main menu script and layout files. Safe: menu only, but it clashes with other main menu mods.', 'Last save button.zip'),
            opt('Last Save button: Centered UI patch', 'Same, for players of ClearSky Enhanced Centered UI. Install that mod first and let this one load after it. Safe: menu only.', 'Last save button - Centered UI patch.zip')])]),
    ('Extras', [('Extras', 'SelectAny', [
        opt('Faster Crouching', 'Crouch movement speed 0.30 -> 0.60 (the game has 0.30). Changes gameplay slightly. Safe: can be added or removed mid-game.', 'Faster Crouching.zip', 'crouch'),
        opt('Faster Pistol Draw', 'Switch from your main weapon to your pistol three times faster. Safe: can be added or removed mid-game.', 'mods/Faster-Pistol-Draw'),
        opt('Faster Bolt Throw', 'The bolt is thrown four times faster. Safe: can be added or removed mid-game.', 'mods/Faster-Bolt-Throw'),
        opt('Forgiving Falls', 'Take less fall damage from small and medium drops; big falls stay dangerous. Changes gameplay slightly. Safe: can be added or removed mid-game.', 'mods/Forgiving-Falls', 'falls'),
        opt('Sleeping bag', 'Sleep anywhere from your inventory. ADDS A NEW ITEM TO YOUR SAVE: once you have played with it, keep it installed. You get the bag as soon as you load.', 'Sleeping bag.zip', 'bag'),
        opt('Unload All Weapons', 'An inventory button and the U key unload every weapon you have not equipped. Safe: can be added or removed mid-game; clashes with mods that change actor_menu.script.', 'mods/Unload-All-Weapons'),
        opt('Teleport', 'F7 opens a map of the area with its camps named: click to move there, or pick another area you have visited. Safe: can be added or removed mid-game; clashes with mods that change level_weathers.script.', 'mods/Teleport'),
        opt('Camp names on the PDA map', 'A marker for every named camp; point at it to read the name. Safe: can be added or removed mid-game; clashes with mods that change smart_terrain.script.', 'mods/Camp-Names')])]),
]

# ready-made files for two options that change the same file and cannot be merged by setting
PREBUILT = [
    (('core', 'grenades'), 'voices with less grenade spam.zip'),
    (('core', 'offline'), '1.1.5 fixes with offline squad fight fix.zip'),
    (('drag', 'crosshair'), 'drag corpses with smaller crosshair.zip'),
]

# (flags that must all be on, options in order: later wins). A combo with more flags installs
# with a higher priority, over the smaller combos it contains
COMBOS = [
    (('ballistics', 'pistols'), 'Alternative ballistics.zip', 'Restored pistol ironsights.zip'),
    (('ballistics', 'stealth'), 'Alternative ballistics.zip', 'Easier stealth.zip'),
    (('ballistics', 'crouch'), 'Alternative ballistics.zip', 'Faster Crouching.zip'),
    (('ballistics', 'falls'), 'Alternative ballistics.zip', 'mods/Forgiving-Falls'),
    (('crouch', 'falls'), 'Faster Crouching.zip', 'mods/Forgiving-Falls'),
    (('ballistics', 'crouch', 'falls'), 'Alternative ballistics.zip', 'Faster Crouching.zip', 'mods/Forgiving-Falls'),
]


def both_with_sleeping_bag():
    """The sleeping bag shares one file with each of two options: (flag, its option's file) -> file with both"""
    bag = files('Sleeping bag.zip')
    script, movies = 'gamedata/scripts/bind_stalker.script', 'gamedata/configs/ui/ui_movies.xml'
    autosave = files('Red Forest autosave.zip')[script]
    block = re.search(rb'\t-- SRP issue 131:.*?\n\tend\r?\n\r?\n', autosave, re.S)[0]
    marker = b'\t-- SRP sleeping bag'
    assert bag[script].count(marker) == 1
    sleep = re.search(rb'[ \t]*<atmdream>.*?</atmdream>', bag[movies], re.S)[0]
    no_intro = files('No intro videos.zip')[movies]
    assert no_intro.count(b'</intro_logo>') == 1
    return [('redforest', {script: bag[script].replace(marker, block + marker)}),
            ('nointro', {movies: no_intro.replace(b'</intro_logo>', b'</intro_logo>\r\n\r\n' + sleep)})]


def build():
    archive = {}

    def folder(source, content, priority):
        for n, data in content.items():
            assert n.startswith('gamedata/'), n
            archive[f'{source}/{n}'] = data
        return f'<files><folder source={quoteattr(source + "/gamedata")} destination="gamedata" priority="{priority}"/></files>'

    steps = ''
    for step, groups in STEPS:
        xml = ''
        for group, kind, options in groups:
            plugins = ''
            for o in options:
                body = folder('options/' + o['name'].replace(':', ''), files(o['zip']), o['priority']) if o['zip'] else ''
                if o['flag']:
                    body += f'<conditionFlags><flag name="{o["flag"]}">on</flag></conditionFlags>'
                plugins += (f'<plugin name={quoteattr(o["name"])}><description>{escape(o["text"])}</description>{body}'
                            f'<typeDescriptor><type name="{"Recommended" if o["default"] else "Optional"}"/></typeDescriptor></plugin>')
            xml += f'<group name={quoteattr(group)} type="{kind}"><plugins order="Explicit">{plugins}</plugins></group>'
        steps += f'<installStep name={quoteattr(step)}><optionalFileGroups order="Explicit">{xml}</optionalFileGroups></installStep>'

    patterns = ''
    for flags, *zips in COMBOS:
        deps = ''.join(f'<flagDependency flag="{f}" value="on"/>' for f in flags)
        patterns += f'<pattern><dependencies operator="And">{deps}</dependencies>{folder("merged/" + "+".join(flags), merge(*zips), len(flags))}</pattern>'

    for flags, zip_name in PREBUILT:
        deps = ''.join(f'<flagDependency flag="{f}" value="on"/>' for f in flags)
        patterns += f'<pattern><dependencies operator="And">{deps}</dependencies>{folder("merged/" + "+".join(flags), files(zip_name), 2)}</pattern>'

    for flag, content in both_with_sleeping_bag():
        deps = ''.join(f'<flagDependency flag="{f}" value="on"/>' for f in (flag, 'bag'))
        patterns += f'<pattern><dependencies operator="And">{deps}</dependencies>{folder("merged/" + flag + "+bag", content, 2)}</pattern>'

    # two combos may touch the same file only if a bigger combo covers both (e.g. ballistics+stealth and
    # ballistics+pistols must not, or all three would clash)
    merged = [set(n.split('/', 2)[2] for n in archive if n.startswith(f'merged/{"+".join(f)}/')) for f, *_ in COMBOS]
    for i in range(len(merged)):
        for j in range(i):
            both = set(COMBOS[i][0]) | set(COMBOS[j][0])
            covered = [m for (f, *_), m in zip(COMBOS, merged) if set(f) == both]
            assert not merged[i] & merged[j] or (covered and merged[i] & merged[j] <= covered[0]), merged[i] & merged[j]

    archive['fomod/info.xml'] = ('<fomod><Name>Doezer\'s CS Zone Kit</Name><Author>Doezer</Author>'
                                 '<Version>' + VERSION + '</Version></fomod>').encode()
    archive['fomod/ModuleConfig.xml'] = (
        '<?xml version="1.0" encoding="UTF-8"?><config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:noNamespaceSchemaLocation="http://qconsulting.ca/fo3/ModConfig5.0.xsd">'
        f'<moduleName>Doezer\'s CS Zone Kit</moduleName><installSteps order="Explicit">{steps}</installSteps>'
        f'<conditionalFileInstalls><patterns>{patterns}</patterns></conditionalFileInstalls></config>').encode()

    import xml.dom.minidom
    xml.dom.minidom.parseString(archive['fomod/ModuleConfig.xml'])
    with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in archive.items():
            z.writestr(name, data)
    with zipfile.ZipFile(OUT) as z:
        assert z.testzip() is None
        print(f'{OUT}: {len(z.namelist())} files, {sum(1 for _, g in STEPS for _, _, o in g for x in o if x["zip"])} options with files')


build()
shutil.copyfile(OUT, OUT[:-4] + '.fomod')  # same archive, .fomod name for Vortex

