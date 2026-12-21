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
        const result = await $.process.run(['__NODE__', '__CLI__', command, args])
        if (result.exitCode === 0) return { text: result.stdout.trim(), isTextDisplayOnly: true }
      } catch {}
      return {
        text: 'OpenCCModels unavailable. Run setup in a separate terminal.',
        isTextDisplayOnly: true,
      }
    })
  }
}
