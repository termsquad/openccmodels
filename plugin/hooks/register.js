function providerLabel(p) {
  const count = p.count ? ' · ' + p.count + (p.count === 1 ? ' model' : ' models') : ''
  return p.name + ' · ' + p.status + count + (p.stale ? ' · stale catalog' : '')
}

function actions(p) {
  if (p.status === 'Not connected') return [['Connect', 'connect']]
  const options =
    p.status === 'Disabled'
      ? [['Enable', 'enable']]
      : [
          ['Refresh models', 'refresh'],
          ['Disable (keep key)', 'disable'],
        ]
  return [...options, ['Update API key', 'connect'], ['Disconnect (forget key)', 'disconnect']]
}

async function manage($, providers, run) {
  const native = 'Anthropic · Native subscription (simulated)'
  const hint = 'Use /model to switch models. Switching providers may share previous context.'
  const labels = providers.map(providerLabel)
  let selected, action
  try {
    const choice = await $.ui.ask(native + '\nManage a provider. Never enter keys here.', [
      ...labels,
      'Close',
    ])
    selected = providers[labels.indexOf(choice)]
    if (selected) {
      const options = actions(selected)
      // Claude Code accepts four choices. Escape cancels the prompt.
      const choices = options.map(([label]) => label)
      if (choices.length < 4) choices.push('Cancel')
      const answer = await $.ui.ask(providerLabel(selected) + '\nNever enter keys here.', choices)
      action = options.find(([label]) => label === answer)?.[1]
      if (action === 'disconnect') {
        const confirm = await $.ui.ask('Disconnect ' + selected.name + ' and remove its models?', [
          'Cancel',
          'Forget key',
        ])
        if (confirm !== 'Forget key') action = undefined
      }
    }
  } catch {
    // Dismissed or noninteractive. Never execute free-form input.
    action = undefined
  }
  if (action) return run(action + ' ' + selected.code)
  const lines = [native]
  for (const p of providers) {
    lines.push(providerLabel(p))
    for (const [label, verb] of actions(p))
      lines.push('  ' + label + '  /providers ' + verb + ' ' + p.code)
  }
  return [...lines, hint].join('\n')
}

export function register(on) {
  on('session.start', async ($, event, next) => {
    await $.command.register({ name: 'providers', description: 'Manage model providers' })
    await $.command.register({
      name: 'status-line',
      description: 'Turn the OpenCCModels status line on or off',
    })
    return next(event)
  })
  for (const command of ['providers', 'status-line']) {
    on('command.run', { command }, async ($, event) => {
      const args = event.args.trim()
      const valid =
        command === 'providers'
          ? /^(?:(?:connect|enable|disable|disconnect|refresh) (ci|cc))?$/
          : /^(?:on|off)?$/
      if (!valid.test(args))
        return {
          text: 'Invalid option. Never enter credentials in Claude Code.',
          isTextDisplayOnly: true,
        }
      try {
        const run = async (option) => {
          if (!valid.test(option)) throw Error()
          const result = await $.process.run(['__NODE__', '__CLI__', command, option])
          if (result.exitCode !== 0) throw Error()
          return result.stdout.trim()
        }
        let text = await run(args)
        if (command === 'providers' && !args) text = await manage($, JSON.parse(text), run)
        return { text, isTextDisplayOnly: true }
      } catch {}
      return {
        text: 'OpenCCModels unavailable. Run setup in a separate terminal.',
        isTextDisplayOnly: true,
      }
    })
  }
}
