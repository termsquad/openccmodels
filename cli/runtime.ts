import { readFileSync, writeFileSync, renameSync, existsSync, mkdirSync } from 'node:fs'
import { execFileSync, spawn, spawnSync } from 'node:child_process'
import { request } from 'node:https'
import { homedir, networkInterfaces } from 'node:os'
import { setTimeout as wait } from 'node:timers/promises'
import { randomUUID } from 'node:crypto'
import type { Settings, Snapshot } from './config.js'

export const home = homedir()
export const dir = home + '/.local/share/openccmodels'
export const settings = home + '/.claude/settings.json'
export const service = home + '/.config/systemd/user/openccmodels.service'
export const cli = dir + '/dist/cli.js'
export const systemctl = '/usr/bin/systemctl'
export const node = process.execPath
export const lab = false

export function guard() {
  if (
    !lab ||
    process.getuid?.() === 0 ||
    !/^\/tmp\/occ\.[a-zA-Z0-9]+\/home$/.test(home) ||
    Object.keys(networkInterfaces()).join() !== 'lo'
  ) {
    throw Error('Activation blocked. Only disposable, offline Linux test profiles are supported.')
  }
}
export function json(file: string) {
  return JSON.parse(readFileSync(file, 'utf8'))
}
export function write(file: string, data: unknown) {
  const temp = file + '.' + randomUUID()
  writeFileSync(temp, JSON.stringify(data, null, 2) + '\n', { mode: 0o600, flag: 'wx' })
  renameSync(temp, file)
}
export function run(bin: string, ...args: string[]) {
  return execFileSync(bin, args, {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    timeout: 20000,
  }).trim()
}
export function control(Op: string, extra: Settings = {}): Promise<Snapshot> {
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
        timeout: 18000,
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
export function provisionService() {
  if (
    !existsSync(systemctl) ||
    spawnSync(systemctl, ['--user', 'show-environment'], { stdio: 'ignore' }).status !== 0
  )
    return false
  mkdirSync(home + '/.config/systemd/user', { recursive: true })
  const unit = [
    '[Unit]',
    'Description=OpenCCModels',
    '[Service]',
    'ExecStart=' + dir + '/dist/gateway ' + dir,
    'Restart=on-failure',
    'LimitCORE=0',
    '[Install]',
    'WantedBy=default.target',
    '',
  ].join('\n')
  writeFileSync(service, unit, { flag: 'wx', mode: 0o600 })
  run(systemctl, '--user', 'daemon-reload')
  run(systemctl, '--user', 'enable', '--now', 'openccmodels.service')
  return true
}
export async function ensure() {
  try {
    return await control('status')
  } catch {}
  const meta = json(dir + '/install.json')
  if (meta.service) run(systemctl, '--user', 'start', 'openccmodels.service')
  else {
    const child = spawn(dir + '/dist/gateway', [dir], {
      detached: true,
      cwd: dir,
      stdio: 'ignore',
      env: {
        HOME: home,
        PATH: '/usr/bin:/bin',
        DBUS_SESSION_BUS_ADDRESS: process.env.DBUS_SESSION_BUS_ADDRESS,
        XDG_RUNTIME_DIR: process.env.XDG_RUNTIME_DIR,
      },
    })
    child.unref()
  }
  for (let n = 0; n < 40; n++) {
    await wait(75)
    try {
      return await control('status')
    } catch {}
  }
  throw Error('Cannot start the local gateway.')
}
