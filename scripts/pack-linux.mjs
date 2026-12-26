// Build in a clean staging directory so lab binaries and local files cannot leak into npm.
import { execFileSync } from 'node:child_process'
import { chmodSync, copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'

const manifest = JSON.parse(readFileSync('package.json', 'utf8'))
const stage = mkdtempSync(join(tmpdir(), 'openccmodels-'))
const dist = join(stage, 'dist')
try {
  execFileSync('node_modules/.bin/tsc', ['--outDir', dist], { stdio: 'inherit' })
  writeFileSync(join(dist, 'target.js'), 'export const accountBuild = true\n')
  chmodSync(join(dist, 'cli.js'), 0o755)
  execFileSync('go', [
    'build', '-trimpath', '-buildvcs=false', '-ldflags', '-s -w -X main.pairHome=@account',
    '-o', join(dist, 'gateway'), '.',
  ], {
    cwd: 'gateway', stdio: 'inherit',
    env: { ...process.env, GOOS: 'linux', GOARCH: 'amd64', CGO_ENABLED: '0', GOFLAGS: '' },
  })
  for (const file of ['LICENSE', 'README.md', 'plugin/.claude-plugin/plugin.json',
                      'plugin/hooks/hooks.json', 'plugin/hooks/register.js']) {
    mkdirSync(dirname(join(stage, file)), { recursive: true })
    copyFileSync(file, join(stage, file))
  }
  delete manifest.devDependencies
  delete manifest.scripts
  Object.assign(manifest, { private: true, os: ['linux'], cpu: ['x64'] })
  writeFileSync(join(stage, 'package.json'), JSON.stringify(manifest, null, 2) + '\n')
  execFileSync('npm', ['pack', '--ignore-scripts', '--pack-destination', process.cwd()], {
    cwd: stage, stdio: 'inherit',
  })
} finally {
  rmSync(stage, { recursive: true, force: true })
}
