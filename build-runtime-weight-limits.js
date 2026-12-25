const assert = require('assert')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const { openArchive } = require('./lib/xrdb')

const game = process.argv[2] || 'C:\\Games\\GOG Galaxy\\Games\\STALKER Clear Sky - EE'
const source = path.join(__dirname, 'runtime-weight-limits')
const dist = path.join(__dirname, 'dist')
const VERSION = '0.2.0'
const zip = path.join(dist, `Runtime-Weight-Limits-${VERSION}.zip`)
const archive = openArchive(path.join(game, 'resources', 'configs.db'))

function addHook (name, anchor, hook) {
  const body = archive.read(`gamedata/scripts/${name}`).toString('latin1')
  assert.strictEqual([...body.matchAll(new RegExp(anchor.source, 'gm'))].length, 1, `Expected one ${name} hook`)
  return Buffer.from(body.replace(anchor, (line, eol) => `${line}${hook.join(eol)}${eol}`), 'latin1')
}

const binder = addHook('bind_stalker.script', /^\tgame_stats\.update\(delta, self\.object\)(\r?\n)/m, [
  '\tif db.actor and self.runtime_weight_limits_spawn ~= self.spawn_frame then',
  '\t\tself.runtime_weight_limits_spawn = self.spawn_frame',
  '\t\truntime_weight_limits.restore()',
  '\tend',
])
const menu = addHook('actor_menu.script', /^function actor_menu_mode\(mode\)(\r?\n)/m, [
  '\tif mode < 10 then weight_limits_ui.menu_mode(mode) end'
])

fs.mkdirSync(dist, { recursive: true })
const stage = fs.mkdtempSync(path.join(dist, 'runtime-weight-limits-'))
try {
  function write (name, data) {
    const file = path.join(stage, 'gamedata', name)
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, data)
  }
  write('scripts/bind_stalker.script', binder)
  write('scripts/actor_menu.script', menu)
  for (const file of ['runtime_weight_limits.script', 'weight_limits_ui.script']) {
    write(`scripts/${file}`, fs.readFileSync(path.join(source, file)))
  }
  write('configs/ui/weight_limits_ui.xml', fs.readFileSync(path.join(source, 'weight_limits_ui.xml')))

  const stagedZip = path.join(stage, path.basename(zip))
  execFileSync(path.join(process.env.SystemRoot, 'System32', 'tar.exe'),
    ['-a', '-c', '-f', stagedZip, 'gamedata'], { cwd: stage })
  fs.renameSync(stagedZip, zip)
  console.log(zip)
} finally {
  fs.rmSync(stage, { recursive: true })
}
