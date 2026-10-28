import DashboardOutlined from '@mui/icons-material/DashboardOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'
import FolderOutlined from '@mui/icons-material/FolderOutlined'
import MarkEmailUnreadOutlined from '@mui/icons-material/MarkEmailUnreadOutlined'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import InsightsOutlined from '@mui/icons-material/InsightsOutlined'

export const workspaceRoutes = [
  { path: '/overview', label: 'Overview', icon: DashboardOutlined,
    description: 'A shared view of reconciliation activity and the work that needs attention.',
    planned: 'Workspace summaries and activity will appear here when connected to application data.' },
  { path: '/review', label: 'Review queue', icon: FactCheckOutlined,
    description: 'Bring the exceptions that need a decision into one focused workspace.',
    planned: 'The invoice queue, filters, and case review workspace will be implemented in later tasks.' },
  { path: '/batches', label: 'Batches', icon: FolderOutlined,
    description: 'Keep related business evidence together, from intake through reconciliation.',
    planned: 'Batch creation, document uploads, and processing status will be implemented in later tasks.' },
  { path: '/clients', label: 'Client requests', icon: MarkEmailUnreadOutlined,
    description: 'A designated place to collect supporting documents from clients.',
    planned: 'Secure invitations, email verification, and client submissions will be implemented in later tasks.' },
  { path: '/evidence', label: 'Evidence library', icon: DescriptionOutlined,
    description: 'Follow a decision back to the source evidence that supports it.',
    planned: 'Evidence browsing, source previews, and citations will be implemented in later tasks.' },
  { path: '/evaluation', label: 'Evaluation', icon: InsightsOutlined,
    description: 'Understand how reconciliation performs against known synthetic scenarios.',
    planned: 'Measured evaluation results will appear only after real evaluation runs are available.' },
] as const
