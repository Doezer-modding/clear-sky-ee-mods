// Builds initial, target-specific SoC EE and CoP EE Zone Kit FOMODs into dist/.
// node build-zone-kit.js --game soc [game folder]
// node build-zone-kit.js --game cop [game folder]
const assert = require('assert')
const { execFileSync } = require('child_process')
const crypto = require('crypto')
const fs = require('fs')
const os = require('os')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const args = process.argv.slice(2)
assert(args[0] === '--game' && ['soc', 'cop'].includes(args[1]) && args.length <= 3 && !args[2]?.startsWith('--'),
  'Usage: node build-zone-kit.js --game soc|cop [game folder]')
const game = args[1]
const GAME = args[2] || path.join('C:\\Games\\GOG Galaxy\\Games',
  `STALKER ${game === 'soc' ? 'Shadow of Chornobyl' : 'Call of Prypiat'} - EE`)
const VERSION = '0.4.0'
const TARGETS = {
  soc: { label: 'Shadow of Chornobyl EE', intro: 'gamedata/config/ui/ui_movies.xml' },
  cop: {
    label: 'Call of Prypiat EE',
    loot: 'gamedata/configs/misc/ph_box_items_by_communities.ltx',
    intro: 'gamedata/configs/ui/game_tutorials.xml',
    squads: 'gamedata/scripts/sim_squad_scripted.script'
  }
}
const target = TARGETS[game]
const eol = text => text.includes('\r\n') ? '\r\n' : '\n'
const escapeXml = text => String(text).replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;'
})[c])

function readSection (text, section) {
  const lines = text.split(/(?<=\n)/)
  const headers = lines.map((line, index) => {
    const match = line.match(/^\s*\[([^\]]+)\]\s*(?::\s*([^;\s]+))?/)
    return match ? { index, name: match[1].trim(), parent: (match[2] || '').trim() } : null
  }).filter(Boolean)
  const found = headers.filter(header => header.name === section)
  assert.strictEqual(found.length, 1, `Expected one [${section}] section`)
  const header = found[0]
  const next = headers.find(item => item.index > header.index)
  return { lines, header, end: next ? next.index : lines.length }
}

function directValue (text, section, key) {
  const { lines, header, end } = readSection(text, section)
  const matches = lines.slice(header.index + 1, end).map(line => line.match(
    new RegExp(`^\\s*${key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*=\\s*([^;\\r\\n]*)`)
  )).filter(Boolean)
  assert(matches.length <= 1, `Duplicate ${key} in [${section}]`)
  return matches[0]?.[1].trim()
}

function setSectionValue (text, section, key, value) {
  const { lines, header, end } = readSection(text, section)
  assert.strictEqual(directValue(text, section, key), undefined, `Unexpected existing ${key} in [${section}]`)
  let insert = end
  while (insert > header.index + 1 && lines[insert - 1].trim() === '') insert--
  lines.splice(insert, 0, `${key}\t=\t${value}${eol(text)}`)
  return lines.join('')
}

function replaceSectionValue (text, section, key, expected, value) {
  assert.strictEqual(directValue(text, section, key), expected, `Unexpected vanilla ${key} in [${section}]`)
  const { lines, header, end } = readSection(text, section)
  const pattern = new RegExp(`^(\\s*${key}\\s*=\\s*)[^;\\r\\n]*?(\\s*(?:;|\\r?\\n|$))`)
  for (let i = header.index + 1; i < end; i++) {
    if (pattern.test(lines[i])) lines[i] = lines[i].replace(pattern, `$1${value}$2`)
  }
  const output = lines.join('')
  assert.strictEqual(directValue(output, section, key), value)
  return output
}

function option (name, description, id, files) {
  return { name, description, id, files }
}

