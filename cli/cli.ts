#!/usr/bin/env node
import { selectProfile } from './platform.js'
import { existsSync, readFileSync } from 'node:fs'
import { codes, names, parseCommand, render } from './config.js'
import { control, dir, ensure, guard, json } from './runtime.js'
import { line, setup, syncPicker } from './install.js'
async function main() {
  process.umask(0o077)
  guard()
  const [, , op, args = ''] = process.argv
  if (op !== 'setup' && existsSync(dir + '/install.json')) selectProfile()
  switch (op) {
    case 'setup':
      return setup()
    case 'uninstall':
      if (existsSync(dir + '/install.json')) await (await import('./retire.js')).retire()
      return
    case 'render':
      console.log(render(JSON.parse(readFileSync(0, 'utf8'))))
      return
    case 'prepare':
    case 'selection': {
      const row = JSON.parse(readFileSync(0, 'utf8'))
      const pre = op === 'prepare'
      if (row.hook_event_name !== (pre ? 'PreModelSwitch' : 'PostModelSwitch')) throw Error()
      try {
        await control(op, {
          Session: row.session_id,
          From: row.from_model,
          Model: row.to_model,
          Source: row.source,
          Requested: row.requested_model,
        })
      } catch {
        if (pre) {
          console.error('OpenCCModels could not verify this change. Use the model picker.')
          process.exitCode = 2
        }
      }
      return
    }
    case 'start': {
      const row = JSON.parse(readFileSync(0, 'utf8'))
      if (row.hook_event_name !== 'SessionStart') throw Error()
      const state = await ensure()
      if (state.Frozen) return
      if (row.source === 'startup') {
        await control('start', { Session: row.session_id, Source: row.source, Model: row.model })
      } else if (row.source === 'fork') {
        console.error('OpenCCModels blocks forks and branches. Resume the original session.')
        process.exitCode = 2
        return
      } else if (!Object.hasOwn(state.Sessions, row.session_id)) {
        return
      }
      syncPicker(await control('catalog'))
      return
    }
    case 'providers': {
      const [action, Slot] = parseCommand(args)
      if (action === 'connect') {
        console.log(
          'Use npx openccmodels setup in a separate terminal. Never paste keys into Claude Code.',
        )
        return
      }
      const data = await control(action === 'status' ? 'catalog' : action, { Slot })
      if (!data.Frozen) syncPicker(data)
      console.log('Anthropic · Native subscription (simulated)')
      for (const i of [1, 2]) {
        const p = data.Providers[i]
        const status = p.Disabled ? 'Disabled' : data.Available[i] ? 'Connected' : 'Not connected'
        console.log(
          names[i] + ' (' + codes[i] + ') · ' + status + (p.Stale ? ' · stale catalog' : ''),
        )
      }
      console.log('/providers connect|enable|disable|disconnect|refresh ci|cc')
      console.log('Use /model to select a model. Switching providers may share previous context.')
      return
    }
    case 'status-line': {
      if (args === 'on' || args === 'off') line(args === 'on')
      console.log(
        'Status line ' +
          (json(dir + '/install.json').line ? 'enabled' : 'disabled') +
          '. Use /status-line on or /status-line off.',
      )
      return
    }
    default:
      throw Error('Use openccmodels setup or openccmodels uninstall.')
  }
}
main().catch((e) => {
  // Do not surface arbitrary subprocess output, request contents or SDK errors.
  console.error(
    e instanceof Error &&
      /^(Activation blocked|Use |Unsupported platform|Unsupported Claude|Existing |Removal pending|Memory-only|Configuration changed|Cannot start|Gateway unavailable|Request refused|Session |No consent|Unresolved)/.test(
        e.message,
      )
      ? e.message.split('\n')[0]
      : 'OpenCCModels could not finish. No automatic fallback.',
  )
  process.exitCode = 1
})
