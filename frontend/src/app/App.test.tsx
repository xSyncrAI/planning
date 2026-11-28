import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
import { summaryFixture } from '../overview/fixtures.test-support'
import { workspaceRoutes } from './routes'

function setDesktop(desktop: boolean) {
  vi.stubGlobal('matchMedia', vi.fn().mockImplementation((query: string) => ({
    matches: desktop && query.includes('min-width'), media: query,
    onchange: null, addListener: vi.fn(), removeListener: vi.fn(),
    addEventListener: vi.fn(), removeEventListener: vi.fn(), dispatchEvent: vi.fn(),
  })))
}
function open(path: string) {
  return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>)
}
beforeEach(() => {
  setDesktop(true)
  vi.stubGlobal('fetch', vi.fn().mockImplementation((path: string) => {
  if(path.endsWith('/summary'))return Promise.resolve(new Response(JSON.stringify(summaryFixture())))
  if(path.includes('/cases?'))return Promise.resolve(new Response(JSON.stringify({items:[],next_cursor:null,next_url:null})))
  return Promise.resolve(new Response(JSON.stringify({
    user: { id: '10000000-0000-4000-8000-000000000001', display_name: 'Synthetic Reviewer', email: 'reviewer@example.test' },
    expires_at: new Date(Date.now() + 3600000).toISOString(),
    memberships: [{ organization_id: '20000000-0000-4000-8000-000000000001', organization_name: 'Synthetic Workspace', role: 'owner' }],
  }), { status: 200 }))
  }))
})
afterEach(() => vi.unstubAllGlobals())

describe('workspace routing', () => {
  it('redirects the root to the Overview', async () => {
    open('/')
    expect(await screen.findByRole('heading', { level: 1, name: 'Overview' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  })
  it.each(workspaceRoutes.filter(r => !['/overview','/batches','/evidence','/review','/evaluation'].includes(r.path)))('renders the $label destination honestly', async (route) => {
    open(route.path)
    expect(await screen.findByRole('heading', { level: 1, name: route.label })).toBeVisible()
    expect(screen.getByText('Not implemented')).toBeVisible()
    expect(screen.getByText('This page is a placeholder. No business data or actions are available yet.')).toBeVisible()
    expect(screen.getByRole('link', { name: route.label })).toHaveAttribute('aria-current', 'page')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /upload|approve|reconcile/i })).not.toBeInTheDocument()
  })
  it('changes page and current link through navigation', async () => {
    const user = userEvent.setup()
    open('/overview')
    await user.click(await screen.findByRole('link', { name: 'Batches' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Batches' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Batches' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Overview' })).not.toHaveAttribute('aria-current')
  })
  it('offers recovery for an unknown route', async () => {
    const user = userEvent.setup()
    open('/does-not-exist')
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeVisible()
    await user.click(screen.getByRole('link', { name: 'Return to Overview' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Overview' })).toBeVisible()
  })
})

describe('responsive shell', () => {
  it('provides all six desktop destinations', async () => {
    open('/overview')
    const nav = await screen.findByRole('navigation', { name: 'Workspace navigation' })
    expect(within(nav).getAllByRole('link')).toHaveLength(6)
    expect(screen.queryByRole('button', { name: 'Open navigation menu' })).not.toBeInTheDocument()
  })
  it('opens the mobile menu by keyboard, closes on Escape, and restores focus', async () => {
    setDesktop(false)
    const user = userEvent.setup()
    open('/overview')
    const trigger = await screen.findByRole('button', { name: 'Open navigation menu' })
    act(() => trigger.focus())
    await user.keyboard('{Enter}')
    expect(screen.getByRole('navigation', { name: 'Workspace navigation' })).toBeVisible()
    await user.keyboard('{Escape}')
    expect(await screen.findByRole('button', { name: 'Open navigation menu' })).toHaveFocus()
    expect(trigger).toHaveAttribute('aria-expanded', 'false')
  })
  it('closes the mobile menu after selecting a page', async () => {
    setDesktop(false)
    const user = userEvent.setup()
    open('/overview')
    await user.click(await screen.findByRole('button', { name: 'Open navigation menu' }))
    await user.click(screen.getByRole('link', { name: 'Client requests' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Client requests' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Open navigation menu' })).toHaveAttribute('aria-expanded', 'false')
  })
})
