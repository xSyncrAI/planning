import { act, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ConnectivityPanel } from './ConnectivityPanel'
import { normalizeMessage } from '../api/demo'

const fetchMock = vi.fn()
function reply(payload: Record<string, string>) {
  return { schema_version: '1.0', request_id: payload.request_id, workflow_version: 'demo-v1',
    status: 'completed', demo: true, normalized_message: normalizeMessage(payload.message),
    steps: ['normalize_message', 'build_result'] }
}
function success(_url: string, init: RequestInit) {
  return Promise.resolve(new Response(JSON.stringify(reply(JSON.parse(init.body as string)))))
}
beforeEach(() => { fetchMock.mockReset(); vi.stubGlobal('fetch', fetchMock) })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

async function submit() {
  await userEvent.click(screen.getByRole('button', { name: 'Run demo' }))
}

describe('Development connectivity', () => {
  it('does not call on mount; submits only to the application and displays verified fields', async () => {
    fetchMock.mockImplementation(success)
    render(<ConnectivityPanel />)
    expect(fetchMock).not.toHaveBeenCalled()
    await submit()
    expect(await screen.findByText('Diagnostic round trip complete')).toBeVisible()
    expect(screen.getByText('Normalized message: Hello xSyncrAI')).toBeVisible()
    expect(screen.getByText('Workflow version: demo-v1')).toBeVisible()
    expect(screen.getByText('Executed steps: normalize_message → build_result')).toBeVisible()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/demo-runs')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body).request_id).toMatch(/^[0-9a-f-]{36}$/)
  })

  it('blocks duplicate submissions and clears previous success while the next request is pending', async () => {
    fetchMock.mockImplementationOnce(success)
    render(<ConnectivityPanel />)
    await submit()
    await screen.findByText('Diagnostic round trip complete')
    let finish!: (response: Response) => void
    fetchMock.mockImplementationOnce(() => new Promise<Response>(resolve => { finish = resolve }))
    await submit()
    expect(screen.queryByText('Diagnostic round trip complete')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Run demo' })).toBeDisabled()
    expect(screen.getByRole('status')).toHaveTextContent('Running diagnostic')
    fireEvent.click(screen.getByRole('button', { name: 'Run demo' }))
    expect(fetchMock).toHaveBeenCalledTimes(2)
    const payload = JSON.parse(fetchMock.mock.calls[1][1].body)
    await act(async () => { finish(new Response(JSON.stringify(reply(payload)))) })
    await screen.findByText('Diagnostic round trip complete')
    expect(payload.request_id).not.toBe(JSON.parse(fetchMock.mock.calls[0][1].body).request_id)
  })

  it.each(['', '   ', 'x'.repeat(1001)])('rejects invalid input before dispatch', async message => {
    render(<ConnectivityPanel />)
    fireEvent.change(screen.getByLabelText('Demo message'), { target: { value: message } })
    await submit()
    expect(await screen.findByRole('alert')).toHaveTextContent('Enter a nonblank message')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows dependency failure, clears success, and supports an explicit retry', async () => {
    fetchMock.mockImplementationOnce(success).mockImplementationOnce((_url, init) => {
      const payload = JSON.parse(init.body)
      return Promise.resolve(new Response(JSON.stringify({ error: { code: 'workflow_unavailable', request_id: payload.request_id } }), { status: 503 }))
    }).mockImplementationOnce(success)
    render(<ConnectivityPanel />)
    await submit()
    await screen.findByText('Diagnostic round trip complete')
    await submit()
    expect(await screen.findByRole('alert')).toHaveTextContent('workflow service is unavailable')
    expect(screen.queryByText('Diagnostic round trip complete')).not.toBeInTheDocument()
    await submit()
    await screen.findByText('Diagnostic round trip complete')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it.each(['uuid', 'content', 'shape', 'extra', 'steps', 'json'])('rejects invalid success: %s', async kind => {
    fetchMock.mockImplementation((_url, init) => {
      const value = reply(JSON.parse(init.body))
      const overrides: Record<string, Record<string, unknown>> = { uuid: { request_id: crypto.randomUUID() }, content: { normalized_message: 'unrelated' }, shape: { demo: false }, extra: { extra: true }, steps: { steps: [] } }
      return Promise.resolve(new Response(kind === 'json' ? '<html>proxy error</html>' : JSON.stringify({ ...value, ...overrides[kind] })))
    })
    render(<ConnectivityPanel />)
    await submit()
    expect(await screen.findByRole('alert')).toBeVisible()
    expect(screen.queryByText('Diagnostic round trip complete')).not.toBeInTheDocument()
  })

  it('shows unavailable application errors without rendering raw responses', async () => {
    fetchMock.mockRejectedValue(new TypeError('private upstream URL'))
    render(<ConnectivityPanel />)
    await submit()
    expect(await screen.findByRole('alert')).toHaveTextContent('application API is unavailable')
    expect(screen.queryByText(/private/)).not.toBeInTheDocument()
  })

  it('aborts on unmount and ignores a late result', async () => {
    let finish!: (response: Response) => void
    fetchMock.mockImplementation(() => new Promise<Response>(resolve => { finish = resolve }))
    const view = render(<ConnectivityPanel />)
    await submit()
    const { signal, body } = fetchMock.mock.calls[0][1]
    view.unmount()
    expect(signal.aborted).toBe(true)
    await act(async () => { finish(new Response(JSON.stringify(reply(JSON.parse(body))))) })
    expect(screen.queryByText('Diagnostic round trip complete')).not.toBeInTheDocument()
  })

  it('bounds the browser request and restores retry after timeout', async () => {
    fetchMock.mockImplementation((_url, init) => new Promise((_resolve, reject) => {
      init.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')))
    }))
    vi.useFakeTimers()
    render(<ConnectivityPanel />)
    fireEvent.click(screen.getByRole('button', { name: 'Run demo' }))
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000) })
    expect(screen.getByRole('alert')).toHaveTextContent('timed out')
    expect(screen.getByRole('button', { name: 'Run demo' })).toBeEnabled()
  })
})
