import { spawnSync } from 'node:child_process'
import { isDeepStrictEqual as same } from 'node:util'
import { launcherPath, checkLauncher } from './platform.js'
import { control, ensure } from './runtime.js'
import { ask, finish } from './install.js'

export async function retire() {
  checkLauncher()
  await ensure()
  const locked = await control('freeze')
  const { listSessions, getSessionMessages } = await import('@anthropic-ai/claude-agent-sdk')
  const inventory = async () => (await listSessions()).map((s) => s.sessionId).sort()
  const ids = await inventory()
  const decision = await ask('Close other sessions. Continue removal? [yes/pending/cancel] ')
  if (decision === 'cancel') {
    await control('cancel')
    return
  }
  if (decision !== 'yes') throw Error('No consent. Removal pending.')
  const exact = 'claude-sonnet-4-6'
  for (const [id, rec] of Object.entries(locked.Sessions)) {
    if (rec.NativeOnly) continue
    if (!ids.includes(id)) throw Error('Unresolved session. Routing remains blocked.')
    const before = await getSessionMessages(id, { includeSystemMessages: true })
    if (!before.length) throw Error('Unresolved session. Routing remains blocked.')
    if (
      rec.Verified &&
      before.at(-1)?.type === 'assistant' &&
      (before.at(-1)?.message as any)?.model === exact
    )
      continue
    console.log(id + ' · ' + rec.Model + ' → ' + exact)
    if (locked.OmitUnsignedThinking)
      console.log('Claude will skip unsigned reasoning from completed turns. Saved history stays intact.')
    const answer = await ask(
      'Anthropic may receive prior context and charge usage. Resume and type your own next message? [yes/pending/cancel] ',
    )
    if (answer === 'cancel') {
      await control('cancel')
      return
    }
    if (answer !== 'yes') throw Error('No consent. Removal pending.')
    await control('grant', { Session: id })
    const result = spawnSync(launcherPath, ['--resume', id, '--model', exact], { stdio: 'inherit' })
    const check = await control('revoke')
    const after = await getSessionMessages(id, { includeSystemMessages: true })
    const appended = after
      .slice(before.length)
      .filter((r) => r.type === 'user' || r.type === 'assistant')
    const last = appended.at(-1)
    if (
      result.status !== 0 ||
      !check.Sessions[id]?.NativeTurn ||
      !same(before, after.slice(0, before.length)) ||
      !appended.some((r) => r.type === 'user') ||
      last?.type !== 'assistant' ||
      (last.message as any)?.model !== exact ||
      (last.message as any)?.stop_reason !== 'end_turn'
    ) {
      throw Error('Session verification failed. Removal pending.')
    }
    await control('verify', { Session: id })
  }
  for (const id of ids) {
    if (Object.hasOwn(locked.Sessions, id) && !locked.Sessions[id].NativeOnly) continue
    const history = await getSessionMessages(id, { includeSystemMessages: true })
    if (
      !history.length ||
      history.some(
        (r) => r.type === 'assistant' && !String((r.message as any)?.model).startsWith('claude-'),
      )
    )
      throw Error('Unresolved history. Removal pending.')
  }
  if (!same(ids, await inventory())) throw Error('Session inventory changed. Removal pending.')
  await finish(await control('freeze'))
  console.log('OpenCCModels removed.')
}
