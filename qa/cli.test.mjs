import test from 'node:test'
import assert from 'node:assert/strict'
import { render, rows, merge, restore, parseCommand } from '../dist/config.js'

test('picker preserves native options and names duplicate models separately', () => {
  const snapshot = {
    Available: [true, true, true],
    Providers: [{}, { Models: ['shared'] }, { Models: ['shared'] }],
  }
  const opts = rows(snapshot)
  assert.deepEqual(
    opts.map((x) => x.model),
    ['occ/ci/shared', 'occ/cc/shared'],
  )
  snapshot.Available[1] = false
  assert.deepEqual(
    rows(snapshot).map((x) => x.model),
    ['occ/cc/shared'],
  )
})
test('installation is repeatable and restoration preserves unrelated edits', () => {
  const old = { theme: 'light', env: { EDITOR: 'vim' }, statusLine: { command: 'original' } }
  const own = {
    env: { ANTHROPIC_BASE_URL: 'https://127.0.0.1' },
    statusLine: { command: 'custom' },
  }
  const next = merge(old, own)
  assert.deepEqual(merge(next, own), next)
  assert.deepEqual(restore({ ...next, theme: 'dark' }, old, next), { ...old, theme: 'dark' })
  assert.throws(() => restore({ ...next, statusLine: { command: 'changed' } }, old, next))
})
test('commands use a fixed vocabulary and never accept keys', () => {
  assert.deepEqual(parseCommand('refresh ci'), ['refresh', 1])
  assert.throws(() => parseCommand('connect ci value'))
  assert.throws(() => parseCommand('model ci'))
})
test('status line uses only measured context and cache reads', () => {
  const text = render({
    model: { id: 'occ/ci/shared' },
    context_window: {
      used_percentage: 40,
      current_usage: {
        input_tokens: 1,
        cache_creation_input_tokens: 1,
        cache_read_input_tokens: 8,
      },
    },
  })
  assert.match(text, /CheaperInference.*shared.*40%.*80% cache/)
  assert.doesNotMatch(text, /TPS|\$/)
})

import { target, guard } from '../dist/platform.js'
test('identify platform boundaries and reject activation outside the test guest', () => {
  for (const [os, kernel, expected] of [
    ['linux', '6.8', 'linux'],
    ['darwin', '24', 'darwin'],
    ['linux', '6.6-microsoft-standard-WSL2', 'wsl'],
    ['win32', '10', 'win32'],
  ])
    assert.equal(target(os, kernel), expected)
  assert.throws(guard)
})

import { home, settings, profile, dir } from '../dist/linux.js'
test('profile paths are outside uninstall scope and covered by tool deny rules', () => {
  const dedicated = home + '/.local/share/openccmodels-claude'
  assert.equal(settings, dedicated + '/settings.json')
  assert.ok(!settings.startsWith(dir + '/'))
  const rules = profile({})
  for (const root of [dedicated, home + '/.claude']) {
    assert.ok(rules.sandbox.filesystem.denyRead.includes(root))
    assert.ok(rules.permissions.deny.includes('Read(/' + root + '/**)'))
  }
})
