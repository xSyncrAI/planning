import {useEffect,useState} from 'react'
import {Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import {Link,useLocation} from 'react-router'
import {createCaseClient,type CaseDetail} from './api'

const displayedCandidates=3
const fields=[
 {label:'Invoice number',value:(invoice:CaseDetail)=>invoice.invoice_number},
 {label:'Supplier name',value:(invoice:CaseDetail)=>invoice.supplier_name},
 {label:'Supplier ID on record',value:(invoice:CaseDetail)=>invoice.supplier_id},
 {label:'Purchase order',value:(invoice:CaseDetail)=>invoice.po_number},
 {label:'Invoice amount',value:(invoice:CaseDetail)=>invoice.invoice_total===null?null:[invoice.invoice_total,invoice.currency].filter(Boolean).join(' ')},
]

export function DuplicateComparison({invoice,ids,unauthorized}:{invoice:CaseDetail;ids:string[];unauthorized:()=>void}){
 const location=useLocation()
 const compared=ids.slice(0,displayedCandidates).join(',')
 const candidates=compared.split(',')
 const [details,setDetails]=useState<Record<string,CaseDetail|null>>({})
 useEffect(()=>{
  const controller=new AbortController()
  const client=createCaseClient(invoice.organization_id,controller.signal,unauthorized)
  for(const id of compared.split(',')){
   void client.detail(id).catch(()=>null).then(detail=>{
    if(!controller.signal.aborted)setDetails(previous=>({...previous,[id]:detail}))
   })
  }
  return()=>controller.abort()
 },[invoice.organization_id,compared,unauthorized])
 return <>
  <Typography variant="body2" color="text.secondary" sx={{mt:1.25}}>Compare the current case details before deciding whether these invoices are duplicates.</Typography>
  <TableContainer role="region" aria-label="Possible duplicate comparison" tabIndex={0} sx={{mt:1}}>
   <Table size="small" aria-label="Possible duplicate invoices" sx={{minWidth:260+candidates.length*150,tableLayout:'fixed'}}>
    <TableHead sx={{bgcolor:'background.default'}}><TableRow>
     <TableCell>Field</TableCell>
     <TableCell>This invoice</TableCell>
     {candidates.map((id,i)=><TableCell key={id} sx={{overflowWrap:'anywhere'}}>
      <Link to={`/review/${id}`} state={location.state}>View possible duplicate {i+1}</Link>
      {details[id]===undefined&&<Typography variant="caption" role="status" sx={{display:'block'}}>Loading case details…</Typography>}
      {details[id]===null&&<Typography variant="caption" sx={{display:'block'}}>Case details unavailable</Typography>}
     </TableCell>)}
    </TableRow></TableHead>
    <TableBody>
     {fields.map(({label,value})=><TableRow key={label}>
      <TableCell component="th" scope="row">{label}</TableCell>
      <TableCell sx={{overflowWrap:'anywhere'}}>{value(invoice)??'—'}</TableCell>
      {candidates.map(id=><TableCell key={id} sx={{overflowWrap:'anywhere'}}>{details[id]?value(details[id])??'—':'—'}</TableCell>)}
     </TableRow>)}
    </TableBody>
   </Table>
  </TableContainer>
  {ids.length>displayedCandidates&&<ul>{ids.slice(displayedCandidates).map((id,i)=><li key={id}>
   <Link to={`/review/${id}`} state={location.state}>View possible duplicate {displayedCandidates+i+1}</Link>
  </li>)}</ul>}
 </>
}
