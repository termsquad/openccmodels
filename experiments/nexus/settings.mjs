// Invoke the pinned CLI's configuration builders. Never install a Nexus profile.
import { buildFireworksProviderEnv } from './lib/harnesses/claude/core.mjs'
import { withFireconnectModelPicker } from './lib/harnesses/claude/settings-model-picker.mjs'
import { writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const env = buildFireworksProviderEnv({}, {
  apiKey: 'mock-fireworks-only', useApiKeySentinel: false, telemetryHeaders: []
})
assert.equal(env.ANTHROPIC_BASE_URL, 'https://api.fireworks.ai/inference')
assert.match(env.ANTHROPIC_CUSTOM_HEADERS, /X-Fireworks-Api-Key: mock-fireworks-only/i)
assert(!env.ANTHROPIC_API_KEY && !env.ANTHROPIC_AUTH_TOKEN)
const { modelPicker } = withFireconnectModelPicker({}, ['glm-latest'])
assert(!modelPicker.replaceBuiltInOptions)
assert(modelPicker.options.some(row => row.model.startsWith('glm-latest')))
writeFileSync(process.env.work + '/fixture.json', JSON.stringify({
  modelPicker, headers: env.ANTHROPIC_CUSTOM_HEADERS
}))
