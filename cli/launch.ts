#!/usr/bin/env node
import { guard, checkPairShell, dir, execOriginal, selectProfile } from './platform.js'
import { json } from './runtime.js'
import { launchArgs } from './launcher.js'

try {
  guard()
  checkPairShell()
  selectProfile()
  const meta = json(dir + '/install.json')
  const models = (meta.installed.modelPicker?.options ?? [])
    .map((o: any) => o.model)
    .filter((m: unknown) => typeof m === 'string' && m.startsWith('occ/'))
  const args = process.argv.slice(2)
  execOriginal(
    meta.original,
    args.length === 1 && ['--version', '-v', '--help', '-h'].includes(args[0])
      ? args
      : launchArgs(args, models, process.env),
  )
} catch {
  console.error(
    'OpenCCModels blocked launch. Check the original CLI, settings and routing options.',
  )
  process.exitCode = 1
}
