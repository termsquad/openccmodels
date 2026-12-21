// Loopback fixture only. Node runs this TypeScript file directly.
import { readFileSync as file } from 'node:fs'
import { createServer } from 'node:https'
import { Agent, request } from 'node:http'

const keys = ['', file('private/ci','utf8'), file('private/cc','utf8')]
const models = new Map([['claude-sonnet-4-6',0], ['occ/ci/shared',1], ['occ/cc/shared',2]])
const pool = new Agent({keepAlive:true, maxFreeSockets:16, timeout:30000})
const server = createServer({
  key:file('service.key'), cert:file('service.crt'), ca:file('client.crt'),
  requestCert:true, rejectUnauthorized:true, minVersion:'TLSv1.2'
}, async (req,res) => {
  function reject(code: number) {
    if (res.headersSent) res.destroy()
    else res.writeHead(code).end()
  }
  if (req.method !== 'POST' || req.url?.split('?')[0] !== '/v1/messages' || req.headers['content-encoding']) {
    return reject(404)
  }
  try {
    let n = 0
    const chunks: Buffer[] = []
    for await (const chunk of req) {
      n += chunk.length
      if (n > 1048576) return reject(413)
      chunks.push(chunk)
    }
    const input = JSON.parse(Buffer.concat(chunks).toString())
    const slot = models.get(input.model)
    if (slot === undefined) return reject(403)
    if (slot !== 0) input.model = 'shared'
    const body = JSON.stringify(input)
    const headers: Record<string,string> = {
      'content-type':'application/json', 'anthropic-version':'2023-06-01',
      'content-length':String(Buffer.byteLength(body))
    }
    if (!slot) {
      if (req.headers['x-api-key'] !== 'mock-native') return reject(401)
      headers['x-api-key'] = req.headers['x-api-key']
    } else if (slot === 1) headers['x-api-key'] = keys[1]
    else {
      headers.authorization = 'Bearer ' + keys[2]
      headers['commandcode-session-id'] = 'mock-conversation'
    }
    const up = request({hostname:'127.0.0.1', port:19000+slot, path:'/v1/messages',
      method:'POST', headers, agent:pool}, response => {
      if (response.statusCode !== 200 || response.headers['content-type'] !== 'text/event-stream') {
        response.destroy()
        return reject(502)
      }
      res.setHeader('content-type','text/event-stream')
      response.on('error', () => res.destroy())
      response.pipe(res)
    })
    const timer = setTimeout(() => up.destroy(),15000)
    res.on('close', () => {
      clearTimeout(timer)
      if (!res.writableFinished) up.destroy()
    })
    up.on('error', () => reject(502))
    up.end(body)
  } catch {
    reject(400)
  }
})
server.requestTimeout = 10000
server.keepAliveTimeout = 30000
server.listen(19003,'127.0.0.1')
