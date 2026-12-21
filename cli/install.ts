import {
  readSync,
  cpSync,
  existsSync,
  mkdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { fileURLToPath } from 'node:url'
import { createInterface } from 'node:readline/promises'
import { stdin, stdout } from 'node:process'
import { isDeepStrictEqual as same } from 'node:util'
import { merge, restore, rows, type Settings, type Snapshot } from './config.js'
import {
  cli,
  control,
  dir,
  ensure,
  home,
  json,
  node,
  provisionService,
  run,
  service,
  settings,
  systemctl,
  write,
} from './runtime.js'

const meta = dir + '/install.json'
const root = fileURLToPath(new URL('../', import.meta.url))
const market = 'openccmodels-local'
export async function ask(prompt: string) {
  if (!stdin.isTTY || !stdout.isTTY) throw Error('Use an independent interactive terminal.')
  const term = createInterface({ input: stdin, output: stdout })
  try {
    return (await term.question(prompt)).trim()
  } finally {
    term.close()
  }
}
function secret() {
  if (!stdin.isTTY || !stdout.isTTY) throw Error('Interactive terminal required.')
  stdin.pause()
  stdin.setRawMode(true)
  stdout.write('API key (hidden): ')
  try {
    let value = ''
    const buf = Buffer.alloc(1)
    const pause = new Int32Array(new SharedArrayBuffer(4))
    for (;;) {
      try {
        if (readSync(0, buf, 0, 1, null) !== 1) break
      } catch (e: any) {
        if (e.code !== 'EAGAIN') throw e
        Atomics.wait(pause, 0, 0, 20)
        continue
      }
      const ch = buf.toString()
      buf.fill(0)
      if (ch === '\r' || ch === '\n') return value
      if (ch === '\u0003' || ch === '\u0004') throw Error('Cancelled.')
      if (ch === '\u007f') {
        value = value.slice(0, -1)
        continue
      }
      if (!/^[!-~]$/.test(ch) || value.length >= 4096) throw Error('Invalid input.')
      value += ch
    }
    throw Error('Input closed.')
  } finally {
    stdin.setRawMode(false)
    stdin.pause()
    stdout.write('\n')
  }
}

function profile(before: Settings) {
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

export function syncPicker(data: Snapshot) {
  const m = json(meta),
    current = json(settings)
  if (!same(current.modelPicker, m.installed.modelPicker))
    throw Error('Picker changed. Resolve conflicts first.')
  const previous = m.before.modelPicker ?? {}
  const options = [...(previous.options ?? []), ...rows(data)]
  const modelPicker = { ...previous, options }
  if (!same(current.modelPicker, modelPicker)) {
    write(settings, { ...current, modelPicker })
    write(meta, { ...m, installed: { ...m.installed, modelPicker } })
  }
}
export function line(enabled: boolean) {
  const m = json(meta),
    current = json(settings)
  if (!same(current.statusLine, m.installed.statusLine)) throw Error('Status line changed.')
  if (enabled && !m.statusConsent) throw Error('Run setup to approve replacing your status line.')
  const statusLine = enabled
    ? { type: 'command', command: node + ' ' + cli + ' render' }
    : m.before.statusLine
  write(settings, { ...current, statusLine })
  write(meta, { ...m, installed: { ...m.installed, statusLine }, line: enabled })
}

function installPlugin() {
  const base = dir + '/market'
  mkdirSync(base + '/.claude-plugin', { recursive: true })
  cpSync(root + 'plugin', base + '/plugin', { recursive: true })
  const js = base + '/plugin/hooks/register.js'
  writeFileSync(js, readFileSync(js, 'utf8').replace('__NODE__', node).replace('__CLI__', cli))
  write(base + '/.claude-plugin/marketplace.json', {
    name: market,
    owner: { name: 'TermSquad' },
    plugins: [{ name: 'openccmodels', source: './plugin', description: 'Local providers' }],
  })
  run('claude', 'plugin', 'marketplace', 'add', base)
  run('claude', 'plugin', 'install', 'openccmodels@' + market, '--scope', 'user')
}
function removePlugin() {
  run('claude', 'plugin', 'uninstall', 'openccmodels@' + market, '--scope', 'user')
  run('claude', 'plugin', 'marketplace', 'remove', market)
}

export async function setup() {
  if (!run('claude', '--version').startsWith('2.1.354 '))
    throw Error('Unsupported Claude Code version.')
  run('bwrap', '--version')
  run('socat', '-V')
  if (
    existsSync('/etc/claude-code') ||
    existsSync('.claude/settings.json') ||
    existsSync('.claude/settings.local.json')
  ) {
    throw Error('Existing policy or project settings require review.')
  }
  if (!existsSync(meta)) {
    const before = existsSync(settings) ? json(settings) : {}
    const own = profile(before)
    if (
      existsSync(dir) ||
      existsSync(service) ||
      before.sandbox ||
      before.hooks ||
      before.modelPicker?.replace ||
      Object.keys(own.env).some((k) => k in (before.env ?? {}))
    )
      throw Error('Existing configuration conflicts with setup.')
    const statusConsent =
      !before.statusLine || (await ask('Replace your current status line? [y/N] ')) === 'y'
    mkdirSync(dir, { recursive: true, mode: 0o700 })
    let plugin = false,
      serviceCreated = false
    try {
      cpSync(root + 'dist', dir + '/dist', { recursive: true })
      write(dir + '/package.json', { type: 'module' })
      for (const name of ['client', 'service', 'control'])
        run(
          'openssl',
          'req',
          '-x509',
          '-newkey',
          'ec',
          '-pkeyopt',
          'ec_paramgen_curve:prime256v1',
          '-nodes',
          '-days',
          '365',
          '-subj',
          '/CN=' + name,
          '-addext',
          'subjectAltName=IP:127.0.0.1',
          '-keyout',
          dir + '/' + name + '.key',
          '-out',
          dir + '/' + name + '.crt',
        )
      write(dir + '/state.json', { Sessions: {} })
      installPlugin()
      plugin = true
      const base = json(settings)
      const installed = merge(base, own)
      serviceCreated = provisionService()
      write(meta, {
        before: base,
        installed,
        statusConsent,
        service: serviceCreated,
        originalPluginKeys: ['enabledPlugins', 'extraKnownMarketplaces'].filter((k) => k in before),
      })
      await ensure()
      write(settings, installed)
      if (statusConsent) line(true)
    } catch (e) {
      if (serviceCreated) run(systemctl, '--user', 'disable', '--now', 'openccmodels.service')
      if (existsSync(service)) rmSync(service)
      if (plugin) removePlugin()
      write(settings, before)
      rmSync(dir, { recursive: true })
      throw e
    }
  }
  const state = await ensure()
  if (state.Frozen) throw Error('Removal pending. Run uninstall to continue or cancel.')
  const m = json(meta)
  if (!m.statusConsent && (await ask('Replace your current status line? [y/N] ')) === 'y') {
    write(meta, { ...m, statusConsent: true })
    line(true)
  }
  console.log(
    'Offline laboratory only. Use synthetic credentials. Switching providers can share previous context.',
  )
  for (;;) {
    const type = await ask(
      'Configure ci (CheaperInference), cc (Command Code), or press Enter to finish: ',
    )
    if (!type) break
    if (!['ci', 'cc'].includes(type)) continue
    console.log(
      type === 'ci'
        ? 'CheaperInference may route internally for the same model.'
        : 'An eligible Provider API plan is required.',
    )
    const Keyring = existsSync('/usr/bin/secret-tool') && !!process.env.DBUS_SESSION_BUS_ADDRESS
    if (!Keyring) {
      if (readFileSync('/proc/swaps', 'utf8').trim().split('\n').length > 1)
        throw Error('Memory-only mode requires swap disabled in this build.')
      console.log('Memory only. Enter credentials again after every gateway restart.')
    }
    const Key = secret()
    if (Key) syncPicker(await control('connect', { Slot: type === 'ci' ? 1 : 2, Key, Keyring }))
  }
  syncPicker(await control('catalog'))
  console.log('Ready. Open claude and use /model.')
}

export async function finish(data: Snapshot) {
  const m = json(meta),
    current = json(settings)
  if (current.model?.startsWith('occ/')) {
    if (m.before.model) current.model = m.before.model
    else delete current.model
  }
  const clean = restore(current, m.before, m.installed)
  await control('purge')
  if (m.service) {
    run(systemctl, '--user', 'disable', '--now', 'openccmodels.service')
    rmSync(service)
    run(systemctl, '--user', 'daemon-reload')
  } else process.kill(data.PID, 'SIGTERM')
  write(settings, clean)
  removePlugin()
  const restored = json(settings)
  for (const key of ['enabledPlugins', 'extraKnownMarketplaces']) {
    if (!m.originalPluginKeys.includes(key) && Object.keys(restored[key] ?? {}).length === 0)
      delete restored[key]
  }
  write(settings, restored)
  rmSync(dir, { recursive: true })
}
