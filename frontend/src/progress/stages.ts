import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import DocumentScannerOutlined from '@mui/icons-material/DocumentScannerOutlined'
import LinkOutlined from '@mui/icons-material/LinkOutlined'
import BalanceOutlined from '@mui/icons-material/BalanceOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'

export const stages=[
 {label:'Validate evidence',text:'Checking supported files and preparing source references.',color:'#146b65',bg:'#effaf7',Icon:ShieldOutlined},
 {label:'Extract invoice fields',text:'Reading invoice values and retaining their source citations.',color:'#3859a5',bg:'#f0f4ff',Icon:DocumentScannerOutlined},
 {label:'Match supporting records',text:'Connecting suppliers, purchase orders and receipts; ambiguity stays unresolved.',color:'#7951a0',bg:'#f7f0ff',Icon:LinkOutlined},
 {label:'Run reconciliation checks',text:'Comparing prices, quantities, arithmetic and required evidence.',color:'#a9472c',bg:'#fff4ed',Icon:BalanceOutlined},
 {label:'Prepare outcomes',text:'Validating results and recording application outcomes for review.',color:'#246d51',bg:'#eefaf0',Icon:FactCheckOutlined},
]

export const states={queued:'Queued',running:'Processing',completed:'Processing completed',partial_failure:'Processing completed with failures',failed:'Processing failed'}
