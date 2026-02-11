import express from 'express'

const app = express()
app.use(express.json({ limit: '1mb' }))

const PORT = Number(process.env.PORT || 3010)
const BACKEND_BASE = process.env.GUARDIAN_BACKEND_BASE || 'http://localhost:8000'

app.get('/health', (_req, res) => {
  res.json({ status: 'ok' })
})

app.post('/tools/get_behavior_risk', async (req, res) => {
  const { session_id } = req.body || {}
  if (!session_id) {
    return res.status(400).json({ error: 'session_id is required' })
  }

  try {
    const resp = await fetch(`${BACKEND_BASE}/behavior/score-session?session_id=${encodeURIComponent(session_id)}`, {
      method: 'POST'
    })

    if (!resp.ok) {
      const text = await resp.text()
      return res.status(500).json({ error: 'Backend error', details: text })
    }

    const data = await resp.json()
    return res.json({
      content: [
        {
          type: 'text',
          text: `Behavioral risk for session ${session_id}: ${Math.round(data.behavior_risk_score)} / 100`
        }
      ],
      isError: false,
      data
    })
  } catch (err: any) {
    return res.status(500).json({ error: err?.message || 'Unknown error' })
  }
})

app.listen(PORT, () => {
  console.log(`Behavioral MCP server listening on port ${PORT}`)
})