function makeFomod (options) {
  const folder = (o, file, data) => {
    const destination = `options/${o.id}/${file}`
    archive[destination] = data
    return destination
  }
  const plugins = options.map(o => {
    const files = Object.entries(o.files).map(([file, data]) => folder(o, file, data))
    assert(files.length > 0, `${o.name} has no files`)
    return `<plugin name="${escapeXml(o.name)}"><description>${escapeXml(o.description)}</description>` +
      `<files><folder source="options/${escapeXml(o.id)}/gamedata" destination="gamedata" priority="0"/></files>` +
      '<typeDescriptor><type name="Optional"/></typeDescriptor></plugin>'
  }).join('')
  archive['fomod/info.xml'] = Buffer.from(
    `<fomod><Name>Doezer's ${target.label} Zone Kit</Name><Author>Doezer</Author><Version>${VERSION}</Version></fomod>`,
    'utf8')
  archive['fomod/ModuleConfig.xml'] = Buffer.from(
    '<?xml version="1.0" encoding="UTF-8"?>' +
    '<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" ' +
    'xsi:noNamespaceSchemaLocation="http://qconsulting.ca/fo3/ModConfig5.0.xsd">' +
    `<moduleName>Doezer's ${target.label} Zone Kit</moduleName><installSteps order="Explicit">` +
    '<installStep name="Gameplay tweaks"><optionalFileGroups order="Explicit">' +
    `<group name="Optional changes" type="SelectAny"><plugins order="Explicit">${plugins}</plugins></group>` +
    '</optionalFileGroups></installStep></installSteps></config>', 'utf8')
}

const archive = {}
const noIntroLogo = [
  '<intro_logo>',
  '\t<global_wnd x="0" y="0" width="1024" height="768"/>',
  '\t<!-- a timed picture: a video item that is not a real video never ends by itself -->',
  '\t<item>',
  '\t\t<length_sec>1</length_sec>',
  '\t\t<pause_state>on</pause_state>',
  '\t\t<sound/>',
  '\t\t<main_wnd>',
  '\t\t\t<auto_static start_time="0" length_sec="1" x="0" y="0" width="1024" height="768" stretch="1">',
  '\t\t\t\t<window_name>w1</window_name>',
  '\t\t\t\t<texture>intro\\intro_back</texture>',
  '\t\t\t</auto_static>',
  '\t\t</main_wnd>',
  '\t</item>',
  '</intro_logo>'
]

// The engine drops the weapon a character holds when it dies. As in the CS option, death_manager's
// keep_item hands each slot weapon back to the corpse before that drop completes.
function buildKeepWeapons (configs) {
  const file = 'gamedata/scripts/death_manager.script'
  const original = configs.read(file).toString('latin1')
  const keep = original.match(/\nfunction keep_item\(npc, item\)[\s\S]*?\nend\r?\n/)
  assert(keep, 'Expected keep_item in death_manager.script')
  assert(!keep[0].includes('transfer_item'), 'keep_item already transfers items')
  let patched
  if (game === 'soc') {
    const slot = /(item:set_condition\(\(math\.random\(15\)\+75\)\/100\)\r?\n)([ \t]*)return true/g
    assert.strictEqual((keep[0].match(slot) || []).length, 2, 'Expected two SoC slot weapon branches')
    patched = keep[0].replace(slot, (all, condition, indent) =>
      `${condition}${indent}npc:transfer_item(item, npc)${eol(original)}${indent}return true`)
  } else {
    const weapon = /(\n([ \t]*)set_weapon_drop_condition\(item\)\r?\n)([ \t]*return\r?\n)/g
    assert.strictEqual((keep[0].match(weapon) || []).length, 1, 'Expected one CoP weapon branch')
    patched = keep[0].replace(weapon, (all, condition, indent, ret) => condition +
      `${indent}for _, slot in ipairs({2, 3}) do${eol(original)}` +
      `${indent}\tlocal held = npc:item_in_slot(slot)${eol(original)}` +
      `${indent}\tif held ~= nil and held:id() == item:id() then${eol(original)}` +
      `${indent}\t\tnpc:transfer_item(item, npc)${eol(original)}` +
      `${indent}\tend${eol(original)}` +
      `${indent}end${eol(original)}` + ret)
  }
  const output = original.replace(keep[0], patched)
  assert.strictEqual(output.split('transfer_item(item, npc)').length - 1, game === 'soc' ? 2 : 1)
  return option('Weapons Stay in Inventory on Death',
    'Dead characters keep their pistol and rifle in their inventory instead of dropping them. ' +
    'Not 100% reliable. Safe to remove mid-game.',
    'keep-weapons-on-death', { [file]: Buffer.from(output, 'latin1') })
}

