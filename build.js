// Builds the Clear Sky mods from your own copy of the game into dist/, one zip each.
// Rerun after a game update:  node build.js ["path to the game folder"]
const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const GAME = process.argv[2] || 'C:/Games/GOG Galaxy/Games/STALKER Clear Sky - EE'
const VERSION = '1.0.0'
const CROUCH = '0.60' // the game has 0.30, the 2008 original 0.45
const BOLT = 4 // speed of the bolt throw, the game has 1
const DRAW = 3 // speed of putting a main weapon away and drawing a pistol, the game has 1

const archive = openArchive(GAME + '/resources/configs.db')
const read = name => archive.read(name).toString('latin1')
const names = archive.names().filter(n => n.endsWith('.ltx'))

const dist = path.join(__dirname, 'dist')
const mods = path.join(__dirname, 'mods') // committed: the publish workflow zips it
const built = (mod, name = '') => path.join(mods, mod, name)
function write (mod, name, text) {
  fs.mkdirSync(path.dirname(built(mod, name)), { recursive: true })
  fs.writeFileSync(built(mod, name), text, 'latin1')
}
// only this script's mods: build-last-save.js owns the others under mods/ and dist/
const OWN = ['Faster-Crouching', 'No-Exclusive-Upgrades', 'Faster-Bolt-Throw', 'Faster-Pistol-Draw', 'Forgiving-Falls']
for (const mod of OWN) {
  fs.rmSync(path.join(mods, mod), { recursive: true, force: true })
  fs.rmSync(path.join(dist, `${mod}-${VERSION}.zip`), { force: true })
}
fs.mkdirSync(dist, { recursive: true })

const actor = 'gamedata/configs/creatures/actor.ltx'
const vanillaActor = read(actor)
const coef = /^(crouch_coef\s*=\s*)[\d.]+/m
assert(coef.test(vanillaActor))
write('Faster-Crouching', actor, vanillaActor.replace(coef, `$1${CROUCH}`))

const fallThreshold = /^(ph_crash_speed_min[ \t]*=[ \t]*)14(?=[ \t]*(?:;|\r?$))/gm
assert.strictEqual([...vanillaActor.matchAll(fallThreshold)].length, 1, 'Expected exactly one vanilla fall-damage threshold of 14')
write('Forgiving-Falls', actor, vanillaActor.replace(fallThreshold, (_, key) => `${key}18`))

// Each motion definition in the .omf: name\0, u32 flags, u16 bone part, u16 motion, f32 speed, power, accrue, falloff,
// then its marks. "Left" is when the bolt leaves the hand, in real seconds: the speed does not move it,
// so left alone it would come after the end of the faster animation and the bolt would never be thrown.
const bolt = 'gamedata/meshes/dynamics/devices/dev_bolt/dev_hand_bolt_hud_animation.omf'
const resources = openArchive(GAME + '/resources/resources.db0')
const omf = resources.read(bolt)
const after = text => {
  const at = omf.lastIndexOf(text)
  assert(at > 0, text + ' not found')
  return at + text.length
}
for (const motion of ['start', 'idle', 'end']) {
  const speed = after(`dev_bolt_shoot_${motion}\0`) + 8
  assert.strictEqual(omf.readFloatLE(speed), 1)
  omf.writeFloatLE(BOLT, speed)
}
const mark = after('Left\r\n')
assert.strictEqual(omf.readUInt32LE(mark), 1)
const [from, to] = [omf.readFloatLE(mark + 4), omf.readFloatLE(mark + 8)]
assert(from > 0 && from < to && to < 0.6) // the throw lasts 0.6 s at normal speed
omf.writeFloatLE(from / BOLT, mark + 4)
omf.writeFloatLE(from / BOLT + to - from, mark + 8) // same width, so that no frame can skip it
assert(omf.readFloatLE(mark + 8) < 0.6 / BOLT)
write('Faster-Bolt-Throw', bolt, omf.toString('latin1'))

// The hud sections name each weapon's animations: take the pistols' anm_show* and the main weapons' anm_hide*
const PISTOLS = ['beretta', 'colt1911', 'desert_eagle', 'fort', 'hpsa', 'pb', 'pm', 'sig220', 'usp', 'walther']
const NOT_GUNS = ['knife', 'binoc']
const motions = new Set()
for (const name of names) {
  for (const [, weapon, body] of read(name).matchAll(/^\[wpn_([^\]\r\n]+)_hud\]([^[]*)/gm)) {
    if (NOT_GUNS.includes(weapon)) continue
    const line = PISTOLS.includes(weapon) ? /^\s*anm_show\w*\s*=\s*(\w+)/gm : /^\s*anm_hide\w*\s*=\s*(\w+)/gm
    for (const [, motion] of body.matchAll(line)) motions.add(motion.toLowerCase())
  }
}
for (const pistol of PISTOLS) assert([...motions].some(m => m.startsWith(pistol.replace('usp', 'usp45').replace('walther', 'walter99') + '_draw')), pistol)

