// Builds Teleport from teleport/ and your own copy of the game into dist/.
// Rerun after a game update:  node build-teleport.js ["path to the game folder"]
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const GAME = process.argv[2] || 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE'
const VERSION = '1.1.0'
const NAME = 'Teleport'

const out = path.join(__dirname, 'mods', NAME)
const source = name => fs.readFileSync(path.join(__dirname, 'teleport', name), 'utf8')
fs.rmSync(out, { recursive: true, force: true })
function write (name, data) {
  const file = path.join(out, 'gamedata', name)
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, data)
}

const archive = openArchive(GAME + '/resources/configs.db')
const weathers = archive.read('gamedata/scripts/level_weathers.script').toString('latin1')
const hook = /^function WeatherManager:update\(\)(\r?\n)/m
assert(hook.test(weathers))
write('scripts/level_weathers.script', Buffer.from(weathers.replace(hook, (line, eol) =>
  `${line}\tmap_teleport.update() -- Teleport${eol}`), 'latin1'))

// each level's map picture and the world area it covers, from the game's level files
const maps = []
for (const db of fs.readdirSync(GAME + '/levels').filter(f => /\.db\w*$/.test(f))) {
  const levels = openArchive(GAME + '/levels/' + db)
  for (const name of levels.names()) {
    const level = (name.match(/levels\/(\w+)\/level\.ltx$/) || [])[1]
    if (!level || level.startsWith('mp_')) continue
    const section = (levels.read(name).toString('latin1').match(/\[level_map\][^[]*/) || [''])[0]
    const rect = (section.match(/bound_rect\s*=\s*([-\d., ]+)/) || [])[1]
    const texture = (section.match(/texture\s*=\s*([^\s;]+)/) || [])[1]
    if (rect && texture) maps.push(`\t${level} = { ${rect.split(',').map(Number).join(', ')}, "${texture.replace(/\\/g, '\\\\')}" },`)
  }
}
assert(maps.length >= 10, maps.length + ' maps')
const script = source('map_teleport.script')
assert(script.includes('--MAPS'))
write('scripts/map_teleport.script', script.replace('--MAPS', () => maps.join('\n')))
write('configs/ui/map_teleport.xml', source('map_teleport.xml'))

// The game loads every .xml of the language's folder, each language in its own encoding
const languages = new Set(archive.names().map(n => (n.match(/configs\/text\/(\w+)\/ui_st_inventory\.xml$/) || [])[1]).filter(Boolean))
const IDS = ['help', 'protected', 'nowhere', 'nomap', 'zones', 'locked', 'noroute']
for (const [language, [encoding, ...texts]] of Object.entries(JSON.parse(source('texts.json')))) {
  assert(languages.has(language), language)
  const entries = IDS.map((id, i) => `\t<string id="ui_st_teleport_${id}">\r\n\t\t<text>${texts[i]}</text>\r\n\t</string>\r\n`).join('')
  const xml = `<?xml version="1.0" encoding="${encoding === 'utf-8' ? 'utf-8' : 'windows-1251'}" ?>\r\n<string_table>\r\n${entries}</string_table>\r\n`
  const decoder = new TextDecoder(encoding)
  const bytes = new Map(Array.from({ length: 256 }, (_, b) => [decoder.decode(Uint8Array.of(b)), b]))
  const data = encoding === 'utf-8' ? Buffer.from(xml) : Buffer.from([...xml].map(c => bytes.get(c) ?? assert.fail(language + ': ' + c)))
  assert.strictEqual(decoder.decode(data), xml)
  write(`configs/text/${language}/ui_st_teleport.xml`, data)
}

const zip = path.join(__dirname, 'dist', `${NAME}-${VERSION}.zip`)
fs.mkdirSync(path.dirname(zip), { recursive: true })
fs.rmSync(zip, { force: true })
execFileSync('C:/Windows/System32/tar.exe', ['-a', '-c', '-f', zip, 'gamedata'], { cwd: out })
console.log(zip)
