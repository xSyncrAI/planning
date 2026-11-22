import {useEffect,useState} from 'react'
import {Alert,Button,Dialog,DialogActions,DialogContent,DialogTitle,Table,TableBody,TableCell,TableContainer,TableRow,Typography} from '@mui/material'
import {createIntakeClient} from '../intake/api'
import {humanLabel} from './checkPresentation'

export interface CsvCitation {
 documentId:string
 filename:string
 record:number
 column:string
 excerpt:string
 incomplete:boolean
}

// Read logical CSV records, including escaped quotes and line breaks inside cells.
function readRecord(text:string,offset:number) {
 const fields:string[]=[]
 while(true){
  let value=''
  if(text[offset]==='"'){
   let start=++offset
   while(true){
    const quote=text.indexOf('"',start)
    if(quote<0)return null
    value+=text.slice(start,quote)
    offset=quote+1
    if(text[offset]!=='"')break
    value+='"'
    start=++offset
   }
  }else{
   const start=offset
   while(offset<text.length&&text[offset]!==','&&text[offset]!=='\r'&&text[offset]!=='\n')offset++
   value=text.slice(start,offset)
  }
  fields.push(value)
  if(fields.length>256)return null
  const delimiter=text[offset]
  if(delimiter===','){offset++;continue}
  if(delimiter==='\r')return {fields,next:offset+(text[offset+1]==='\n'?2:1)}
  if(delimiter==='\n'||delimiter===undefined)return {fields,next:offset+(delimiter==='\n'?1:0)}
  return null
 }
}

function citedRow(text:string,citation:CsvCitation) {
 const header=readRecord(text,text.startsWith('\uFEFF')?1:0)
 if(!header||header.fields.filter(field=>field===citation.column).length!==1)return null
 let offset=header.next
 for(let record=2;record<=citation.record&&offset<text.length;record++){
  const row=readRecord(text,offset)
  if(!row||row.fields.length!==header.fields.length)return null
  if(record===citation.record){
   const value=row.fields[header.fields.indexOf(citation.column)]
   if(citation.incomplete?!value.startsWith(citation.excerpt):value!==citation.excerpt)return null
   return header.fields.map((field,i)=>({field,value:row.fields[i]}))
  }
  offset=row.next
 }
 return null
}

export function SourceQuickLook({org,citation,unauthorized,onClose}:{org:string;citation:CsvCitation;unauthorized:()=>void;onClose:()=>void}){
 const [row,setRow]=useState<ReturnType<typeof citedRow>>(null)
 const [unavailable,setUnavailable]=useState(false)
 useEffect(()=>{
  const controller=new AbortController()
  const client=createIntakeClient(org,controller.signal,unauthorized)
  void client.content(citation.documentId).then(async({blob,type})=>{
   if(type!=='text/csv')throw new Error('Expected CSV evidence')
   const text=await blob.text()
   if(controller.signal.aborted)return
   const preview=citedRow(text,citation)
   if(preview)setRow(preview)
   else setUnavailable(true)
  }).catch(()=>{if(!controller.signal.aborted)setUnavailable(true)})
  return()=>controller.abort()
 },[org,citation,unauthorized])
 return <Dialog open onClose={onClose} fullWidth maxWidth="sm" aria-labelledby="source-quick-look-title">
  <DialogTitle id="source-quick-look-title" sx={{overflowWrap:'anywhere'}}>{citation.filename}</DialogTitle>
  <DialogContent dividers>
   <Typography variant="subtitle2" color="text.secondary">CSV row {citation.record} · {humanLabel(citation.column)}</Typography>
   <Typography component="blockquote" sx={{mx:0,my:1.25,p:1.5,bgcolor:'action.hover',borderRadius:1,whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>
    {citation.excerpt||'Empty source value'}{citation.incomplete?'…':''}
   </Typography>
   {!row&&!unavailable&&<Typography role="status">Loading cited row…</Typography>}
   {unavailable&&<Alert severity="warning">The CSV row could not be previewed. The cited excerpt is shown above.</Alert>}
   {row&&<TableContainer><Table size="small" aria-label={`All fields in CSV row ${citation.record}`} sx={{tableLayout:'fixed'}}>
    <TableBody>
     {row.map(({field,value},i)=>{
      const cited=field===citation.column
      return <TableRow key={i} selected={cited}>
       <TableCell component="th" scope="row" sx={{width:'40%',overflowWrap:'anywhere'}}>{humanLabel(field)}{cited&&<Typography variant="caption" color="primary" sx={{display:'block'}}>Cited field</Typography>}</TableCell>
       <TableCell sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{value||'Empty'}</TableCell>
      </TableRow>
     })}
    </TableBody>
   </Table></TableContainer>}
  </DialogContent>
  <DialogActions><Button onClick={onClose} autoFocus>Close</Button></DialogActions>
 </Dialog>
}
