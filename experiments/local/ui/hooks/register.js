export function register(on) {
  on("session.start", async ($, e, next) => {
    await $.command.register({ name: "providers", description: "Lab providers" })
    await $.command.register({ name: "status-line", description: "Lab status" })
    return next(e)
  })
  on("command.run", {command:"providers"}, () => ({text:"LAB_PROVIDERS Anthropic CheaperInference Command Code"}))
  on("command.run", {command:"status-line"}, () => ({text:"LAB_STATUS"}))
}
