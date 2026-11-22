import {Accordion,AccordionDetails,AccordionSummary,Box,Chip,Stack,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import ExpandMore from '@mui/icons-material/ExpandMore'
import {candidateIds,checkSummary,checkTitle,comparisonRows,reasonLabel,validationReason,type Finding} from './checkPresentation'
import {Link,useLocation} from 'react-router'
import {TechnicalExplanation} from './TechnicalExplanation'
import {DuplicateComparison} from './DuplicateComparison'
import type {CaseDetail} from './api'

export function CheckCard({finding,currency,onDenied,duplicateContext}:{finding:Finding;currency?:string|null;onDenied?:(status:number)=>void;duplicateContext?:{invoice:CaseDetail;unauthorized:()=>void}}) {
 const title=checkTitle(finding);const rows=comparisonRows(finding);const location=useLocation()
 const scope=finding.scope==='po_line'?'Shared PO line':finding.scope==='line'?'Invoice line':null
 const duplicates=candidateIds(finding).filter(id=>id!==duplicateContext?.invoice.id)
 return <Box component="article" aria-label={title} sx={{p:2,border:1,borderColor:'divider',borderRadius:2}}>
  <Stack direction="row" sx={{gap:1,alignItems:'center',flexWrap:'wrap'}}>
   <Typography component="h4" variant="subtitle1" sx={{fontSize:18,fontWeight:600}}>{title}</Typography>
   {scope&&<Chip size="small" variant="outlined" label={scope}/>}
   <Chip size="small" label={finding.result==='unable_to_evaluate'?'Unable to evaluate':finding.result==='pass'?'Passed':'Review required'} color={finding.result==='pass'?'success':'warning'}/>
  </Stack>
  <Typography sx={{mt:1}}>{checkSummary(finding)}</Typography>
  {validationReason(finding)&&<Typography variant="body2">Reason: {reasonLabel(validationReason(finding)!)}</Typography>}
  {finding.scope==='po_line'&&<Typography variant="body2" color="text.secondary" sx={{mt:1}}>Shared PO-line check. This may include other invoices. {finding.check_type==='receipt_coverage'?'Count a shared quantity shortfall once, not once per case.':'Do not count the same shared finding again for each case.'}</Typography>}
  {rows.length>0&&<TableContainer sx={{mt:1}}><Table size="small" aria-label={`${title} comparison`} sx={{tableLayout:'fixed'}}><TableHead><TableRow><TableCell>Comparison</TableCell><TableCell>Accepted value</TableCell></TableRow></TableHead><TableBody>{rows.map(row=><TableRow key={row.key}><TableCell component="th" scope="row">{row.label}</TableCell><TableCell sx={{overflowWrap:'anywhere'}}>{row.value}{currency&&row.value!=='Not available'&&['invoice_price','po_price','price_variance','stated_total','expected_total','stated_line_amount','expected_line_amount'].includes(row.key)?` ${currency}`:''}</TableCell></TableRow>)}</TableBody></Table></TableContainer>}
  {duplicates.length>0&&(duplicateContext&&finding.check_type==='duplicate_detection'&&finding.result==='fail'
   ? <DuplicateComparison key={duplicates.join(',')} invoice={duplicateContext.invoice} ids={duplicates} unauthorized={duplicateContext.unauthorized}/>
   : <Stack component="ul" sx={{pl:2.5,my:1}}>{duplicates.map((id,index)=><Typography component="li" key={id}><Link to={`/review/${id}`} state={location.state}>View possible duplicate {index+1}</Link></Typography>)}</Stack>)}
  <Accordion slots={{heading:'h5'}} disableGutters elevation={0} sx={{mt:1,'&:before':{display:'none'}}} slotProps={{transition:{unmountOnExit:true}}}><AccordionSummary expandIcon={<ExpandMore/>} aria-label={`Technical details: ${title}`}><Typography component="span" variant="body2">Technical details</Typography></AccordionSummary><AccordionDetails sx={{overflowWrap:'anywhere'}}><TechnicalExplanation finding={finding} onDenied={onDenied}/></AccordionDetails></Accordion>
 </Box>
}