function buildSoc (configs, resources) {
  const file = target.intro
  const original = configs.read(file).toString('latin1')
  const introGame = original.match(/<intro_game\b[\s\S]*?<\/intro_game>/g) || []
  const logo = original.match(/([ \t]*)<intro_logo\b[\s\S]*?<\/intro_logo>/g) || []
  assert.strictEqual(introGame.length, 1, 'Expected one story intro block')
  assert.strictEqual(logo.length, 1, 'Expected one startup logo block')
  assert(logo[0].includes('type="video"'), 'Expected startup logo videos in vanilla')
  assert(resources.has('gamedata/textures/intro/intro_back.dds'), 'Missing SoC intro background texture')
  const indent = logo[0].match(/^([ \t]*)/)[1]
  const replacement = noIntroLogo.map(line => `${indent}${line}`).join(eol(original))
  const output = original.replace(logo[0], replacement)
  assert.strictEqual((output.match(/<intro_game\b[\s\S]*?<\/intro_game>/g) || [])[0], introGame[0],
    'The story intro must remain unchanged')
  const result = output.match(/<intro_logo\b[\s\S]*?<\/intro_logo>/)
  assert(result && !result[0].includes('type="video"'), 'Logo videos remain in the startup block')
  return option('No Intro Videos', 'Skips startup logos. The story intro and other movie sequences remain unchanged.',
    'no-intro-videos', { [file]: Buffer.from(output, 'latin1') })
}

// CoP keeps its startup sequence in game_tutorials.xml. Only the GSC logo video is replaced;
// the console-only "press any key" item and every other sequence stay as they are.
function buildCopIntro (configs, resources) {
  const file = target.intro
  const original = configs.read(file).toString('latin1')
  const blocks = original.match(/<intro_logo\b[\s\S]*?<\/intro_logo>/g) || []
  assert.strictEqual(blocks.length, 1, 'Expected one CoP startup logo block')
  const introGame = original.match(/<intro_game\b[\s\S]*?<\/intro_game>/g) || []
  assert.strictEqual(introGame.length, 1, 'Expected one CoP story intro block')
  assert(resources.has('gamedata/textures/intro/intro_back.dds'), 'Missing CoP intro background texture')
  const videos = blocks[0].match(/[ \t]*<item type="video">[\s\S]*?<\/item>/g) || []
  assert.strictEqual(videos.length, 1, 'Expected one PC startup video item')
  assert(videos[0].includes('intro\\intro_gsc'), 'Expected the GSC logo video')
  const indent = videos[0].match(/^([ \t]*)/)[1]
  const picture = noIntroLogo.slice(3, -1).map(line => indent + line.slice(1)).join(eol(original))
  const logo = blocks[0].replace(videos[0], picture)
  assert(!logo.includes('intro\\intro_gsc') && logo.includes('console_only="1"'))
  const output = original.replace(blocks[0], logo)
  assert.strictEqual(output.match(/<intro_game\b[\s\S]*?<\/intro_game>/)[0], introGame[0],
    'The story intro must remain unchanged')
  return option('No Intro Videos', 'Skips the GSC logo video at startup. The story intro is unchanged.',
    'no-intro-videos', { [file]: Buffer.from(output, 'latin1') })
}

