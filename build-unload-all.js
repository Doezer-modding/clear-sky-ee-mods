// Builds Unload-All-Weapons from unload-all/ and your own copy of the game into dist/.
// Rerun after a game update:  node build-unload-all.js ["path to the game folder"]
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const GAME = process.argv[2] || 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE'
const VERSION = '1.0.0'
const NAME = 'Unload-All-Weapons'

const out = path.join(__dirname, 'mods', NAME)
const source = name => fs.readFileSync(path.join(__dirname, 'unload-all', name), 'utf8').replace(/\r\n/g, '\n')
fs.rmSync(out, { recursive: true, force: true })
function write (name, data) {
  const file = path.join(out, 'gamedata', name)
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, data)
}

const archive = openArchive(GAME + '/resources/configs.db')
const menu = archive.read('gamedata/scripts/actor_menu.script').toString('latin1')
const hook = /^function actor_menu_mode\(mode\)(\r?\n)/m
assert(hook.test(menu))
write('scripts/actor_menu.script', Buffer.from(menu.replace(hook, (line, eol) =>
  `${line}\tif mode < 10 then unload_all.menu_mode(mode) end -- Unload All Weapons${eol}`), 'latin1'))
write('scripts/unload_all.script', source('unload_all.script'))
write('configs/ui/unload_all.xml', source('unload_all.xml'))

// The game loads every .xml of the language's folder, each language in its own encoding
const languages = new Set(archive.names().map(n => (n.match(/configs\/text\/(\w+)\/ui_st_inventory\.xml$/) || [])[1]).filter(Boolean))
for (const [language, [encoding, text]] of Object.entries(JSON.parse(source('texts.json')))) {
  assert(languages.has(language), language)
  assert([...text].length <= 24, language + ': too long for the button')
  const xml = `<?xml version="1.0" encoding="${encoding === 'utf-8' ? 'utf-8' : 'windows-1251'}" ?>\r\n<string_table>\r\n\t<string id="ui_st_unload_all_weapons">\r\n\t\t<text>${text}</text>\r\n\t</string>\r\n</string_table>\r\n`
  const decoder = new TextDecoder(encoding)
  const bytes = new Map(Array.from({ length: 256 }, (_, b) => [decoder.decode(Uint8Array.of(b)), b]))
  const data = encoding === 'utf-8' ? Buffer.from(xml) : Buffer.from([...xml].map(c => bytes.get(c) ?? assert.fail(language + ': ' + c)))
  assert.strictEqual(decoder.decode(data), xml)
  write(`configs/text/${language}/ui_st_unload_all.xml`, data)
}

const zip = path.join(__dirname, 'dist', `${NAME}-${VERSION}.zip`)
fs.mkdirSync(path.dirname(zip), { recursive: true })
fs.rmSync(zip, { force: true })
execFileSync('C:/Windows/System32/tar.exe', ['-a', '-c', '-f', zip, 'gamedata'], { cwd: out })
console.log(zip)
