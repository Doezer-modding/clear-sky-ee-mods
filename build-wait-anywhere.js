// Builds Wait Anywhere for Shadow of Chornobyl EE from your own copy of the game into dist/.
// node build-wait-anywhere.js [game folder]
// Each edit is anchored on game text that must occur exactly once, so an update fails loudly.
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const os = require('os')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const VERSION = '1.0.1'
const GAME = process.argv[2] || 'C:\\Games\\GOG Galaxy\\Games\\STALKER Shadow of Chornobyl - EE'
const SOURCE = path.join(__dirname, 'wait-anywhere')
const out = fs.mkdtempSync(path.join(os.tmpdir(), 'wait-anywhere-'))

function write (name, data) {
  const file = path.join(out, 'gamedata', name)
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, data)
}
const source = name => fs.readFileSync(path.join(SOURCE, name))
function once (text, pattern, what) {
  assert.strictEqual([...text.matchAll(pattern)].length, 1, `Expected one ${what} in Shadow of Chornobyl`)
}

// A 4x4 opaque black A8R8G8B8 texture, faded in and out by the script.
function blackDds () {
  const header = Buffer.alloc(128)
  header.write('DDS ', 0, 'latin1')
  for (const [at, value] of [[4, 124], [8, 0x100F], [12, 4], [16, 4], [20, 16], [76, 32], [80, 0x41], [88, 32],
    [92, 0x00FF0000], [96, 0x0000FF00], [100, 0x000000FF], [104, 0xFF000000], [108, 0x1000]]) header.writeUInt32LE(value, at)
  const pixels = Buffer.alloc(4 * 4 * 4)
  for (let i = 0; i < 16; i++) pixels.writeUInt32LE(0xFF000000, i * 4)
  return Buffer.concat([header, pixels])
}

function build (archive) {
  const names = archive.names()
  const read = name => archive.read(name).toString('latin1')
  assert(!names.includes('gamedata/scripts/wait_anywhere.script'), 'The game already has wait_anywhere.script')

  // One line in the actor's per-frame update, right after the actor sound update.
  const binder = read('gamedata/scripts/bind_stalker.script')
  const anchor = /^\txr_sound\.update_actor\(\)(\r?\n)/gm
  once(binder, anchor, 'actor sound update')
  once(binder, /^function actor_binder:update\(delta\)/gm, 'actor update')
  write('scripts/bind_stalker.script', Buffer.from(binder.replace(anchor, (line, eol) => `${line}\twait_anywhere.update() -- Wait Anywhere${eol}`), 'latin1'))
  write('scripts/wait_anywhere.script', source('wait_anywhere.script'))

  // Everything the script and window use from the game.
  assert(/^\s*time_factor\s*=\s*\d/m.test(read('gamedata/config/alife.ltx')), 'Expected alife time_factor')
  once(read('gamedata/scripts/_g.script'), /^function get_texture_info\(/gm, 'get_texture_info')
  const common = read('gamedata/config/ui/textures_descr/ui_common.xml')
  for (const id of ['ui_frame_error', 'ui_button_ordinary_e']) once(common, new RegExp(`id="${id}"`, 'g'), id)
  once(read('gamedata/config/ui/textures_descr/ui_iconstotal.xml'), /id="ui_iconsTotal_locations"/g, 'news icon')
  write('config/ui/ui_wait_anywhere.xml', source('ui_wait_anywhere.xml'))
  write('textures/ui/ui_wait_anywhere_black.dds', blackDds())

  const texts = JSON.parse(source('texts.json'))
  const languages = names.map(n => (n.match(/^gamedata\/config\/text\/(\w+)\/string_table_enc_equipment\.xml$/) || [])[1]).filter(Boolean)
  assert.deepStrictEqual(Object.keys(texts).sort(), languages.sort(), 'Translations must cover every language folder')
  for (const [language, [encoding, title, prompt, hours, button, done, enemies, bleeding, radiation, notNow, woken]] of Object.entries(texts)) {
    assert(names.some(n => n.startsWith(`gamedata/config/text/${language}/`) && /id="ui_mm_cancel"/.test(read(n))), `${language}: no ui_mm_cancel`)
    const strings = {
      st_wait_anywhere: title,
      st_wait_anywhere_prompt: prompt,
      st_wait_anywhere_hours: hours,
      st_wait_anywhere_button: button,
      st_wait_anywhere_done: done,
      st_wait_anywhere_enemies: enemies,
      st_wait_anywhere_bleeding: bleeding,
      st_wait_anywhere_radiation: radiation,
      st_wait_anywhere_not_now: notNow,
      st_wait_anywhere_woken: woken
    }
    assert(Object.values(strings).every(Boolean), language + ': missing text')
    assert(!/[&<>%#]/.test(Object.values(strings).join('')), language + ': reserved character')
    const xml = `<?xml version="1.0" encoding="${encoding === 'utf-8' ? 'utf-8' : 'windows-1251'}" ?>\r\n<string_table>\r\n` +
      Object.entries(strings).map(([id, text]) => `\t<string id="${id}">\r\n\t\t<text>${text}</text>\r\n\t</string>\r\n`).join('') + '</string_table>\r\n'
    const decoder = new TextDecoder(encoding)
    const bytes = new Map(Array.from({ length: 256 }, (_, b) => [decoder.decode(Uint8Array.of(b)), b]))
    const data = encoding === 'utf-8' ? Buffer.from(xml) : Buffer.from([...xml].map(c => bytes.get(c) ?? assert.fail(`${language}: ${c}`)))
    assert.strictEqual(decoder.decode(data), xml)
    write(`config/text/${language}/string_table_wait_anywhere.xml`, data)
  }
}

try {
  const archive = openArchive(path.join(GAME, 'resources', 'configs.db'))
  try {
    build(archive)
  } finally {
    archive.close()
  }
  const dist = path.join(__dirname, 'dist')
  fs.mkdirSync(dist, { recursive: true })
  const zip = path.join(dist, `Wait-Anywhere-SOC-EE-${VERSION}.zip`)
  fs.rmSync(zip, { force: true })
  execFileSync(path.join(process.env.SystemRoot, 'System32', 'tar.exe'), ['-a', '-c', '-f', zip, 'gamedata'], { cwd: out })
  console.log(zip)
} finally {
  fs.rmSync(out, { recursive: true, force: true })
}
