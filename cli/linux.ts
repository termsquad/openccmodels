import {
  accessSync,
  constants,
  chmodSync,
  readlinkSync,
  symlinkSync,
  realpathSync,
  lstatSync,
} from 'node:fs'
import { join, isAbsolute } from 'node:path'
import { existsSync, readFileSync, mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { accountBuild } from './target.js'
import { homedir, networkInterfaces, userInfo } from 'node:os'
import { execFileSync, spawn, spawnSync } from 'node:child_process'
import type { Settings } from './config.js'

export const home = homedir()
export const dir = home + '/.local/share/openccmodels'
// Keep Claude-owned history outside the removable application directory.
export const profileDir = home + '/.local/share/openccmodels-claude'
export const settings = profileDir + '/settings.json'
export const service = home + '/.config/systemd/user/openccmodels.service'
export const cli = dir + '/dist/cli.js'
export const systemctl = '/usr/bin/systemctl'
export const node = process.execPath
export const lab = false
// Bound at build time to a single fresh home, never read from an environment override.
const pairHome: string = ''
export const privatePair = accountBuild || Boolean(pairHome)

function accountHome(path: string) {
  return /^\/home\/[a-zA-Z0-9._-]+$/.test(path) && userInfo().homedir === path
}
export function cleanPair(path: string, bound: string, env: NodeJS.ProcessEnv, swap: boolean) {
  return (
    !swap &&
    (accountBuild ? accountHome(path) : /^\/tmp\/occ\.[a-zA-Z0-9]+\/home$/.test(path) && path === bound) &&
    !Object.keys(env).some((k) => {
      // Setup checks the new launcher with the dedicated profile already selected.
      if (k === 'CLAUDE_CONFIG_DIR' && env[k] === profileDir) return false
      return /^(ANTHROPIC_|CLAUDE_CONFIG_DIR$|CLAUDE_CODE_(USE_|OAUTH|CLIENT_)|CLAUDE_AUTH_|NODE_EXTRA_CA_CERTS$)/.test(
        k,
      )
    })
  )
}

export function checkPairShell() {
  if (
    privatePair &&
    !cleanPair(
      home,
      pairHome,
      process.env,
      readFileSync('/proc/swaps', 'utf8').trim().split('\n').length > 1,
    )
  )
    throw Error('Activation blocked. Use the dedicated profile with no inherited provider settings or active swap.')
}

export function guard() {
  if (
    (!lab && !privatePair) ||
    (privatePair && (lab || realpathSync(home) !== home)) ||
    (accountBuild ? !accountHome(home) : privatePair && home !== pairHome) ||
    process.env.DBUS_SESSION_BUS_ADDRESS ||
    process.env.XDG_RUNTIME_DIR ||
    process.getuid?.() === 0 ||
    (!accountBuild && !/^\/tmp\/occ\.[a-zA-Z0-9]+\/home$/.test(home)) ||
    (lab && Object.keys(networkInterfaces()).join() !== 'lo')
  ) {
    throw Error('Activation blocked. Use an isolated, unprivileged Linux account without a desktop session bus or runtime directory.')
  }
}

// Run before invoking the CLI or loading the session SDK. Never export to the shell.
export function selectProfile(create = false) {
  const marker = profileDir + '/.openccmodels-profile'
  if (create && !lstatSync(profileDir, { throwIfNoEntry: false })) {
    mkdirSync(home + '/.local/share', { recursive: true, mode: 0o700 })
    if (realpathSync(home + '/.local/share') !== home + '/.local/share') throw Error()
    mkdirSync(profileDir, { mode: 0o700 })
    writeFileSync(marker, '1\n', { flag: 'wx', mode: 0o600 })
  }
  const stat = lstatSync(profileDir, { throwIfNoEntry: false })
  if (
    !stat?.isDirectory() ||
    stat.uid !== process.getuid!() ||
    stat.mode & 0o077 ||
    realpathSync(profileDir) !== profileDir ||
    !lstatSync(marker, { throwIfNoEntry: false })?.isFile() ||
    lstatSync(settings, { throwIfNoEntry: false })?.isSymbolicLink()
  )
    throw Error('Existing or missing Claude profile. Setup stopped.')
  process.env.CLAUDE_CONFIG_DIR = profileDir
}

export function run(bin: string, ...args: string[]) {
  return execFileSync(bin, args, {
    encoding: 'utf8',
    stdio: ['ignore', 'pipe', 'pipe'],
    timeout: 20000,
  }).trim()
}

export function checkPlatform() {
  try {
    run('bwrap', '--unshare-user', '--unshare-pid', '--unshare-net', '--ro-bind', '/', '/', '--', '/usr/bin/true')
    run('socat', '-V')
    run('openssl', 'version')
  } catch {
    throw Error('Activation blocked. Check Bubblewrap, unprivileged namespaces, socat and OpenSSL.')
  }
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
    !lab &&
    !privatePair &&
    existsSync('/usr/bin/secret-tool') &&
    !!process.env.DBUS_SESSION_BUS_ADDRESS
  if (!Keyring) {
    if (readFileSync('/proc/swaps', 'utf8').trim().split('\n').length > 1)
      throw Error('Memory-only mode requires swap disabled in this build.')
    console.log('Memory only. Enter credentials again after every gateway restart.')
  }

  return Keyring
}
export function profile(before: Settings) {
  const identity = [
    dir,
    profileDir,
    home + '/.claude',
    home + '/.local/share/keyrings',
    home + '/.config/systemd/user',
  ]
  const locked = [...identity, launcherPath, occ, home + '/.claude.json', '.claude']
  if (privatePair) {
    locked.push(home + '/.local/bin', home + '/.npm')
    if (!accountBuild) {
      for (const name of ['admin', 'original', 'tools', 'node_modules', 'src'])
        locked.push(join(home, '..', name))
    }
  }
  const hook = (op: string) => [
    { hooks: [{ type: 'command', command: node + ' ' + cli + ' ' + op }] },
  ]
  return {
    ...(privatePair ? { forceLoginMethod: 'claudeai', model: 'claude-sonnet-5-6' } : {}),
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
        'Read(/' + home + '/.claude.json)',
        ...locked.map((p) => 'Edit(/' + p + '/**)'),
        'Edit(**/.claude/**)',
        'Edit(/' + launcherPath + ')',
        'Edit(/' + occ + ')',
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
      filesystem: { denyRead: [...identity, home + '/.claude.json'], denyWrite: locked },
      network: {
        allowedDomains: [],
        allowAllUnixSockets: false,
        allowLocalBinding: false,
        strictAllowlist: true,
      },
    },
    hooks: {
      SessionStart: hook('start'),
      PreModelSwitch: hook('prepare'),
      PostModelSwitch: hook('selection'),
    },
  }
}

