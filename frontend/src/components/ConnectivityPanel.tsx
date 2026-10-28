import { useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, Paper, Stack, TextField, Typography } from '@mui/material'
import { runDemo, validMessage } from '../api/demo'
import type { DemoResult } from '../api/demo'

export function ConnectivityPanel() {
  const [message, setMessage] = useState('  Hello   xSyncrAI  ')
  const [pending, setPending] = useState(false)
  const [result, setResult] = useState<DemoResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const active = useRef<AbortController | null>(null)

  useEffect(() => () => { active.current?.abort(); active.current = null }, [])

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (active.current) return
    setResult(null)
    setError(null)
    if (!validMessage(message)) {
      setError('Enter a nonblank message of 1–1000 characters.')
      return
    }
    const controller = new AbortController()
    active.current = controller
    setPending(true)
    const timer = window.setTimeout(() => controller.abort(), 10_000)
    try {
      const payload = { schema_version: '1.0' as const, request_id: crypto.randomUUID(), message }
      const response = await runDemo(payload, controller.signal)
      if (active.current === controller && !controller.signal.aborted) setResult(response)
      else if (active.current === controller) setError('The application request timed out. You can try again.')
    } catch (failure) {
      if (active.current === controller) setError(failure instanceof Error ? failure.message : 'The diagnostic request failed.')
    } finally {
      window.clearTimeout(timer)
      if (active.current === controller) { active.current = null; setPending(false) }
    }
  }

  return (
    <Paper component="section" variant="outlined" aria-labelledby="connectivity-heading" sx={{ mt: 3, p: { xs: 3, md: 4 } }}>
      <Stack spacing={2}>
        <Typography id="connectivity-heading" component="h2" variant="h2">Development connectivity</Typography>
        <Typography color="text.secondary">Run a local diagnostic through the application API and LangGraph service. This normalizes a sample message; it does not reconcile invoices or store history.</Typography>
        <Box component="form" onSubmit={submit} noValidate>
          <Stack spacing={2}>
            <TextField label="Demo message" value={message} onChange={event => setMessage(event.target.value)} disabled={pending} multiline minRows={2} helperText="1–1000 characters, including at least one non-whitespace character." fullWidth />
            <Button type="submit" variant="contained" disabled={pending} sx={{ alignSelf: 'flex-start' }}>Run demo</Button>
          </Stack>
        </Box>
        {pending && <Typography role="status">Running diagnostic…</Typography>}
        {error && <Alert severity="error">{error}</Alert>}
        {result && <Box role="status" sx={{ overflowWrap: 'anywhere' }}>
          <Typography sx={{ fontWeight: 600 }}>Diagnostic round trip complete</Typography>
          <Typography>Request ID: {result.request_id}</Typography>
          <Typography>Normalized message: {result.normalized_message}</Typography>
          <Typography>Workflow version: {result.workflow_version}</Typography>
          <Typography>Executed steps: {result.steps.join(' → ')}</Typography>
        </Box>}
      </Stack>
    </Paper>
  )
}
