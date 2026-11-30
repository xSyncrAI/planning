import type { ReactNode, Ref } from 'react'
import { Box, Button, CircularProgress, Skeleton, Stack, Typography } from '@mui/material'
import { keyframes } from '@mui/material/styles'
import { surfaces } from '../theme/theme'
import { workspaceRoutes } from '../app/routes'
import '../cases/queue.css'

// Page headings shared by each destination and by the access-check view, so a held
// route keeps the destination's public heading at the same position. Pending views
// pass only static public copy; account, organization and business data never appear.

export function IntakeHeading({ title, subtitle, action }: { title: string; subtitle: ReactNode; action?: ReactNode }) {
  return <Stack spacing={1.5} sx={{ mb: 3 }}><Typography variant="overline" color="text.secondary">{title === 'Evidence library' ? 'Evidence / Library' : 'Intake / Batches'}</Typography><Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 2, justifyContent: 'space-between' }}><Typography component="h1" variant="h1" tabIndex={-1}>{title}</Typography>{action}</Stack><Typography color="text.secondary">{subtitle}</Typography></Stack>
}

export function OverviewHeading({ actions, context }: { actions?: ReactNode; context?: ReactNode }) {
  return <>
    <Typography variant="overline" color="text.secondary">Workspace / Overview</Typography><Stack direction={{ xs: 'column', sm: 'row' }} sx={{ justifyContent: 'space-between', gap: 2, mt: 1, mb: 1 }}><Box><Typography component="h1" variant="h1" tabIndex={-1}>Overview</Typography><Typography sx={{ mt: 1, fontSize: 20 }}>Your reconciliation workspace</Typography></Box><Stack direction="row" useFlexGap spacing={1} sx={{ flexWrap: 'wrap', alignSelf: 'flex-start' }}>{actions}</Stack></Stack>
    <Typography color="text.secondary" sx={{ mb: 3 }}>{context ?? <Skeleton animation={false} width={280} sx={{ display: 'inline-block' }} />}</Typography>
  </>
}

export function ReviewHeading({ caseId, title, badge, action, headingRef }: { caseId: boolean; title: ReactNode; badge?: ReactNode; action?: ReactNode; headingRef?: Ref<HTMLHeadingElement> }) {
  return <Stack spacing={1.25} sx={{ mb: 3.5 }}><Typography className="review-eyebrow" variant="overline">Procure-to-pay / Reconciliation</Typography><Stack direction="row" sx={{ gap: 2, justifyContent: 'space-between', alignItems: 'flex-start' }}><Typography component="h1" aria-label={caseId ? 'Case inspection' : 'Review queue'} className="review-heading" variant="h1" ref={headingRef} tabIndex={-1}>{title}</Typography>{badge} {action}</Stack>{!caseId && <Typography sx={{ fontSize: 12 }} color="text.secondary">Review invoices with the supporting evidence already connected.</Typography>}</Stack>
}

export function EvaluationHeading() {
  return <><Typography variant="overline">Quality / Evaluation</Typography><Typography component="h1" variant="h1" tabIndex={-1} sx={{ mb: 1 }}>A measurable reconciliation workflow.</Typography><Typography color="text.secondary" sx={{ mb: 3 }}>Evaluation of the MVP 1 synthetic dataset.</Typography></>
}

type WorkspaceRoute = (typeof workspaceRoutes)[number]
export function PlaceholderHeading({ route }: { route: WorkspaceRoute }) {
  return <>
    <Typography variant="overline" color="primary" sx={{ letterSpacing: '.15em' }}>Workspace / {route.label}</Typography>
    <Typography component="h1" variant="h1" tabIndex={-1} sx={{ mt: 1, mb: 2 }}>{route.label}</Typography>
    <Typography color="text.secondary" sx={{ maxWidth: 620, lineHeight: 1.8 }}>{route.description}</Typography>
  </>
}

// Same box as the real control, never operable or announced.
const ghost = { visibility: 'hidden', flexShrink: 0 } as const
const inertControl = { pointerEvents: 'none', flexShrink: 0 } as const

function pendingHeading(pathname: string) {
  const id = '[0-9a-f-]{36}'
  if (pathname === '/overview') return <OverviewHeading />
  if (pathname === '/review') return <ReviewHeading caseId={false} title="A clearer view of every exception." action={<Button variant="contained" tabIndex={-1} sx={ghost}>New batch</Button>} />
  if (new RegExp(`^/review/${id}$`).test(pathname)) return <><Button tabIndex={-1} sx={{ mb: 2, ...inertControl }}>Back to queue</Button><ReviewHeading caseId title="Case inspection" /></>
  if (pathname === '/batches') return <IntakeHeading title="Batches" subtitle="Every batch, accounted for. Collect and finalize evidence for your workspace." action={<Button variant="contained" tabIndex={-1} sx={ghost}>New batch</Button>} />
  if (new RegExp(`^/batches/${id}$`).test(pathname)) return <IntakeHeading title="Batch files" subtitle="Inspect persisted intake and security validation." action={<Button tabIndex={-1} sx={inertControl}>All batches</Button>} />
  if (pathname === '/evidence') return <IntakeHeading title="Evidence library" subtitle="The original evidence behind your intake." />
  if (pathname === '/evaluation') return <EvaluationHeading />
  const route = workspaceRoutes.find(r => r.path === pathname)
  return route ? <PlaceholderHeading route={route} /> : null
}

// Short checks should look like nothing happened; only a slow check reveals progress.
const reveal = keyframes`from { opacity: 0 } to { opacity: 1 }`
const delayed = { opacity: 0, animation: `${reveal} 160ms ease-out 300ms forwards` }

// The destination's public heading for a page that is not ready to render its own yet.
export function RouteHeading({ pathname }: { pathname: string }) {
  return <Box aria-hidden="true" inert>{pendingHeading(pathname)}</Box>
}

export function PendingPage({ pathname }: { pathname: string }) {
  return <Box sx={{ position: 'relative', minWidth: 0 }}>
    <Box role="status" sx={{ position: 'absolute', top: 0, right: 0, display: 'flex', alignItems: 'center', gap: 1, ...delayed }}>
      <CircularProgress size={16} aria-label="Checking account access" />
      <Typography variant="caption" color="text.secondary">Checking account access…</Typography>
    </Box>
    <Box aria-hidden="true" inert>
      {pendingHeading(pathname)}
      <Skeleton animation={false} variant="rounded" height={220} sx={{ bgcolor: surfaces.header, ...delayed }} />
    </Box>
  </Box>
}