// CoP already hides enemy and mutant squads; this also hides neutral ones.
function buildCopOnlyAllies (configs) {
  const file = target.squads
  const original = configs.read(file).toString('latin1')
  const neutral = /[ \t]*elseif \(relation == "neutral"\) then\r?\n[ \t]*spot = "alife_presentation_squad_neutral"\r?\n/g
  assert.strictEqual((original.match(neutral) || []).length, 1, 'Expected one neutral squad marker branch')
  assert(/elseif \(self\.spot_section ~= nil\) then\r?\n[ \t]*level\.map_remove_object_spot/.test(original),
    'Expected the branch that removes markers that no longer apply')
  const output = original.replace(neutral, '')
  assert(!output.includes('alife_presentation_squad_neutral') && output.includes('alife_presentation_squad_friend'))
  return option('Only Allies on Map',
    'Neutral squads are no longer marked on the PDA map; friendly squads still are. Makes the game harder.',
    'only-allies-on-map', { [file]: Buffer.from(output, 'latin1') })
}

// Scales CoP's own vision and hearing values the way the CS option scales CS's: higher spotting thresholds,
// shorter sight, more benefit from darkness and cover, quieter footsteps. Scripted camps such as the Zaton
// mercs use npc:see(actor), so they follow these values too.
function buildCopStealth (configs) {
  const file = 'gamedata/configs/creatures/m_stalker.ltx'
  let text = configs.read(file).toString('latin1')
  const changes = {
    stalker_vision_free: {
      min_view_distance: ['0.4', '0.3'],
      max_view_distance: ['0.8', '0.6'],
      visibility_threshold: ['80.0', '120.0'],
      luminocity_factor: ['0.8', '1.0'],
      transparency_threshold: ['0.4', '0.7']
    },
    stalker_vision_danger: {
      min_view_distance: ['0.7', '0.55'],
      max_view_distance: ['1.0', '0.8'],
      visibility_threshold: ['40.0', '60.0'],
      luminocity_factor: ['0.8', '1.0'],
      transparency_threshold: ['0.4', '0.6']
    },
    stalker_sound_perceive: { npc: ['1', '0.37'] }
  }
  for (const [section, keys] of Object.entries(changes)) {
    for (const [key, [from, to]] of Object.entries(keys)) text = replaceSectionValue(text, section, key, from, to)
  }
  return option('Easier Stealth',
    'Characters are slower to spot you, see less far and through less cover, more so in the dark, ' +
    'and hear your footsteps less. Changes difficulty.',
    'easier-stealth', { [file]: Buffer.from(text, 'latin1') })
}

