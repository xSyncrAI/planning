import {useEffect,useState} from 'react'
import {Alert,Box,Button,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import type {CaseDetail} from './api'
import {parseOutcomes,type OutcomePage} from './outcomeReads'
export function CaseComparison({invoice,unauthorized}:{invoice:CaseDetail;unauthorized:()=>void}) {
 const [page,setPage]=useState<OutcomePage|null>(null),[error,setError]=useState(false),[retry,setRetry]=useState(0)
 const [open,setOpen]=useState(false)
 const analysis=invoice.accepted_analysis
 useEffect(()=>{if(!analysis||!open)return;const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Replace the version-bound observation on retry.
  setPage(null);setError(false)
  void fetch(`/api/v1/organizations/${invoice.organization_id}/cases/${invoice.id}/check-outcomes`,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async r=>{if(r.status===401)unauthorized();if(!r.ok)throw new Error('Unavailable');const data=parseOutcomes(await r.json(),invoice.organization_id,invoice.id,analysis.id,invoice);if(!controller.signal.aborted)setPage(data)}).catch(()=>{if(!controller.signal.aborted)setError(true)})
  return()=>controller.abort()
 },[invoice,analysis,unauthorized,retry,open])
 const relevant=page?.items.filter(f=>['unit_price_vs_po','receipt_coverage','po_quantity_ceiling','invoice_total_arithmetic','line_arithmetic'].includes(f.check_type))??[]
 const value=(v:string|null|undefined)=>v??'Not available'
 return <Box component="section" className="review-panel case-comparison" aria-label="Accepted evidence comparisons"><Box component="details" onToggle={event=>setOpen(event.currentTarget.open)}><Typography component="summary" sx={{p:2,cursor:'pointer',fontWeight:600}}>Invoice, purchase order and receipt comparison</Typography><Typography variant="caption" sx={{px:2}}>Accepted values · {analysis?.current?'Current analysis':analysis?'Historical analysis':'Not analyzed'}</Typography>
  {open&&(error?<Alert severity="warning" action={<Button onClick={()=>setRetry(n=>n+1)}>Retry comparisons</Button>}>Comparisons unavailable.</Alert>:!analysis?<Typography sx={{p:2}}>No accepted comparisons are available.</Typography>:!page?<Typography role="status" sx={{p:2}}>Loading accepted comparisons…</Typography>:<>
  <TableContainer role="region" aria-label="Accepted comparison values" tabIndex={0}><Table size="small" sx={{minWidth:700,tableLayout:'fixed'}} aria-label="Accepted evidence comparisons"><colgroup>{[12,22,19,22,25].map((width,i)=><col key={i} style={{width:width+'%'}}/>)}</colgroup><TableHead><TableRow>{['Measure','Invoice','Purchase order','Receipt','Difference / interpretation'].map(t=><TableCell key={t}>{t}</TableCell>)}</TableRow></TableHead><TableBody>{relevant.map(f=>{const v=f.compared;const price=f.check_type==='unit_price_vs_po',receipt=f.check_type==='receipt_coverage',quantity=receipt||f.check_type==='po_quantity_ceiling';return <TableRow key={f.id}><TableCell component="th" scope="row">{price?'Unit price':receipt?'Received quantity':quantity?'Ordered quantity':f.check_type==='line_arithmetic'?'Line value':'Invoice value'}<Typography variant="caption" component="div">{f.scope==='po_line'?'Shared PO line':f.scope==='line'?'Invoice line':'Invoice'} · {f.display_state?.replaceAll('_',' ')}</Typography></TableCell><TableCell>{value(price?v.invoice_price:quantity?v.confirmed_demand:f.check_type==='line_arithmetic'?v.stated_line_amount:v.stated_total)}</TableCell><TableCell>{value(price?v.po_price:!receipt&&quantity?v.limit:undefined)}</TableCell><TableCell>{value(receipt?v.limit??v.eligible_receipts:undefined)}</TableCell><TableCell>{price?'Recorded total price variance: '+value(v.price_variance):quantity?'Recorded shortfall: '+value(v.shortfall):'Calculated value: '+value(f.check_type==='line_arithmetic'?v.expected_line_amount:v.expected_total)}{f.scope==='po_line'&&<Typography variant="caption" component="div">Shared measure; do not count once per case.</Typography>}</TableCell></TableRow>})}</TableBody></Table></TableContainer>
  {!relevant.length&&<Typography sx={{p:2}}>No comparison measures are reported on this bounded page. Inspect reconciliation checks for all reported findings.</Typography>}
  <Box className="review-note" sx={{m:0}}>Currency: {analysis?.current?invoice.currency??'Unknown':'See historical records'}. {page?.next_url?'Open Reconciliation checks for additional comparisons.':''}</Box>
  </>)}
 </Box></Box>
}
