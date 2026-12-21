// Local read-only APIs. Never serialize session content, titles or IDs.
import { listSessions, getSessionMessages } from '@anthropic-ai/claude-agent-sdk'
import { readFileSync } from 'node:fs'
const labels=JSON.parse(readFileSync(0,'utf8'))
const all=await listSessions()
const result={count:all.length,sessions:{}}
for (const [label,id] of Object.entries(labels)) {
  const info=all.find(s=>s.sessionId===id)
  if (!info) continue
  const rows=await getSessionMessages(id,{includeSystemMessages:true})
  const matches=x=>['occ/ci/shared','occ/cc/shared'].filter(m=>JSON.stringify(x).includes(m))
  const models=[...new Set(rows.filter(r=>r.type==='assistant').map(r=>{
    const model=r.message?.model
    return ['occ/ci/shared','occ/cc/shared','shared'].includes(model)?model:
        String(model).startsWith('claude-')?'Claude':'other'
  }))]
  result.sessions[label]={modelFields:Object.keys(info).filter(k=>/model/i.test(k)),
    infoMatches:matches(info),messageMatches:matches(rows),models,records:rows.length}
}
console.log(JSON.stringify(result))
