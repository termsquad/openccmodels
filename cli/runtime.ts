import { readFileSync, writeFileSync, renameSync } from 'node:fs'

import { request } from 'node:https'

import { setTimeout as wait } from 'node:timers/promises'
import { randomUUID } from 'node:crypto'
import type { Settings, Snapshot } from './config.js'

import { dir, startGateway } from './platform.js'
export { guard, dir, settings, cli, node, run } from './platform.js'
export function json(file: string) {
  return JSON.parse(readFileSync(file, 'utf8'))
}
export function write(file: string, data: unknown) {
  const temp = file + '.' + randomUUID()
  writeFileSync(temp, JSON.stringify(data, null, 2) + '\n', { mode: 0o600, flag: 'wx' })
  renameSync(temp, file)
}
export function control<T = Snapshot>(Op: string, extra: Settings = {}): Promise<T> {
  return new Promise((resolve, reject) => {
    const req = request(
      {
        host: '127.0.0.1',
        port: 19003,
        path: '/control',
        method: 'POST',
        ca: readFileSync(dir + '/service.crt'),
        cert: readFileSync(dir + '/control.crt'),
        key: readFileSync(dir + '/control.key'),
        agent: false,
        timeout: Op === 'speed' ? 250 : 18000,
      },
      (res) => {
        let text = ''
        res.on('data', (chunk) => (text += chunk))
        res.on('end', () => {
          if (res.statusCode !== 200) return reject(Error('Request refused by the gateway.'))
          try {
            resolve(JSON.parse(text))
          } catch {
            reject(Error('Invalid gateway reply.'))
          }
        })
      },
    )
    req.on('timeout', () => req.destroy())
    req.on('error', () => reject(Error('Gateway unavailable.')))
    req.end(JSON.stringify({ Op, ...extra }))
  })
}
export async function ensure() {
  try {
    return await control('status')
  } catch {}
  const meta = json(dir + '/install.json')
  startGateway(meta.service)
  for (let n = 0; n < 40; n++) {
    await wait(75)
    try {
      return await control('status')
    } catch {}
  }
  throw Error('Cannot start the local gateway.')
}
