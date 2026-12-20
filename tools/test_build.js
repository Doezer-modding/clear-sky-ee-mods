// Each generated script must equal the game's original plus the three inserted blocks, nothing else.
const assert = require('assert')
const { built } = require('../build-last-save')
for (const { mod, text, out, ext, xml } of built) {
  const o = text.replace(/\r\n/g, '\n'), n = out.replace(/\r\n/g, '\n')
  assert(n.includes(`or "${ext}"`), mod + ': extension literal missing')
  // remove the inserted blocks, the original must come back
  const back = n
    .replace(/-- Last Save Main Menu:[\s\S]*?(?=class "main_menu")/, '')
    .replace('pcall(lsmm_startup)\n\t', '')
    .replace(/if dik == DIK_keys\.DIK_RETURN and lsmm_enter\(self\) then\n\s*return true\n\s*end\n\s*/, '')
  assert.strictEqual(back, o, mod + ': differs from the original beyond the inserted blocks')
  assert.strictEqual(out.includes('\r\n'), text.includes('\r\n'), mod + ': line endings changed')
  for (const { name, before, after } of xml) {
    // the only change is one btn_lastsave line moving to the top of its section
    const b = before.split('\r\n'), a = after.split('\r\n')
    assert.strictEqual(a.length, b.length, name + ': line count changed')
    assert.deepStrictEqual([...a].sort(), [...b].sort(), name + ': more than a move')
    const i = a.findIndex((l, k) => l !== b[k])
    assert(/<menu_main_last_save/.test(a[i - 1]) && /btn_lastsave/.test(a[i]), name + ': not first in section')
    assert.strictEqual(after.includes('\r\n'), before.includes('\r\n'))
  }
  console.log('OK  ', mod, ext, xml.length + ' xml')
}
