import { surfaces } from '../theme/theme'
import { Box, Chip, Paper, Stack, Typography } from '@mui/material'
import ConstructionOutlined from '@mui/icons-material/ConstructionOutlined'
import type { workspaceRoutes } from '../app/routes'

type WorkspaceRoute = (typeof workspaceRoutes)[number]

export function PlaceholderPage({ route }: { route: WorkspaceRoute }) {
  const Icon = route.icon
  return (
    <Box>
      <Typography variant="overline" color="primary" sx={{ letterSpacing: '.15em' }}>
        Workspace / {route.label}
      </Typography>
      <Typography component="h1" variant="h1" tabIndex={-1} sx={{ mt: 1, mb: 2 }}>
        {route.label}
      </Typography>
      <Typography color="text.secondary" sx={{ maxWidth: 620, lineHeight: 1.8 }}>
        {route.description}
      </Typography>
      <Paper variant="outlined" sx={{ mt: 4, p: { xs: 3, md: 5 }, borderColor: surfaces.border }}>
        <Stack spacing={3} sx={{ alignItems: 'flex-start' }}>
          <Box sx={{ p: 2, bgcolor: surfaces.header, borderRadius: 2, color: surfaces.explanationText }}>
            <Icon fontSize="large" />
          </Box>
          <Chip icon={<ConstructionOutlined />} label="Not implemented" size="small" variant="outlined" />
          <Typography component="h2" variant="h2">The foundation for {route.label.toLowerCase()}.</Typography>
          <Typography color="text.secondary" sx={{ maxWidth: 620, lineHeight: 1.8 }}>
            {route.planned}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            This page is a placeholder. No business data or actions are available yet.
          </Typography>
        </Stack>
      </Paper>
    </Box>
  )
}
