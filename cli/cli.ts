#!/usr/bin/env node
import { privatePair, selectProfile } from './platform.js'
import { existsSync, readFileSync } from 'node:fs'
import { type Speed, codes, names, parseCommand, render } from './config.js'
import { control, dir, ensure, guard, json } from './runtime.js'
import { line, setup, syncPicker } from './install.js'
async function main() {
  process.umask(0o077)
  const [, , op, args = ''] = process.argv
  if (op === '--version' || op === '-v') {
    console.log(JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version)
    return
  }
  if (!op || op === '--help' || op === '-h') {
    console.log('OpenCCModels\n  npx openccmodels setup\n  occ\n  npx openccmodels uninstall')
    return
  }
  guard()
  if (op !== 'setup' && existsSync(dir + '/install.json')) selectProfile()
  switch (op) {
    case 'setup':
      return setup()
    case 'uninstall':
      if (existsSync(dir + '/install.json')) await (await import('./retire.js')).retire()
      return
    case 'render': {
      const input = JSON.parse(readFileSync(0, 'utf8'))
      const Session = input.session_id,
        Model = input.model?.id
      let speed: Speed | undefined
      if (Session && Model && input.context_window?.total_output_tokens > 0) {
        speed = await control<Speed>('speed', { Session, Model }).catch(() => undefined)
      }
      console.log(render(input, speed))
      return
    }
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
      if (privatePair && Slot === 2)
        throw Error('Request refused. Command Code is outside this validation.')
      if (action === 'connect') {
        console.log(
          names[Slot] +
            ' · Run occ in a private terminal.\n' +
            'Choose ' +
            names[Slot] +
            ' and use the hidden prompt. Return here and run /providers.\n' +
            (privatePair
              ? 'Never paste a key into Claude Code.'
              : 'Offline test only. Use synthetic keys. Never paste a key into Claude Code.'),
        )
        return
      }
      const data = await control(action === 'status' ? 'catalog' : action, { Slot })
      if (!data.Frozen) syncPicker(data)
      // Only public menu fields may cross into the mod.
      const providers = (privatePair ? [1] : [1, 2]).map((i) => {
        const p = data.Providers[i]
        return {
          name: names[i],
          code: codes[i],
          status: p.Disabled ? 'Disabled' : data.Available[i] ? 'Connected' : 'Not connected',
          count: data.Available[i] ? (p.Models?.length ?? 0) : 0,
          stale: p.Stale,
        }
      })
      if (action === 'status') console.log(JSON.stringify(providers))
      else {
        const p = providers[Slot - 1]
        console.log(
          p.name +
            ' · ' +
            p.status +
            (action === 'refresh' ? ' · Catalog refreshed' : '') +
            (p.count ? ' · ' + p.count + ' available in /model' : ''),
        )
      }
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
