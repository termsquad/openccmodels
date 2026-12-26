import { isDeepStrictEqual as same } from 'node:util'

export type Settings = Record<string, any>
export type Snapshot = {
  Providers: { Models: string[] | null; Stale: boolean; Disabled: boolean; Keyring: boolean }[]
  Sessions: Record<
    string,
    { Model: string; NativeOnly?: boolean; NativeTurn: boolean; Verified: boolean }
  >
  OmitUnsignedThinking?: boolean
  Frozen: boolean
  Available: boolean[]
  PID: number
}
export const names = ['Anthropic', 'CheaperInference', 'Command Code']
export const codes = ['native', 'ci', 'cc']
export function providerSlot(input: string, slots: number[]) {
  const value = input.trim().toLowerCase()
  return slots.find(
    (i) => value === String(i) || value === names[i].toLowerCase() || value === codes[i],
  )
}

export function rows(data: Snapshot) {
  return [1, 2].flatMap((i) =>
    data.Available[i]
      ? (data.Providers[i].Models ?? []).map((id) => ({
          model: 'occ/' + codes[i] + '/' + id,
          label: names[i] + ' · ' + id,
        }))
      : [],
  )
}

export function merge(base: Settings, own: Settings) {
  const result = { ...base, ...own }
  if (own.env) result.env = { ...base.env, ...own.env }
  return result
}

// Revert only keys that the installer actually changed.
export function restore(current: Settings, before: Settings, installed: Settings): Settings {
  const result = { ...current }
  for (const k of Object.keys(installed)) {
    if (same(before[k], installed[k])) continue
    if (k === 'env') {
      result.env = restore(current.env ?? {}, before.env ?? {}, installed.env)
      if (!before.env && !Object.keys(result.env).length) delete result.env
      continue
    }
    if (!same(current[k], installed[k])) throw Error('Configuration changed. Removal paused.')
    if (k in before) result[k] = before[k]
    else delete result[k]
  }
  return result
}

export function parseCommand(args: string): [string, number] {
  if (!args) return ['status', 0]
  const match = /^(refresh|connect|disconnect|disable|enable) (ci|cc)$/.exec(args)
  if (!match) throw Error('Use /providers for help.')
  return [match[1], codes.indexOf(match[2])]
}

export type Speed = { Tokens: number; TPS: number }
export function render(input: Settings, speed?: Speed) {
  const id = String(input.model?.id ?? 'unknown').replace(/[^a-zA-Z0-9._:/-]/g, '')
  const [, code, external] = /^occ\/(ci|cc)\/(.+)$/.exec(id) ?? []
  const provider = code
    ? names[codes.indexOf(code)]
    : id.startsWith('claude-')
      ? 'Anthropic'
      : 'Unknown'
  const parts = [provider, external ?? id]
  const ctx = input.context_window ?? {}
  if (
    speed &&
    speed.Tokens === ctx.total_output_tokens &&
    Number.isFinite(speed.TPS) &&
    speed.TPS > 0
  ) {
    // Use the terminal foreground at different densities so light themes work too.
    const cells = Math.min(10, speed.TPS / 50)
    const full = Math.floor(cells)
    const fraction = cells - full
    const shade = fraction >= 0.75 ? '▓' : fraction >= 0.25 ? '▒' : ''
    const bar = ('█'.repeat(full) + shade).padEnd(10, '░')
    const rate =
      speed.TPS < 0.1
        ? '<0.1'
        : '~' + (speed.TPS < 10 ? speed.TPS.toFixed(1) : Math.round(speed.TPS))
    parts.push(bar + ' ' + rate + ' TPS')
  }
  const u = ctx.current_usage
  if (u) {
    const total = u.input_tokens + u.cache_read_input_tokens + u.cache_creation_input_tokens
    if (Number.isFinite(total) && total > 0)
      parts.push(Math.round((100 * u.cache_read_input_tokens) / total) + '% cache')
  }
  const { total_input_tokens: received, total_output_tokens: generated } = ctx
  if ([received, generated].every((n) => Number.isSafeInteger(n) && n >= 0))
    parts.push(received + ' tokens in / ' + generated + ' tokens out')
  return parts.join(' · ')
}
