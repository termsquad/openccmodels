import { profile } from './platform.js'

// Only merge settings the caller already put on the command line. Inlining
// file contents could expose secrets in the process list.
export function launchArgs(args: string[], models: string[], env: NodeJS.ProcessEnv) {
  const rest = [...args]
  let input: any = {}
  let found = false
  for (let i = 0; i < rest.length && rest[i] !== '--'; i++) {
    const flag = rest[i]
    if (flag === '--setting-sources' || flag.startsWith('--setting-sources=')) {
      const sources = flag.includes('=') ? flag.split('=')[1] : rest[++i]
      if (!sources?.split(',').includes('user')) throw Error()
    }
    if (flag !== '--settings' && !flag.startsWith('--settings=')) continue
    if (found) throw Error()
    found = true
    const raw = flag === '--settings' ? rest[i + 1] : flag.slice('--settings='.length)
    if (!raw?.trimStart().startsWith('{')) throw Error()
    input = JSON.parse(raw)
    rest.splice(i--, flag === '--settings' ? 2 : 1)
  }
  const route: Record<string, string> = { ...profile({}).env }
  // A retry without prior reasoning would silently change the conversation.
  route.CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE = '1'
  for (const id of [
    'BEDROCK',
    'MANTLE',
    'VERTEX',
    'FOUNDRY',
    'ANTHROPIC_AWS',
    'ANTHROPIC_GOOGLE_CLOUD',
  ])
    route['CLAUDE_CODE_USE_' + id] = '0'
  const vars = input.env === undefined ? {} : input.env
  const overrides = input.modelOverrides === undefined ? {} : input.modelOverrides
  for (const field of [vars, overrides]) {
    if (
      !field ||
      typeof field !== 'object' ||
      Array.isArray(field) ||
      Object.values(field).some((v) => typeof v !== 'string')
    )
      throw Error()
  }
  if ('CLAUDE_CONFIG_DIR' in vars) throw Error()
  for (const [k, v] of Object.entries(route)) if (k in vars && vars[k] !== v) throw Error()
  const bypass = [
    vars.NO_PROXY,
    vars.no_proxy,
    env.NO_PROXY,
    env.no_proxy,
    'localhost',
    '127.0.0.1',
  ]
    .filter(Boolean)
    .join(',')
  for (const id of [
    'claude-sonnet-4-6',
    'claude-sonnet-5-6',
    'claude-opus-4-6',
    'claude-haiku-4-5-20251001',
    ...models,
  ]) {
    if (id in overrides && overrides[id] !== id) throw Error()
    overrides[id] = id
  }
  const settings = {
    ...input,
    env: { ...vars, ...route, NO_PROXY: bypass, no_proxy: bypass },
    modelOverrides: overrides,
  }
  return ['--settings', JSON.stringify(settings), ...rest]
}
