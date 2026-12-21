import { existsSync, readFileSync, mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { homedir, networkInterfaces } from 'node:os'
import { execFileSync, spawn, spawnSync } from 'node:child_process'
import type { Settings } from './config.js'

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
    process.env.DBUS_SESSION_BUS_ADDRESS ||
    process.env.XDG_RUNTIME_DIR ||
    process.getuid?.() === 0 ||
    !/^\/tmp\/occ\.[a-zA-Z0-9]+\/home$/.test(home) ||
    Object.keys(networkInterfaces()).join() !== 'lo'
  ) {
    throw Error('Activation blocked. Only disposable, offline Linux test profiles are supported.')
  }
}

export function run(bin: string, ...args: string[]) {
  return execFileSync(bin, args, {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    timeout: 20000,
  }).trim()
}

export function checkPlatform() {
  run('bwrap', '--version')
  run('socat', '-V')
  if (
    existsSync('/etc/claude-code') ||
    existsSync('.claude/settings.json') ||
    existsSync('.claude/settings.local.json')
  ) {
    throw Error('Existing policy or project settings require review.')
  }
}
export function useKeyring() {
  const Keyring =
    !lab && existsSync('/usr/bin/secret-tool') && !!process.env.DBUS_SESSION_BUS_ADDRESS
  if (!Keyring) {
    if (readFileSync('/proc/swaps', 'utf8').trim().split('\n').length > 1)
      throw Error('Memory-only mode requires swap disabled in this build.')
    console.log('Memory only. Enter credentials again after every gateway restart.')
  }

  return Keyring
}
export function profile(before: Settings) {
  const identity = [dir, home + '/.local/share/keyrings', home + '/.config/systemd/user']
  const locked = [...identity, home + '/.claude', home + '/.claude.json', '.claude']
  const hook = (op: string) => [
    { hooks: [{ type: 'command', command: node + ' ' + cli + ' ' + op }] },
  ]
  return {
    env: {
      ANTHROPIC_BASE_URL: 'https://127.0.0.1:19003',
      NODE_EXTRA_CA_CERTS: dir + '/service.crt',
      CLAUDE_CODE_CLIENT_CERT: dir + '/client.crt',
      CLAUDE_CODE_CLIENT_KEY: dir + '/client.key',
    },
    permissions: {
      ...before.permissions,
      deny: [
        ...(before.permissions?.deny ?? []),
        ...identity.map((p) => 'Read(/' + p + '/**)'),
        ...locked.map((p) => 'Edit(/' + p + '/**)'),
        'Edit(**/.claude/**)',
      ],
    },
    sandbox: {
      enabled: true,
      failIfUnavailable: true,
      allowUnsandboxedCommands: false,
      enableWeakerNetworkIsolation: false,
      enableWeakerNestedSandbox: false,
      allowNestedUserNamespaces: false,
      autoAllowBashIfSandboxed: false,
      filesystem: { denyRead: identity, denyWrite: locked },
      network: {
        allowedDomains: [],
        allowAllUnixSockets: false,
        allowLocalBinding: false,
        strictAllowlist: true,
      },
    },
    hooks: { SessionStart: hook('start'), PostModelSwitch: hook('selection') },
  }
}

export function provisionService() {
  if (
    lab ||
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

export function startGateway(managed: boolean) {
  if (managed) run(systemctl, '--user', 'start', 'openccmodels.service')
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
}
export function stopGateway(managed: boolean, pid: number) {
  if (managed) {
    run(systemctl, '--user', 'disable', '--now', 'openccmodels.service')
    rmSync(service)
    run(systemctl, '--user', 'daemon-reload')
  } else process.kill(pid, 'SIGTERM')
}
