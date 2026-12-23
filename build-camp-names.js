// Builds Camp Names from camp-names/ and your own copy of the game into dist/.
// Rerun after a game update:  node build-camp-names.js ["path to the game folder"]
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const GAME = process.argv[2] || 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE'
const VERSION = '1.0.0'
const NAME = 'Camp-Names'

const out = path.join(__dirname, 'mods', NAME)
const scripts = path.join(out, 'gamedata/scripts')
fs.rmSync(out, { recursive: true, force: true })
fs.mkdirSync(scripts, { recursive: true })

const smart = openArchive(GAME + '/resources/configs.db').read('gamedata/scripts/smart_terrain.script').toString('latin1')
const hook = /^function se_smart_terrain:update\(\)(\r?\n)/m
assert(hook.test(smart))
fs.writeFileSync(path.join(scripts, 'smart_terrain.script'), Buffer.from(smart.replace(hook, (line, eol) =>
  `${line}\tcamp_names.mark(self) -- Camp Names${eol}`), 'latin1'))
fs.copyFileSync(path.join(__dirname, 'camp-names/camp_names.script'), path.join(scripts, 'camp_names.script'))

const zip = path.join(__dirname, 'dist', `${NAME}-${VERSION}.zip`)
fs.mkdirSync(path.dirname(zip), { recursive: true })
fs.rmSync(zip, { force: true })
execFileSync('C:/Windows/System32/tar.exe', ['-a', '-c', '-f', zip, 'gamedata'], { cwd: out })
console.log(zip)