function buildCop (configs, stage, resources) {
  const left = 'gamedata/anims/camera_effects/actor_move/strafe_left.anm'
  const right = 'gamedata/anims/camera_effects/actor_move/strafe_right.anm'
  const expected = {
    [left]: '9aecafe76b2ac5c8d9ae56bee4a6af46b4e18b333016569492742ae9774e79eb',
    [right]: '452e78e3768ddf66b6767edd1c33bc27c9a2fe2749102924a152709e6ee71a4c'
  }
  for (const [file, hash] of Object.entries(expected)) {
    const vanilla = configs.read(file)
    assert.strictEqual(crypto.createHash('sha256').update(vanilla).digest('hex'), hash,
      `Unexpected CoP vanilla animation: ${file}`)
  }
  const sourceZip = path.join(__dirname, 'fix-pack', 'pieces', 'No weapon sway when strafing.zip')
  execFileSync(path.join(process.env.SystemRoot, 'System32', 'tar.exe'),
    ['-xf', sourceZip, '-C', stage, left, right])
  const swayFiles = {}
  for (const file of [left, right]) {
    const data = fs.readFileSync(path.join(stage, file))
    assert.strictEqual(data.length, 323, `Unexpected no-sway asset: ${file}`)
    swayFiles[file] = data
  }

  const ltxPath = target.loot
  let loot = configs.read(ltxPath).toString('latin1')
  const weapons = configs.read('gamedata/configs/weapons/weapons.ltx').toString('latin1')
  assert(readSection(weapons, 'ammo_pkm_100'), 'CoP ammo_pkm_100 is missing')
  const parents = {
    small_box_generic: 'def_box',
    small_box_nato: 'small_box_generic',
    small_box_science: 'small_box_ussr',
    small_box_ussr: 'small_box_generic'
  }
  for (const [section, parent] of Object.entries(parents)) {
    assert.strictEqual(readSection(loot, section).header.parent, parent, `Unexpected [${section}] inheritance`)
  }
  assert.strictEqual(directValue(loot, 'small_box_ussr', 'medkit_army'), '0.05',
    'Unexpected CoP army medkit drop rate')
  for (const section of ['small_box_generic', 'small_box_nato']) {
    assert.strictEqual(directValue(loot, section, 'ammo_pkm_100'), undefined)
  }
  assert.strictEqual(directValue(loot, 'small_box_science', 'medkit_army'), undefined)
  loot = setSectionValue(loot, 'small_box_generic', 'ammo_pkm_100', '0.05')
  loot = setSectionValue(loot, 'small_box_nato', 'ammo_pkm_100', '0')
  loot = setSectionValue(loot, 'small_box_science', 'medkit_army', '0')
  assert.strictEqual(directValue(loot, 'small_box_generic', 'ammo_pkm_100'), '0.05')
  assert.strictEqual(directValue(loot, 'small_box_nato', 'ammo_pkm_100'), '0')
  assert.strictEqual(directValue(loot, 'small_box_science', 'medkit_army'), '0')
  return [
    buildCopIntro(configs, resources),
    option('No Weapon Sway When Strafing', 'Reduces lateral camera movement while strafing.',
      'no-weapon-sway', swayFiles),
    option('Box Loot Fix', 'Allows PKM ammo in generic boxes and removes army medkits from science boxes.',
      'box-loot-fix', { [ltxPath]: Buffer.from(loot, 'latin1') }),
    buildCopOnlyAllies(configs),
    buildKeepWeapons(configs),
    buildCopStealth(configs)
  ]
}

const stage = fs.mkdtempSync(path.join(os.tmpdir(), `zone-kit-${game}-`))
try {
  const configs = openArchive(path.join(GAME, 'resources', 'configs.db'))
  try {
    const resources = openArchive(path.join(GAME, 'resources', game === 'soc' ? 'resources.db7' : 'resources.db5'))
    let options
    try {
      options = game === 'soc'
        ? [buildSoc(configs, resources), buildKeepWeapons(configs)]
        : buildCop(configs, stage, resources)
    } finally {
      resources.close()
    }
    for (const o of options) {
      for (const file of Object.keys(o.files)) assert(configs.has(file) || game === 'soc' && file === target.intro,
        `Target file missing from vanilla archive: ${file}`)
    }
    makeFomod(options)
  } finally {
    configs.close()
  }

  for (const [name, data] of Object.entries(archive)) {
    const file = path.join(stage, name)
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, data)
  }
  const zip = path.join(__dirname, 'dist', `Zone Kit - ${target.label}-${VERSION}.zip`)
  fs.mkdirSync(path.dirname(zip), { recursive: true })
  fs.rmSync(zip, { force: true })
  execFileSync(path.join(process.env.SystemRoot, 'System32', 'tar.exe'),
    ['-a', '-c', '-f', zip, 'fomod', 'options'], { cwd: stage })
  fs.copyFileSync(zip, zip.replace(/\.zip$/, '.fomod'))
  console.log(`${zip} (${Object.keys(archive).length} files, ${archiveFilesCount(archive)} target files)`)
} finally {
  fs.rmSync(stage, { recursive: true, force: true })
}

function archiveFilesCount (files) {
  return Object.keys(files).filter(name => name.startsWith('options/')).length
}
