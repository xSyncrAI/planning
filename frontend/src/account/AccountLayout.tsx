import { surfaces } from '../theme/theme'
import { useEffect, type ReactNode } from 'react'
import { Box, Paper, Stack, Typography } from '@mui/material'
import SyncAltOutlined from '@mui/icons-material/SyncAltOutlined'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
export function AccountLayout({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  useEffect(() => {
    document.title = `xSyncrAI · ${title}`
    document.querySelector<HTMLElement>('main h1')?.focus()
  }, [title])
  return <Box sx={{ minHeight: '100vh', display: 'grid', gridTemplateColumns: { xs: '1fr', md: 'minmax(280px, 46%) minmax(0, 1fr)' } }}>
    <Box component="aside" aria-label="About xSyncrAI" sx={{ bgcolor: surfaces.navy, color: '#fff', px: { xs: 3, md: 6 }, py: { xs: 2.5, md: 5 }, display: 'flex', flexDirection: 'column' }}>
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}><SyncAltOutlined sx={{ color: surfaces.brand }} /><Typography sx={{ fontSize: 26, fontWeight: 700 }}>xSyncrAI</Typography></Stack>
      <Box sx={{ display: { xs: 'none', md: 'block' }, my: 'auto', py: 6 }}>
        <Typography variant="overline" sx={{ color: surfaces.brand }}>Evidence connected. Decisions grounded.</Typography>
        <Typography component="h2" sx={{ fontSize: 'clamp(32px, 3.2vw, 48px)', fontWeight: 500, letterSpacing: '-1.6px', lineHeight: 1.16, my: 3 }}>Less searching.<br />More <Box component="em" sx={{ color: surfaces.brand, fontStyle: 'normal' }}>understanding.</Box></Typography>
        <Typography sx={{ color: '#c6d2d5', maxWidth: 380, lineHeight: 1.8 }}>Bring invoices, purchase orders, and receipts into one clear view. Give every exception the attention it deserves.</Typography>
        <Paper aria-hidden="true" variant="outlined" sx={{ mt: 5, p: 3, bgcolor: '#ffffff08', color: '#fff', borderColor: '#ffffff25' }}>
          <Typography variant="overline" sx={{ color: '#c6d2d5' }}>One connected view</Typography><Typography sx={{ fontWeight: 600, my: 1 }}>Every record has a story.</Typography>
          <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap', gap: 1, mt: 2 }}>{['Invoice', 'Purchase order', 'Receipt'].map(label => <Box key={label} sx={{ border: '1px solid #ffffff40', borderRadius: 1, p: 1, fontSize: 12 }}><DescriptionOutlined fontSize="small" /> {label}</Box>)}</Stack>
        </Paper>
      </Box>
      <Typography sx={{ display: { xs: 'none', md: 'flex' }, gap: 1.5, color: '#c6d2d5', fontSize: 12, lineHeight: 1.7 }}><ShieldOutlined fontSize="small" />Built for evidence-backed decisions.<br />Reconciliation clearance does not authorize payment.</Typography>
    </Box>
    <Box sx={{ px: { xs: 3, sm: 5, md: 6 }, py: { xs: 4, md: 6 }, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
      <Box component="main" sx={{ width: '100%', maxWidth: 440, m: 'auto', py: 3, overflowWrap: 'anywhere' }}>
        <Typography component="h1" variant="h1" tabIndex={-1} sx={{ mb: 2 }}>{title}</Typography>
        {subtitle && <Typography color="text.secondary" sx={{ mb: 3, lineHeight: 1.75 }}>{subtitle}</Typography>}
        <Stack spacing={2.5}>{children}</Stack>
      </Box>
      <Typography component="footer" variant="caption" color="text.secondary" sx={{ mt: 4, textAlign: 'center' }}>xSyncrAI · MVP 1</Typography>
    </Box>
  </Box>
}