// Calls visit(name, offset of its speed, number of marks) for each motion definition of an .omf
function eachMotion (data, visit) {
  let at = 0
  while (at + 8 <= data.length && data.readUInt32LE(at) !== 0xF) at += 8 + data.readUInt32LE(at + 4)
  if (at + 8 > data.length) return
  const end = at + 8 + data.readUInt32LE(at + 4)
  const u16 = () => { at += 2; return data.readUInt16LE(at - 2) }
  const u32 = () => { at += 4; return data.readUInt32LE(at - 4) }
  const string = () => { const from = at; at = data.indexOf(0, at) + 1; return data.toString('latin1', from, at - 1) }
  at += 8
  const version = u16()
  for (let parts = u16(); parts--;) {
    string()
    for (let bones = u16(); bones--;) { string(); at += 4 }
  }
  for (let count = u16(); count--;) {
    const name = string().toLowerCase()
    const speed = at + 8
    at += 24
    const marks = version >= 4 ? u32() : 0
    for (let i = 0; i < marks; i++) {
      at = data.indexOf('\n', at) + 1
      const intervals = u32()
      at += 8 * intervals
    }
    visit(name, speed, marks)
  }
  assert.strictEqual(at, end)
}
const sped = new Set()
for (const name of resources.names().filter(n => /\/dynamics\/weapons\/.*\.omf$/.test(n))) {
  const data = resources.read(name)
  let changed = false
  eachMotion(data, (motion, speed, marks) => {
    if (!motions.has(motion)) return
    assert.strictEqual(marks, 0, motion) // marks would have to move too, see the bolt
    assert.strictEqual(data.readFloatLE(speed), 1, motion)
    data.writeFloatLE(DRAW, speed)
    sped.add(motion)
    changed = true
  })
  if (changed) write('Faster-Pistol-Draw', name, data.toString('latin1'))
}
resources.close()
assert.deepStrictEqual([...motions].filter(m => !sped.has(m)), [])

// A group allows one of its elements. Give every other element a group of its own,
// and list the new groups wherever the old one is listed.
const GROUP = /^\[(up_gr\w*)\][^\r\n]*\r?\n[ \t]*elements[ \t]*=[ \t]*([^;\r\n]+?)[ \t]*(;[^\r\n]*)?$/gm
const split = new Map()
for (const name of names) {
  for (const [, group, list] of read(name).matchAll(GROUP)) {
    const elements = list.split(',').map(e => e.trim()).filter(Boolean)
    if (elements.length > 1) split.set(group, elements.map((element, i) => [i ? `${group}_x${i + 1}` : group, element]))
  }
}
let files = 0
for (const name of names) {
  const before = read(name)
  const eol = before.includes('\r\n') ? '\r\n' : '\n'
  const after = before
    .replace(GROUP, (block, group) => !split.has(group)
      ? block
      : split.get(group).map(([id, element]) => `[${id}]${eol}elements = ${element}`).join(eol + eol))
    .replace(/^([ \t]*(?:upgrades|effects)[ \t]*=)([^;\r\n]*)/gm, (line, key, list) => {
      const groups = list.split(',').map(g => g.trim())
      if (!groups.some(g => split.has(g))) return line
      return `${key} ${groups.flatMap(g => split.has(g) ? split.get(g).map(([id]) => id) : [g]).join(', ')}`
    })
  if (after !== before) {
    write('No-Exclusive-Upgrades', name, after)
    files++
  }
}

// every group now holds one upgrade, and every new group is listed like the one it came from
const result = names.map(name => fs.existsSync(built('No-Exclusive-Upgrades', name))
  ? fs.readFileSync(built('No-Exclusive-Upgrades', name), 'latin1')
  : read(name)).join('\n')
for (const [, group, list] of result.matchAll(GROUP)) assert(!list.includes(','), group + ' still exclusive')
const listed = new Set([...result.matchAll(/^[ \t]*(?:upgrades|effects)[ \t]*=([^;\r\n]*)/gm)].flatMap(m => m[1].split(',').map(g => g.trim())))
for (const [group, parts] of split) {
  for (const [id] of parts) assert(listed.has(id) === listed.has(group), id + ' is not listed like ' + group)
}
console.log(`split ${split.size} groups, changed ${files} files`)

// Nexus wants gamedata/ at the root of each zip; Windows' tar.exe writes zips
for (const mod of OWN) {
  const zip = path.join(dist, `${mod}-${VERSION}.zip`)
  execFileSync('C:/Windows/System32/tar.exe', ['-a', '-c', '-f', zip, 'gamedata'], { cwd: built(mod) })
  console.log(zip)
}
