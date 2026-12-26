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
import {
  names,
  providerSlot,
  merge,
  restore,
  rows,
  type Settings,
  type Snapshot,
} from './config.js'
import { cli, control, dir, ensure, json, node, run, settings, write } from './runtime.js'

import {
  checkPairShell,
  privatePair,
  selectProfile,
  profile,
  originalCLI,
  installLauncher,
  removeLauncher,
  checkLauncher,
  checkPlatform,
  useKeyring,
  service,
  provisionService,
  stopGateway,
} from './platform.js'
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
  writeFileSync(
    js,
    readFileSync(js, 'utf8')
      .replace('__NODE__', node)
      .replace('__CLI__', cli)
      .replace(
        'Native subscription (simulated)',
        privatePair ? 'Check subscription with /status' : 'Native subscription (simulated)',
      ),
  )
  write(base + '/.claude-plugin/marketplace.json', {
    name: market,
    owner: { name: 'TermSquad' },
    plugins: [{ name: 'openccmodels', source: './plugin', description: 'Local providers' }],
  })
  run('claude', 'plugin', 'marketplace', 'add', base)
  try {
    run('claude', 'plugin', 'install', 'openccmodels@' + market, '--scope', 'user')
  } catch (e) {
    run('claude', 'plugin', 'marketplace', 'remove', market)
    throw e
  }
}
function removePlugin() {
  const m = existsSync(meta) ? json(meta) : {}
  if (!m.pluginRemoved) {
    run(m.original ?? 'claude', 'plugin', 'uninstall', 'openccmodels@' + market, '--scope', 'user')
    m.pluginRemoved = true
    if (existsSync(meta)) write(meta, m)
  }
  if (!m.marketRemoved) {
    run(m.original ?? 'claude', 'plugin', 'marketplace', 'remove', market)
    if (existsSync(meta)) write(meta, { ...m, marketRemoved: true })
  }
}

export async function setup() {
  checkPairShell()
  const original = originalCLI(existsSync(meta) ? json(meta).original : undefined)
  selectProfile(!existsSync(meta))
  if (!run(original, '--version').startsWith('2.1.354 '))
    throw Error('Unsupported Claude Code version.')
  checkPlatform()
  const firstInstall = !existsSync(meta)
  if (firstInstall) {
    const before = existsSync(settings) ? json(settings) : {}
    const own = profile(before)
    if (
      existsSync(dir) ||
      existsSync(service) ||
      (privatePair &&
        ['env', 'apiKeyHelper', 'forceLoginMethod', 'model', 'modelOverrides'].some(
          (k) => k in before,
        )) ||
      before.sandbox ||
      before.hooks ||
      before.modelPicker?.replace ||
      Object.keys(own.env).some((k) => k in (before.env ?? {}))
    )
      throw Error('Existing configuration conflicts with setup.')
    const statusConsent =
      !before.statusLine || (await ask('Replace your current status line? [y/N] ')) === 'y'
    mkdirSync(dir, { recursive: true, mode: 0o700 })
    let pid = 0
    let launched = false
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
        original,
        before: {
          model: base.model,
          permissions: base.permissions,
          modelPicker: base.modelPicker,
          statusLine: base.statusLine,
          env: base.env ? {} : undefined,
        },
        installed: { ...own, modelPicker: base.modelPicker, statusLine: base.statusLine },
        statusConsent,
        service: serviceCreated,
        originalPluginKeys: ['enabledPlugins', 'extraKnownMarketplaces'].filter((k) => k in before),
      })
      pid = (await ensure()).PID
      write(settings, installed)
      if (statusConsent) line(true)
      installLauncher()
      launched = true
      if (!run('claude', '--version').startsWith('2.1.354 ')) throw Error()
    } catch (e) {
      if (launched) removeLauncher()
      if (pid || serviceCreated) stopGateway(serviceCreated, pid)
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
  if (
    !firstInstall &&
    !m.statusConsent &&
    (await ask('Replace your current status line? [y/N] ')) === 'y'
  ) {
    write(meta, { ...m, statusConsent: true })
    line(true)
  }
  const choice = await ask(
    'When returning to Claude, omit unsigned reasoning from completed turns? ' +
      'Saved history stays intact. [y/n, Enter to keep ' +
      (state.OmitUnsignedThinking ? 'on' : 'off') +
      '] ',
  )
  if (choice === 'y' || choice === 'n')
    await control('thinking', { OmitUnsignedThinking: choice === 'y' })
  syncPicker(await control('catalog'))
  console.log(
    'Anthropic · Native subscription managed by Claude Code' + (privatePair ? '' : ' (simulated)'),
  )
  await providerMenu(state)
  console.log('Ready. Open claude and use /model.')
}

export async function providerMenu(state: Snapshot) {
  if (state.Frozen) throw Error('Removal pending. Run uninstall to continue or cancel.')
  if (!privatePair) console.log('Offline laboratory only. Use synthetic credentials.')
  const slots = privatePair ? [1] : [1, 2]
  console.log('\nOpenCCModels · Providers')
  for (const i of slots) {
    const status = state.Providers[i].Disabled
      ? 'Disabled'
      : state.Available[i]
        ? 'Connected'
        : 'Not connected'
    console.log(i + '. ' + names[i] + ' · ' + status)
  }
  console.log('Switching providers may share previous context and incur charges.')
  for (;;) {
    const answer = await ask('Provider number or name (Enter to exit): ')
    if (!answer) return
    const Slot = providerSlot(answer, slots)
    if (!Slot) {
      console.log('Choose a listed external provider. Claude Code manages Anthropic sign-in.')
      continue
    }
    if (Slot === 1) console.log('CheaperInference may route internally for the same model.')
    else console.log('An eligible Command Code Provider API plan is required.')
    const Keyring = useKeyring()
    if (state.Available[Slot])
      console.log('Enter a replacement key or press Enter to keep the current key.')
    const Key = secret()
    if (!Key) return
    const connected = await control('connect', { Slot, Key, Keyring })
    syncPicker(connected)
    const count = connected.Providers[Slot].Models?.length ?? 0
    console.log(
      names[Slot] + ' connected · ' + count + (count === 1 ? ' model' : ' models') + ' in /model.',
    )
    return
  }
}

export async function finish(data: Snapshot) {
  const m = json(meta),
    current = json(settings)
  checkLauncher()
  // The native picker may replace the validation profile's initial model.
  if (privatePair && current.model !== m.installed.model) delete m.installed.model
  // Check for conflicts before changing either the plugin or the gateway.
  restore(current, m.before, m.installed)
  removePlugin()
  const restored = restore(json(settings), m.before, m.installed)
  if (restored.model?.startsWith('occ/')) {
    if (m.before.model) restored.model = m.before.model
    else delete restored.model
  }
  await control('purge')
  stopGateway(m.service, data.PID)
  for (const key of ['enabledPlugins', 'extraKnownMarketplaces']) {
    if (!m.originalPluginKeys.includes(key) && Object.keys(restored[key] ?? {}).length === 0)
      delete restored[key]
  }
  write(settings, restored)
  removeLauncher()
  rmSync(dir, { recursive: true })
}
