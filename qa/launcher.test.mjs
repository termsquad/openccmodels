import test from 'node:test'
import assert from 'node:assert/strict'
import { launchArgs } from '../dist/launcher.js'

test('launcher preserves ordinary arguments and settings while pinning transport', () => {
  const ordinary = ['--resume', 'session-id', '-p', 'one two', '--', '--settings']
  const result = launchArgs(ordinary, ['occ/ci/shared'], { NO_PROXY: 'internal' })
  assert.deepEqual(result.slice(2), ordinary)
  assert.equal(result[0], '--settings')
  const settings = JSON.parse(result[1])
  assert.equal(settings.env.ANTHROPIC_BASE_URL, 'https://127.0.0.1:19003')
  assert.equal(settings.env.CLAUDE_CODE_USE_BEDROCK, '0')
  assert.equal(settings.env.CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE, '1')
  assert.ok(settings.env.NO_PROXY.includes('internal'))
  assert.equal(settings.modelOverrides['occ/ci/shared'], 'occ/ci/shared')
  assert.equal(settings.env.ANTHROPIC_API_KEY, undefined)
  const custom = launchArgs(
    ['--settings', '{"theme":"dark","env":{"MY_OPTION":"1"}}', '--continue'],
    [],
    {},
  )
  assert.equal(JSON.parse(custom[1]).theme, 'dark')
  assert.equal(JSON.parse(custom[1]).env.MY_OPTION, '1')
  assert.deepEqual(custom.slice(2), ['--continue'])
  assert.deepEqual(
    launchArgs(['--settings={}', '--setting-sources=user,project', '/model'], [], {}).slice(2),
    ['--setting-sources=user,project', '/model'],
  )
  for (const flags of [
    ['--settings'],
    ['--settings', 'bad'],
    ['--settings', '{"env":{"CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE":"0"}}'],
    ['--settings=broken'],
    ['--setting-sources=project'],
    ['--settings', './personal.json'],
    ['--settings', '{"env":{"CLAUDE_CONFIG_DIR":"/tmp/alternate"}}'],
    ['--settings', '{}', '--settings', '{}'],
    ['--settings', '{"env":{"ANTHROPIC_BASE_URL":"https://other.invalid"}}'],
  ])
    assert.throws(() => launchArgs(flags, [], {}))
})
