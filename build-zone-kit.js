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
// VERSION is the CoP kit version (publish-nexus.yml reads this line); SoC has its own.
const VERSION = '0.4.0'
const SOC_VERSION = '0.7.3'
const TARGETS = {
  soc: { label: 'Shadow of Chornobyl EE', intro: 'gamedata/config/ui/ui_movies.xml', version: SOC_VERSION },
  cop: {
    label: 'Call of Prypiat EE',
    loot: 'gamedata/configs/misc/ph_box_items_by_communities.ltx',
    intro: 'gamedata/configs/ui/game_tutorials.xml',
    squads: 'gamedata/scripts/sim_squad_scripted.script',
    version: VERSION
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

function option (name, description, id, files, group) {
  return { name, description, id, files, group }
}

function makeFomod (options) {
  const folder = (o, file, data) => {
    const destination = `options/${o.id}/${file}`
    archive[destination] = data
    return destination
  }
  const plugins = list => list.map(o => {
    const files = Object.entries(o.files).map(([file, data]) => folder(o, file, data))
    assert(files.length > 0, `${o.name} has no files`)
    return `<plugin name="${escapeXml(o.name)}"><description>${escapeXml(o.description)}</description>` +
      `<files><folder source="options/${escapeXml(o.id)}/gamedata" destination="gamedata" priority="0"/></files>` +
      '<typeDescriptor><type name="Optional"/></typeDescriptor></plugin>'
  }).join('')
  // Options that replace the same file share a pick-one group.
  const groups = [['Optional changes', 'SelectAny', options.filter(o => !o.group)]]
  for (const name of new Set(options.filter(o => o.group).map(o => o.group))) {
    groups.push([name, 'SelectAtMostOne', options.filter(o => o.group === name)])
  }
  const groupXml = groups.map(([name, type, list]) =>
    `<group name="${escapeXml(name)}" type="${type}"><plugins order="Explicit">${plugins(list)}</plugins></group>`).join('')
  archive['fomod/info.xml'] = Buffer.from(
    `<fomod><Name>Doezer's ${target.label} Zone Kit</Name><Author>Doezer</Author><Version>${target.version}</Version></fomod>`,
    'utf8')
  archive['fomod/ModuleConfig.xml'] = Buffer.from(
    '<?xml version="1.0" encoding="UTF-8"?>' +
    '<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" ' +
    'xsi:noNamespaceSchemaLocation="http://qconsulting.ca/fo3/ModConfig5.0.xsd">' +
    `<moduleName>Doezer's ${target.label} Zone Kit</moduleName><installSteps order="Explicit">` +
    `<installStep name="Gameplay tweaks"><optionalFileGroups order="Explicit">${groupXml}` +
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

// Same 0.6x scale as the CS option (25/49 -> 15/29); the texture crop stays 60x60 and is stretched down.
function buildSocPlayerIcon (configs) {
  const file = 'gamedata/config/ui/map_spots.xml'
  const original = configs.read(file).toString('latin1')
  let output = original
  for (const spot of ['actor_level_spot', 'actor_level_spot_p']) {
    const tag = new RegExp(`<${spot} x="0" y="0" width="60" height="60" `, 'g')
    assert.strictEqual((original.match(tag) || []).length, 1, `Expected one 60x60 <${spot}>`)
    output = output.replace(tag, `<${spot} x="0" y="0" width="36" height="36" stretch="1" `)
  }
  assert.strictEqual((output.match(/width="36" height="36" stretch="1"/g) || []).length, 2)
  return option('Smaller Player Icon', 'A smaller arrow for you on the PDA map. Interface only; safe to add or remove mid-game.',
    'smaller-player-icon', { [file]: Buffer.from(output, 'latin1') })
}

// Zero-size dots instead of empty nodes, so the minimap still loads a valid texture for each relation.
function buildSocMinimap (configs) {
  const file = 'gamedata/config/ui/map_spots_relations.xml'
  const original = configs.read(file).toString('latin1')
  let output = original
  for (const spot of ['enemy_mini_spot', 'neutral_mini_spot']) {
    const tag = new RegExp(`<${spot} width="4" height="4" `, 'g')
    assert.strictEqual((original.match(tag) || []).length, 1, `Expected one 4x4 <${spot}>`)
    output = output.replace(tag, `<${spot} width="0" height="0" `)
  }
  assert(/<friend_mini_spot width="4" height="4" /.test(output) && /<deadbody_mini_spot width="4" height="4" /.test(output))
  return option('Only Allies on Minimap',
    'Enemy and neutral characters are no longer shown as dots on the minimap; allies and bodies still are. ' +
    'Makes the game harder. Interface only; safe to add or remove mid-game.',
    'only-allies-on-minimap', { [file]: Buffer.from(output, 'latin1') })
}

// The flotation factor of the water material scales your speed in water. CS's option sets 0.80 -> 0.92.
function buildSocWater () {
  const file = 'gamedata/gamemtl.xr'
  const db = openArchive(path.join(GAME, 'resources', 'resources.db2'))
  let data
  try {
    data = Buffer.from(db.read(file))
  } finally {
    db.close()
  }
  const chunks = (start, end) => {
    const list = []
    for (let at = start; at + 8 <= end; at += 8 + data.readUInt32LE(at + 4)) {
      list.push({ id: data.readUInt32LE(at), start: at + 8, size: data.readUInt32LE(at + 4) })
    }
    return list
  }
  const materials = chunks(0, data.length).filter(c => c.id === 0x1002)
  assert.strictEqual(materials.length, 1, 'Expected one material list in gamemtl.xr')
  const water = chunks(materials[0].start, materials[0].start + materials[0].size).map(m => {
    const sub = chunks(m.start, m.start + m.size)
    const main = sub.find(c => c.id === 0x1000)
    return { name: data.toString('latin1', main.start + 4, data.indexOf(0, main.start + 4)), sub }
  }).filter(m => m.name === 'materials\\water')
  assert.strictEqual(water.length, 1, 'Expected one materials\\water')
  const flotation = water[0].sub.filter(c => c.id === 0x1004)
  assert(flotation.length === 1 && flotation[0].size === 4, 'Expected one flotation factor')
  assert.strictEqual(data.readFloatLE(flotation[0].start).toFixed(2), '0.80', 'Unexpected vanilla water factor')
  data.writeFloatLE(0.92, flotation[0].start)
  return option('Move Faster Through Water',
    'Water slows you down less (speed factor 0.80 -> 0.92). Safe to add or remove; replaces gamemtl.xr, ' +
    'so it clashes with other mods that change it.',
    'faster-water', { [file]: data })
}

// SoC text files are Windows-1251.
function cp1251 (text) {
  return Buffer.from([...text].map(c => {
    const code = c.charCodeAt(0)
    if (code < 0x80) return code
    if (code >= 0x410 && code <= 0x44f) return code - 0x350
    if (c === '\u0401') return 0xa8
    if (c === '\u0451') return 0xb8
    if (c === '\u00ab') return 0xab
    if (c === '\u00bb') return 0xbb
    throw new Error(`No Windows-1251 byte for ${c}`)
  }))
}

// [English, Russian] real names by string id; addons and the Gauss gun already have real names.
const REAL_WEAPON_NAMES = {
  'wpn-abakan': ['AN-94 Abakan', 'АН-94 Абакан'],
  'wpn-abakan_m1': ['Sniper AN-94 Abakan', 'АН-94 Абакан снайперский'],
  'wpn-abakan_m2': ['Assault AN-94 Abakan', 'АН-94 Абакан штурмовой'],
  'wpn-ak74': ['AK-74', 'АК-74'],
  'wpn-ak74_m1': ['Rapid-fire AK-74', 'АК-74 скорострельный'],
  'wpn-ak74u': ['AKS-74U', 'АКС-74У'],
  'wpn-ak74u_m1': ['AKS-74U Spetsnaz', 'АКС-74У спецназ'],
  'wpn-beretta': ['Beretta 92FS', 'Беретта 92FS'],
  'wpn-bm16': ['BM-16 sawn-off', 'Обрез БМ-16'],
  'wpn-colt1911': ['Colt M1911', 'Кольт M1911'],
  'wpn-colt_m1': ['Silenced Colt M1911', 'Бесшумный Кольт M1911'],
  'wpn-eagle_m1': ['Desert Eagle', 'Дезерт Игл'],
  'wpn-fn2000': ['FN F2000', 'FN F2000'],
  'wpn-fort': ['Fort-12', 'Форт-12'],
  'wpn-g36': ['HK G36', 'HK G36'],
  'wpn-groza': ['OTs-14 Groza', 'ОЦ-14 Гроза'],
  'wpn-groza_m1': ['OTs-14 Groza 5.45', 'ОЦ-14 Гроза 5.45'],
  'wpn-l85': ['L85', 'L85'],
  'wpn-l85_m1': ['Balanced L85', 'L85 Баланс'],
  'wpn-l85_m2': ['Lightened L85', 'Облегчённая L85'],
  'wpn-lr300': ['LR-300', 'LR-300'],
  'wpn-lr300_m1': ['Sniper LR-300', 'LR-300 снайперская'],
  'wpn-mp5': ['MP5', 'MP5'],
  'wpn-mp5_m1': ['MP5 9x18', 'MP5 9х18'],
  'wpn-mp5_m2': ['Silenced MP5', 'Бесшумный MP5'],
  'wpn-pb': ['PB silenced pistol', 'ПБ'],
  'wpn-pm': ['PM', 'ПМ'],
  'wpn-rg-6': ['RG-6', 'РГ-6'],
  'wpn-rg6_m1': ['RG-6 m209', 'РГ-6 м209'],
  'wpn-rpg7': ['RPG-7', 'РПГ-7'],
  'wpn-sig220': ['SIG P220', 'SIG P220'],
  'wpn-sig550': ['SIG SG 550', 'SIG SG 550'],
  'wpn-sig_m1': ['Assault SIG SG 550', 'SIG SG 550 штурмовой'],
  'wpn-sig_m2': ['Sniper SIG SG 550', 'SIG SG 550 снайперский'],
  'wpn-spas12': ['SPAS-12', 'SPAS-12'],
  'wpn-spas12_m1': ['Rifled SPAS-12', 'SPAS-12 нарезной'],
  'wpn-svd': ['SVD sniper rifle', 'СВД'],
  'wpn-svd_m1': ['"Long Shot" SVD', 'СВД "Дальнобойщик"'],
  'wpn-svu': ['SVU', 'СВУ'],
  'wpn-toz34': ['TOZ-34', 'ТОЗ-34'],
  'wpn-val': ['AS Val special assault rifle', 'Спецавтомат АС "Вал"'],
  'wpn-val_m1': ['Sniper AS Val', 'Снайперский АС "Вал"'],
  'wpn-vintorez': ['VSS Vintorez', 'ВСС Винторез'],
  'wpn-walther': ['Walther P99', 'Вальтер P99'],
  'wpn-walther_m1': ['Walther P99 9x18', 'Вальтер P99 9х18'],
  'wpn-wincheaster1300': ['Winchester 1300', 'Винчестер 1300'],
  'wpn-winchester_m1': ['Combat Winchester 1300', 'Боевой Винчестер 1300'],
  wpn_hpsa: ['Browning Hi-Power', 'Браунинг Хай-Пауэр'],
  wpn_usp: ['HK USP Compact', 'HK USP Compact']
}

function buildSocWeaponNames (configs) {
  const files = {}
  const done = { eng: new Set(), rus: new Set() }
  for (const [lang, index] of [['eng', 0], ['rus', 1]]) {
    for (const name of ['string_table_enc_weapons.xml', 'string_table_tasks_bar.xml']) {
      const file = `gamedata/config/text/${lang}/${name}`
      let text = configs.read(file).toString('latin1')
      for (const [id, names] of Object.entries(REAL_WEAPON_NAMES)) {
        const entry = new RegExp(`(<string id="${id.replace(/[-.]/g, '\\$&')}">\\s*<text>)[^<]*(</text>)`, 'g')
        const found = (text.match(entry) || []).length
        assert(found <= 1, `Duplicate ${id} in ${file}`)
        if (!found) continue
        text = text.replace(entry, (all, open, close) => open + cp1251(names[index]).toString('latin1') + close)
        done[lang].add(id)
      }
      files[file] = Buffer.from(text, 'latin1')
    }
    assert.strictEqual(done[lang].size, Object.keys(REAL_WEAPON_NAMES).length, `Missing ${lang} weapon names`)
  }
  return option('Real Weapon Names',
    'Real names for weapons, e.g. AK-74 instead of Akm 74/2. English and Russian only; descriptions are unchanged. ' +
    'Text only; safe to add or remove mid-game.',
    'real-weapon-names', files)
}

// Repeatable jobs: when a trader lists jobs, each one also shows its money and item reward.
function buildSocJobReward (configs) {
  const file = 'gamedata/scripts/task_manager.script'
  const original = configs.read(file).toString('latin1')
  const nl = eol(original)
  const show = 'db.actor:give_talk_message(game.translate_string(self.task_info[v].name), task_texture, task_rect,"iconed_trade_info")'
  assert.strictEqual(original.split(show).length - 1, 1, 'Expected one job list message')
  assert.strictEqual(original.split('function CRandomTask:action_task_show(npc, actor)').length - 1, 1)
  assert(/curr_task_info\.reward_item = se_respawn\.parse_names\(sss\)/.test(original))
  assert(/dialogs\.relocate_money\(npc, task_desc\.reward_money, "in"\)/.test(original))
  const helper = [
    '-- Zone Kit: reward shown next to each offered job',
    'local function zone_kit_reward_text(task)',
    '\tlocal parts, counts, order = {}, {}, {}',
    '\tif task.reward_money ~= nil and task.reward_money > 0 then',
    '\t\ttable.insert(parts, game.translate_string("ui_inv_money") .. ": " .. task.reward_money .. " RU")',
    '\tend',
    '\tif type(task.reward_item) == "table" then',
    '\t\tfor _, section in ipairs(task.reward_item) do',
    '\t\t\tif counts[section] == nil then',
    '\t\t\t\tcounts[section] = 0',
    '\t\t\t\ttable.insert(order, section)',
    '\t\t\tend',
    '\t\t\tcounts[section] = counts[section] + 1',
    '\t\tend',
    '\tend',
    '\tfor _, section in ipairs(order) do',
    '\t\tlocal name = section',
    '\t\tif system_ini():section_exist(section) and system_ini():line_exist(section, "inv_name") then',
    '\t\t\tname = game.translate_string(system_ini():r_string(section, "inv_name"))',
    '\t\tend',
    '\t\tif counts[section] > 1 then',
    '\t\t\tname = name .. " x" .. counts[section]',
    '\t\tend',
    '\t\ttable.insert(parts, name)',
    '\tend',
    '\tif #parts == 0 then',
    '\t\treturn ""',
    '\tend',
    '\treturn " (" .. table.concat(parts, ", ") .. ")"',
    'end',
    ''
  ].join(nl)
  const output = original
    .replace('function CRandomTask:action_task_show(npc, actor)', helper + 'function CRandomTask:action_task_show(npc, actor)')
    .replace(show, show.replace('game.translate_string(self.task_info[v].name)',
      'game.translate_string(self.task_info[v].name) .. zone_kit_reward_text(self.task_info[v])'))
  assert.strictEqual(output.split('zone_kit_reward_text(').length - 1, 2)
  return option('Job Rewards in Job List',
    'When a trader or faction leader lists repeatable jobs, each job shows its money and item reward. ' +
    'Display only; safe to add or remove mid-game.',
    'job-rewards', { [file]: Buffer.from(output, 'latin1') })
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

// Scales each game's own vision and hearing values the way the CS option scales CS's: higher spotting
// thresholds, shorter sight, more benefit from darkness and cover, quieter footsteps. Scripted camps such as
// the Zaton mercs use npc:see(actor), so they follow these values too. The engine multiplies spotting by
// light ^ luminocity_factor, so SoC's vanilla 0.5 is why its NPCs see you so well at night.
const STEALTH = {
  soc: {
    file: 'gamedata/config/creatures/m_stalker.ltx',
    changes: {
      stalker_vision_free: {
        min_view_distance: ['0.4', '0.3'],
        max_view_distance: ['0.8', '0.6'],
        visibility_threshold: ['150.0', '225.0'],
        luminocity_factor: ['0.5', '1.0'],
        transparency_threshold: ['0.4', '0.7']
      },
      stalker_vision_danger: {
        min_view_distance: ['0.7', '0.55'],
        max_view_distance: ['1.0', '0.8'],
        visibility_threshold: ['120.0', '180.0'],
        luminocity_factor: ['0.5', '1.0'],
        transparency_threshold: ['0.4', '0.6']
      },
      stalker_sound_perceive: { npc: ['1', '0.37'] }
    }
  },
  cop: {
    file: 'gamedata/configs/creatures/m_stalker.ltx',
    changes: {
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
  }
}

// Detection grows with light ^ luminocity_factor and light is at most 1, so a high factor leaves daylight
// dangerous while making shadows nearly safe. Only calm NPCs get it: NPCs fire only at enemies they see,
// and any reduced alerted vision (even factor 1.5) left them aiming at you in dark rooms without shooting,
// so alerted vision stays vanilla.
function strongStealth (base) {
  const changes = JSON.parse(JSON.stringify(base))
  changes.stalker_vision_free.luminocity_factor[1] = '4.0'
  delete changes.stalker_vision_danger
  changes.stalker_sound_perceive.npc[1] = '0.2'
  return changes
}

const VANILLA_ALERTED_VISION = ['stalker_vision_danger', 'stalker_zombied_vision_danger']

// Zombified stalkers have their own vision sections; every other human NPC (bandits, military, Monolith,
// outcasts, traders) uses the stalker ones. m_bandit/m_army/m_fraction.ltx are never #included, so unused.
const STRONG_STEALTH_ZOMBIED = {
  file: 'gamedata/config/creatures/m_stalker_zombied.ltx',
  changes: {
    stalker_zombied_vision_free: { luminocity_factor: ['0.5', '4.0'] }
  }
}

// Story triggers (Nimble's thanks, Wolf's briefing, greetings, wounded calls for help) wait until the NPC
// sees you. Strong Stealth blinds calm NPCs in the dark, so non-hostile humans within 30 m (the longest
// on_actor_dist_le in SoC) count as seeing you. Enemies and mutants still need to see you.
const NOTICE_ACTOR = [
  '-- Zone Kit Strong Stealth: non-hostile people nearby notice you even in the dark.',
  'function see_actor(npc)',
  '\treturn npc:alive() and (npc:see(db.actor) or (IsStalker(npc) and',
  '\t\tnpc:relation(db.actor) ~= game_object.enemy and distance_between(npc, db.actor) <= 30))',
  'end'
]

function patchNoticeScripts (configs) {
  const patch = (file, from, to) => {
    const text = configs.read(file).toString('latin1')
    assert.strictEqual(text.split(from).length - 1, 1, `Expected one "${from}" in ${file}`)
    return Buffer.from(text.replace(from, typeof to === 'function' ? to(eol(text)) : to), 'latin1')
  }
  return {
    'gamedata/scripts/xr_logic.script': patch('gamedata/scripts/xr_logic.script',
      'function see_actor(npc)\r\n\treturn npc:alive() and npc:see(db.actor)\r\nend', nl => NOTICE_ACTOR.join(nl)),
    'gamedata/scripts/xr_meet.script': patch('gamedata/scripts/xr_meet.script',
      'not self.npc:see(db.actor) and not self.npc:is_talking()',
      'not xr_logic.see_actor(self.npc) and not self.npc:is_talking()'),
    'gamedata/scripts/xr_wounded.script': patch('gamedata/scripts/xr_wounded.script',
      'if self.npc:see(db.actor) then', 'if xr_logic.see_actor(self.npc) then')
  }
}

function patchLtx (configs, file, changes) {
  let text = configs.read(file).toString('latin1')
  for (const [section, keys] of Object.entries(changes)) {
    for (const [key, [from, to]] of Object.entries(keys)) text = replaceSectionValue(text, section, key, from, to)
  }
  return Buffer.from(text, 'latin1')
}

// Fails the build if a game config points an NPC at vision sections that Strong Stealth does not patch.
function assertVisionCoverage (configs, patched) {
  const used = new Set()
  for (const name of configs.names()) {
    if (!name.endsWith('.ltx')) continue
    const text = configs.read(name).toString('latin1')
    for (const m of text.matchAll(/^\s*vision_(?:free|danger)_section\s*=\s*([^;\s]+)/gm)) used.add(m[1])
  }
  const missing = [...used].filter(section => !patched.has(section))
  assert.deepStrictEqual(missing, [], `Strong Stealth misses vision sections: ${missing.join(', ')}`)
}

function buildStealth (configs, strong = false) {
  const { file, changes: base } = STEALTH[game]
  const changes = strong ? strongStealth(base) : base
  const files = { [file]: patchLtx(configs, file, changes) }
  if (strong) {
    const zombied = STRONG_STEALTH_ZOMBIED
    files[zombied.file] = patchLtx(configs, zombied.file, zombied.changes)
    assertVisionCoverage(configs,
      new Set([...Object.keys(changes), ...Object.keys(zombied.changes), ...VANILLA_ALERTED_VISION]))
    Object.assign(files, patchNoticeScripts(configs))
    return option('Strong Stealth: Darkness Hides You',
      'Splinter Cell style: in the dark, people (stalkers, bandits, soldiers, Monolith and zombified ' +
      'stalkers) who are not alerted can stand a few meters from you without noticing you. Light matters ' +
      'far more (your own flashlight and their torches give you away) and footsteps are quieter. ' +
      'Friendly and neutral people still notice you nearby, so quests and greetings work in the dark. Once ' +
      'alerted, they see and shoot you like in vanilla, so break line of sight to lose them. Mutants are ' +
      'unchanged. Much easier than vanilla.',
      'strong-stealth', files, 'Stealth')
  }
  return option('Easier Stealth',
    'Characters are slower to spot you, see less far and through less cover, more so in the dark, ' +
    'and hear your footsteps less. Changes difficulty.',
    'easier-stealth', files, game === 'soc' ? 'Stealth' : undefined)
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
    buildStealth(configs)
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
        ? [buildSoc(configs, resources), buildKeepWeapons(configs), buildSocPlayerIcon(configs),
            buildSocMinimap(configs), buildSocWeaponNames(configs), buildSocJobReward(configs), buildSocWater(),
            buildStealth(configs), buildStealth(configs, true)]
        : buildCop(configs, stage, resources)
    } finally {
      resources.close()
    }
    for (const o of options) {
      for (const file of Object.keys(o.files)) {
        assert(configs.has(file) || game === 'soc' && [target.intro, 'gamedata/gamemtl.xr'].includes(file),
          `Target file missing from vanilla archive: ${file}`)
      }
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
  const zip = path.join(__dirname, 'dist', `Zone Kit - ${target.label}-${target.version}.zip`)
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
