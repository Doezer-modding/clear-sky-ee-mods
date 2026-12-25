// Builds Artifact-Loadouts from artifact-loadouts/ and your own copy of the game into dist/.
// Rerun after a game update:  node build-artifact-loadouts.js ["path to the game folder"]
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const GAME = process.argv[2] || 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE'
const VERSION = '1.0.0'
const NAME = 'Artifact-Loadouts'

const out = path.join(__dirname, 'mods', NAME)
// The script ships with LF, the XML files with CRLF, whatever git did to the checkout
const lf = name => fs.readFileSync(path.join(__dirname, 'artifact-loadouts', name), 'latin1').replace(/\r\n/g, '\n')
const crlf = name => lf(name).replace(/\n/g, '\r\n')
fs.rmSync(out, { recursive: true, force: true })
function write (name, data) {
  const file = path.join(out, 'gamedata', name)
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, Buffer.from(data, 'latin1'))
}

const archive = openArchive(GAME + '/resources/configs.db')
const menu = archive.read('gamedata/scripts/actor_menu.script').toString('latin1')
const hook = /^function actor_menu_mode\(mode\)(\r?\n)/gm
assert.strictEqual((menu.match(hook) || []).length, 1, 'inventory menu hook must match exactly once')
write('scripts/actor_menu.script', menu.replace(hook, (line, eol) =>
  `${line}\tif mode < 10 then artifact_loadouts.menu_mode(mode) end${eol}`))
write('scripts/artifact_loadouts.script', lf('artifact_loadouts.script'))
write('configs/ui/ui_artifact_loadouts.xml', crlf('ui_artifact_loadouts.xml'))

// English only, the same ASCII table in each language folder of the game
const LANGUAGES = 'cze eng fra ger ita jpn kor pol rus spa ukr zh_cn zh_tw'.split(' ')
const strings = crlf('st_artifact_loadouts.xml')
assert(/^[\x00-\x7f]*$/.test(strings))
const languages = new Set(archive.names().map(n => (n.match(/configs\/text\/(\w+)\/ui_st_inventory\.xml$/) || [])[1]).filter(Boolean))
for (const language of LANGUAGES) {
  assert(languages.has(language), language)
  write(`configs/text/${language}/st_artifact_loadouts.xml`, strings)
}

const zip = path.join(__dirname, 'dist', `${NAME}-${VERSION}.zip`)
fs.mkdirSync(path.dirname(zip), { recursive: true })
fs.rmSync(zip, { force: true })
execFileSync('C:/Windows/System32/tar.exe', ['-a', '-c', '-f', zip, 'gamedata'], { cwd: out })
console.log(zip)
