import { release } from 'node:os'
import * as linux from './linux.js'

// WSL shares the Linux kernel API but needs independent host-boundary tests.
export function target(os: string, kernel: string) {
  if (os === 'linux' && /microsoft/i.test(kernel)) return 'wsl'
  return os
}
export function guard() {
  const name = target(process.platform, release())
  if (name !== 'linux' || process.arch !== 'x64')
    throw Error('Unsupported platform. This build requires a Linux x64 test guest.')
  linux.guard()
}
export const {
  privatePair,
  checkPairShell,
  selectProfile,
  launcherPath,
  originalCLI,
  installLauncher,
  checkLauncher,
  removeLauncher,
  execOriginal,
  dir,
  settings,
  cli,
  node,
  run,
  startGateway,
  stopGateway,
  profile,
  checkPlatform,
  useKeyring,
  service,
  provisionService,
} = linux
