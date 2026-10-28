import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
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
beforeEach(() => setDesktop(true))

describe('workspace routing', () => {
  it('redirects the root to the Overview placeholder', () => {
    open('/')
    expect(screen.getByRole('heading', { level: 1, name: 'Overview' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  })
  it.each(workspaceRoutes)('renders the $label destination honestly', (route) => {
    open(route.path)
    expect(screen.getByRole('heading', { level: 1, name: route.label })).toBeVisible()
    expect(screen.getByText('Not implemented')).toBeVisible()
    expect(screen.getByText('This page is a placeholder. No business data or actions are available yet.')).toBeVisible()
    expect(screen.getByRole('link', { name: route.label })).toHaveAttribute('aria-current', 'page')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /upload|approve|reconcile/i })).not.toBeInTheDocument()
  })
  it('changes page and current link through navigation', async () => {
    const user = userEvent.setup()
    open('/overview')
    await user.click(screen.getByRole('link', { name: 'Batches' }))
    expect(screen.getByRole('heading', { level: 1, name: 'Batches' })).toBeVisible()
    expect(screen.getByRole('link', { name: 'Batches' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Overview' })).not.toHaveAttribute('aria-current')
  })
  it('offers recovery for an unknown route', async () => {
    const user = userEvent.setup()
    open('/does-not-exist')
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeVisible()
    await user.click(screen.getByRole('link', { name: 'Return to Overview' }))
    expect(screen.getByRole('heading', { level: 1, name: 'Overview' })).toBeVisible()
  })
})

describe('responsive shell', () => {
  it('provides all six desktop destinations', () => {
    open('/overview')
    const nav = screen.getByRole('navigation', { name: 'Workspace navigation' })
    expect(within(nav).getAllByRole('link')).toHaveLength(6)
    expect(screen.queryByRole('button', { name: 'Open navigation menu' })).not.toBeInTheDocument()
  })
  it('opens the mobile menu by keyboard, closes on Escape, and restores focus', async () => {
    setDesktop(false)
    const user = userEvent.setup()
    open('/overview')
    const trigger = screen.getByRole('button', { name: 'Open navigation menu' })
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
    await user.click(screen.getByRole('button', { name: 'Open navigation menu' }))
    await user.click(screen.getByRole('link', { name: 'Client requests' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Client requests' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Open navigation menu' })).toHaveAttribute('aria-expanded', 'false')
  })
})