export function provisionService() {
  if (
    lab ||
    privatePair ||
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

const bin = home + '/.local/bin'
export const launcherPath = bin + '/claude'
const entry = dir + '/dist/launch.js'
const occ = bin + '/occ'
const menu = dir + '/dist/occ.js'

export function originalCLI(installed?: string) {
  if (typeof process.execve !== 'function')
    throw Error('Unsupported platform. Node with execve is required.')
  if (accountBuild && !/^[a-zA-Z0-9_./+-]+$/.test(node))
    throw Error('Unsupported platform. Node needs a simple absolute path for Claude hooks.')
  if (!installed && lstatSync(occ, { throwIfNoEntry: false }))
    throw Error('Existing occ in ~/.local/bin. Setup stopped.')
  let found = false
  for (const path of (process.env.PATH ?? '').split(':')) {
    const candidate = join(path, 'claude')
    if (candidate === launcherPath) {
      if (installed) checkLauncher()
      else if (lstatSync(launcherPath, { throwIfNoEntry: false }))
        throw Error('Existing claude in ~/.local/bin. Setup stopped.')
      found = true
      continue
    }
    if (!existsSync(candidate)) continue
    try {
      accessSync(candidate, constants.X_OK)
    } catch {
      continue
    }
    if (
      !isAbsolute(path) ||
      !found ||
      (installed && installed !== candidate) ||
      realpathSync(candidate) === entry
    )
      break
    return candidate
  }
  throw Error(
    'Unsupported platform. Put an unused ~/.local/bin before the original Claude Code on PATH.',
  )
}

export function installLauncher() {
  mkdirSync(bin, { recursive: true, mode: 0o700 })
  if (
    realpathSync(bin) !== bin ||
    lstatSync(bin).uid !== process.getuid!() ||
    lstatSync(bin).mode & 0o022
  )
    throw Error()
  for (const script of [entry, menu]) {
    const js = readFileSync(script, 'utf8').replace('#!/usr/bin/env node', '#!' + node)
    writeFileSync(script, js)
    chmodSync(script, 0o700)
  }
  symlinkSync(entry, launcherPath)
  try {
    symlinkSync(menu, occ)
  } catch (error) {
    removeLauncher()
    throw error
  }
}
export function checkLauncher() {
  if (readlinkSync(launcherPath) !== entry)
    throw Error('Configuration changed. Launcher replacement detected.')
}
export function removeLauncher() {
  checkLauncher()
  if (lstatSync(occ, { throwIfNoEntry: false })?.isSymbolicLink() && readlinkSync(occ) === menu)
    rmSync(occ)
  rmSync(launcherPath)
}
export function execOriginal(original: string, args: string[]) {
  accessSync(original, constants.X_OK)
  if (!isAbsolute(original) || realpathSync(original) === entry) throw Error()
  process.execve!(original, [original, ...args], process.env as Record<string, string>)
}
