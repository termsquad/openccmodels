import type { On } from "claude-code"

// Lab fixture only. Never load this in a real session.
const external = "openccmodels/mock/test"
const origin = "http://127.0.0.1:18381"
const fault: string = "none"

export function register(on: On) {
  on("session.start", async ($, e, next) => {
    await $.command.register({ name: "spike-check", description: "Check mock mod" })
    return next(e)
  })
  on("command.run", { command: "spike-check" }, () => ({ text: "SPIKE_READY" }))
  on("settings.read", async ($, e, next) => {
    const result = await next(e)
    if (!("value" in result) || !result.value || e.source) return result
    const picker = (result.value.modelPicker ?? {}) as { options?: { model: string }[] }
    const rows = picker.options ?? []
    if (rows.some(row => row.model === external)) return result
    return { value: { ...result.value, modelPicker: { ...picker, options: [
      ...rows, { model: external, label: "Mock Model - OpenCCModels" }
    ] } } }
  })
  on("http.fetch", async ($, e, next) => {
    if (next.origin.plugin !== "engine" || next.origin.tier !== "core") return next(e)
    if (!e.url.startsWith(origin + "/")) return { deny: "Outside mock destination" }
    if (typeof e.init?.body !== "string") return { deny: "Missing mock body" }
    const body = JSON.parse(e.init.body)
    if (body.model?.startsWith("claude-")) return next(e)
    if (body.model !== external) return { deny: "Unknown model" }

    if (fault === "throw" || fault === "double") throw new Error("Synthetic routing failure")
    if (fault === "timeout") await $.clock.sleep(45000)
    if (fault === "invalid") return {} as never
    if (fault === "missing" || fault === "disconnected") return { deny: "Mock unavailable" }
    const path = e.url.slice(origin.length).split("?")[0]
    if (path !== "/v1/messages" && path !== "/v1/messages/count_tokens") return { deny: "Unknown path" }
    return next({
      url: "http://127.0.0.1:18382" + path,
      init: {
        method: "POST",
        redirect: "manual",
        headers: {
          "x-api-key": "mock-external-only",
          "anthropic-version": "2023-06-01",
          "content-type": "application/json"
        },
        body: JSON.stringify({ ...body, model: "test" })
      }
    })
  }).catch(() => {
    if (fault === "double") throw new Error("Synthetic handler failure")
    return { deny: "Routing failed" }
  })
}
