import {Accordion,AccordionDetails,AccordionSummary,Box,Button,Chip,Stack,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import CheckCircleOutline from '@mui/icons-material/CheckCircleOutlineOutlined'
import ErrorOutline from '@mui/icons-material/ErrorOutlineOutlined'
import Schedule from '@mui/icons-material/Schedule'
import VerifiedUserOutlined from '@mui/icons-material/VerifiedUserOutlined'
import RemoveCircleOutline from '@mui/icons-material/RemoveCircleOutlineOutlined'
import ExpandMore from '@mui/icons-material/ExpandMore'
import {candidateIds,checkSummary,checkTitle,comparisonRows,reasonLabel,validationReason,type Finding} from './checkPresentation'
import {Link,useLocation} from 'react-router'
import {TechnicalExplanation} from './TechnicalExplanation'
import {DuplicateComparison} from './DuplicateComparison'
import type {CaseDetail} from './api'

export function CheckCard({finding,currency,onDenied,duplicateContext,compact=false}:{finding:Finding;currency?:string|null;onDenied?:(status:number)=>void;duplicateContext?:{invoice:CaseDetail;unauthorized:()=>void};compact?:boolean}) {
 const state=finding.display_state??(finding.result==='pass'?'passed':finding.result==='fail'?'review_needed':'not_evaluated')
 const appearance={passed:{label:'Passed',color:'success' as const,Icon:CheckCircleOutline},review_needed:{label:'Needs review',color:'warning' as const,Icon:ErrorOutline},not_evaluated:{label:'Not evaluated',color:'default' as const,Icon:Schedule},human_resolved:{label:'Human-resolved',color:'info' as const,Icon:VerifiedUserOutlined},not_applicable:{label:'Not applicable',color:'default' as const,Icon:RemoveCircleOutline}}[state]
 const accent=appearance.color==='default'?'text.secondary':appearance.color+'.main'
 const title=checkTitle(finding);const rows=comparisonRows(finding);const location=useLocation()
 const scope=finding.scope==='po_line'?'Shared PO line':finding.scope==='line'?'Invoice line':null
 const duplicates=candidateIds(finding).filter(id=>id!==duplicateContext?.invoice.id)
 return <Box component="article" aria-label={title} id={`check-${finding.id}`} tabIndex={-1} sx={{p:1.75,bgcolor:'background.paper',boxShadow:'0 2px 5px #15293404',border:1,borderColor:'divider',borderLeft:4,borderLeftColor:accent,borderRadius:2,overflowWrap:'anywhere',scrollMarginTop:100,'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:3}}}>
  <Stack direction="row" sx={{gap:1,alignItems:'center',flexWrap:'wrap'}}>
   <Box component="span" sx={{width:32,height:32,display:'grid',placeItems:'center',flexShrink:0,borderRadius:2,bgcolor:({success:'#eaf5ee',warning:'#fff3d6',info:'#eaf1fb',default:'#eef1f5'})[appearance.color]}}><appearance.Icon aria-hidden="true" sx={{color:accent,fontSize:20}}/></Box>
   <Typography component="h4" variant="subtitle1" sx={{fontSize:16,fontWeight:600}}>{title}</Typography>
   {scope&&<Chip size="small" variant="outlined" label={scope}/>}
   <Chip size="small" label={appearance.label} color={appearance.color}/>
  </Stack>
  <Typography sx={{mt:1}}>{checkSummary(finding)}</Typography>
  {validationReason(finding)&&<Typography variant="body2">Reason: {reasonLabel(validationReason(finding)!)}</Typography>}
  {finding.scope==='po_line'&&<Typography variant="body2" color="text.secondary" sx={{mt:1}}>Shared PO-line check. This may include other invoices. {finding.check_type==='receipt_coverage'?'Count a shared quantity shortfall once, not once per case.':'Do not count the same shared finding again for each case.'}</Typography>}
  {compact?<Box component="details" className="check-reference-details"><Typography component="summary" variant="caption">Comparison and provenance</Typography>  {rows.length>0&&<TableContainer sx={{mt:1}}><Table size="small" aria-label={`${title} comparison`} sx={{tableLayout:'fixed'}}><TableHead><TableRow><TableCell>Comparison</TableCell><TableCell>Accepted value</TableCell></TableRow></TableHead><TableBody>{rows.map(row=><TableRow key={row.key}><TableCell component="th" scope="row">{row.label}</TableCell><TableCell sx={{overflowWrap:'anywhere'}}>{row.value}{currency&&row.value!=='Not available'&&['invoice_price','po_price','price_variance','stated_total','expected_total','stated_line_amount','expected_line_amount'].includes(row.key)?` ${currency}`:''}</TableCell></TableRow>)}</TableBody></Table></TableContainer>}
  {duplicates.length>0&&(duplicateContext&&finding.check_type==='duplicate_detection'&&finding.result==='fail'
   ? <DuplicateComparison key={duplicates.join(',')} invoice={duplicateContext.invoice} ids={duplicates} unauthorized={duplicateContext.unauthorized}/>
   : <Stack component="ul" sx={{pl:2.5,my:1}}>{duplicates.map((id,index)=><Typography component="li" key={id}><Link to={`/review/${id}`} state={location.state}>View possible duplicate {index+1}</Link></Typography>)}</Stack>)}
  {finding.receipt_url&&<Button component="a" href={finding.receipt_url} target="_blank" rel="noopener noreferrer">View resolution receipt</Button>}
  {finding.sentence_url?<Accordion slots={{heading:'h5'}} disableGutters elevation={0} sx={{mt:1,'&:before':{display:'none'}}} slotProps={{transition:{unmountOnExit:true}}}><AccordionSummary expandIcon={<ExpandMore/>} aria-label={`Technical details: ${title}`}><Typography component="span" variant="body2">Technical details</Typography></AccordionSummary><AccordionDetails sx={{overflowWrap:'anywhere'}}><TechnicalExplanation finding={finding} onDenied={onDenied}/></AccordionDetails></Accordion>:<Typography variant="body2" color="text.secondary">Explanation unavailable for this reported check.</Typography>}</Box>:<>  {rows.length>0&&<TableContainer sx={{mt:1}}><Table size="small" aria-label={`${title} comparison`} sx={{tableLayout:'fixed'}}><TableHead><TableRow><TableCell>Comparison</TableCell><TableCell>Accepted value</TableCell></TableRow></TableHead><TableBody>{rows.map(row=><TableRow key={row.key}><TableCell component="th" scope="row">{row.label}</TableCell><TableCell sx={{overflowWrap:'anywhere'}}>{row.value}{currency&&row.value!=='Not available'&&['invoice_price','po_price','price_variance','stated_total','expected_total','stated_line_amount','expected_line_amount'].includes(row.key)?` ${currency}`:''}</TableCell></TableRow>)}</TableBody></Table></TableContainer>}
  {duplicates.length>0&&(duplicateContext&&finding.check_type==='duplicate_detection'&&finding.result==='fail'
   ? <DuplicateComparison key={duplicates.join(',')} invoice={duplicateContext.invoice} ids={duplicates} unauthorized={duplicateContext.unauthorized}/>
   : <Stack component="ul" sx={{pl:2.5,my:1}}>{duplicates.map((id,index)=><Typography component="li" key={id}><Link to={`/review/${id}`} state={location.state}>View possible duplicate {index+1}</Link></Typography>)}</Stack>)}
  {finding.receipt_url&&<Button component="a" href={finding.receipt_url} target="_blank" rel="noopener noreferrer">View resolution receipt</Button>}
  {finding.sentence_url?<Accordion slots={{heading:'h5'}} disableGutters elevation={0} sx={{mt:1,'&:before':{display:'none'}}} slotProps={{transition:{unmountOnExit:true}}}><AccordionSummary expandIcon={<ExpandMore/>} aria-label={`Technical details: ${title}`}><Typography component="span" variant="body2">Technical details</Typography></AccordionSummary><AccordionDetails sx={{overflowWrap:'anywhere'}}><TechnicalExplanation finding={finding} onDenied={onDenied}/></AccordionDetails></Accordion>:<Typography variant="body2" color="text.secondary">Explanation unavailable for this reported check.</Typography>}</>}

 </Box>
}
