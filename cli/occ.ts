#!/usr/bin/env node
import { checkPairShell, guard, selectProfile } from './platform.js'
import { ensure } from './runtime.js'
import { providerMenu } from './install.js'

if (
  process.argv.length !== 2 ||
  !process.stdin.isTTY ||
  !process.stdout.isTTY ||
  !process.stderr.isTTY
) {
  console.error('Run occ without arguments in a private terminal.')
  process.exit(1)
}
try {
  guard()
  checkPairShell()
  selectProfile()
  await providerMenu(await ensure())
} catch {
  // Never print control responses, terminal input or arbitrary exception details.
  console.error('Could not finish provider setup. Check the gateway and provider access.')
  process.exitCode = 1
}
