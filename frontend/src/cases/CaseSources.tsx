import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Paper,Stack,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import {humanLabel} from './checkPresentation'
import {sourceReader,SourceReadError,type InvoiceLine,type ReadContext,type SourceCitation,type SourcePage} from './sourceReads'

export function CaseSources({org,caseId,context,currency,unauthorized}:{org:string;caseId:string;context:ReadContext;currency:string|null;unauthorized:()=>void}) {
 const [lines,setLines]=useState<SourcePage<InvoiceLine>|null>(null)
 const [citations,setCitations]=useState<SourcePage<SourceCitation>|null>(null)
 const [quote,setQuote]=useState<{id:string;text:string;truncated:boolean}|null>(null)
 const [error,setError]=useState<string|null>(null);const [busy,setBusy]=useState(true)
 const lock=useRef(false)
 const active=useRef<AbortController|null>(null)
 async function read(action:(reader:ReturnType<typeof sourceReader>,signal:AbortSignal)=>Promise<void>) {
  const controller=active.current
  if(lock.current||!controller||controller.signal.aborted)return
  lock.current=true;setBusy(true);setError(null)
  try{await action(sourceReader(org,caseId,context,controller.signal,unauthorized),controller.signal)}catch(e){if(!controller.signal.aborted){setLines(null);setCitations(null);setQuote(null);setError(e instanceof SourceReadError?e.message:'Case evidence could not be loaded.')}}finally{lock.current=false;if(!controller.signal.aborted)setBusy(false)}
 }
 useEffect(()=>{
  // The request scope is recreated on StrictMode effect attachment, not retained after cleanup.
  const request=new AbortController();active.current=request;lock.current=true
  // eslint-disable-next-line react-hooks/set-state-in-effect -- A new revision starts a fresh scoped read.
  setBusy(true)
  const initial=sourceReader(org,caseId,context,request.signal,unauthorized)
  void initial.lines().then(page=>{if(!request.signal.aborted)setLines(page)}).catch(e=>{if(!request.signal.aborted)setError(e instanceof SourceReadError?e.message:'Case evidence could not be loaded.')}).finally(()=>{if(!request.signal.aborted){lock.current=false;setBusy(false)}})
  return()=>request.abort()
 },[org,caseId,context,unauthorized])
 const showLines=(next?:string)=>void read(async(reader,signal)=>{const p=await reader.lines(next);if(!signal.aborted)setLines(p)})
 const showCitations=(next?:string)=>void read(async(reader,signal)=>{const p=await reader.citations(next);if(!signal.aborted){setCitations(p);setQuote(null)}})
 const showQuote=(item:SourceCitation)=>void read(async(reader,signal)=>{const q=await reader.quotedText(item);if(!signal.aborted)setQuote({...q,id:item.id})})
 return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography variant="h2">Invoice lines and source evidence</Typography>
  <Typography variant="body2" color="text.secondary">Current invoice values and authorized citations for this case. Source locations are case-level references, not a claim that every source supports every check.</Typography>
  {error&&<Alert severity="warning">{error}</Alert>}
  {busy&&<Typography role="status">Loading case evidence…</Typography>}
  {lines&&<><Typography variant="h3">Current invoice lines</Typography><TableContainer><Table size="small" aria-label="Current invoice lines" sx={{minWidth:540}}><TableHead><TableRow>{['Line','PO line','Item','Quantity','Unit','Invoice unit price','Line amount'].map(x=><TableCell key={x}>{x}</TableCell>)}</TableRow></TableHead><TableBody>{lines.items.map(line=><TableRow key={line.id}>{[line.line_number,line.po_line_number,line.item_code,line.quantity,line.unit,line.unit_price===null?null:line.unit_price+(currency?' '+currency:''),line.line_amount===null?null:line.line_amount+(currency?' '+currency:'')].map((value,i)=><TableCell key={i} sx={{overflowWrap:'anywhere'}}>{value??'Not available'}</TableCell>)}</TableRow>)}</TableBody></Table></TableContainer>{!lines.items.length&&<Typography>No current invoice lines are available.</Typography>}<Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{lines.next_url&&<Button disabled={busy} onClick={()=>showLines(lines.next_url!)}>More invoice lines</Button>}<Button disabled={busy} onClick={()=>showLines()}>First line page</Button></Stack></>}
  {!lines&&!busy&&<Button onClick={()=>showLines()}>Load invoice lines</Button>}
  <Button disabled={busy} onClick={()=>showCitations()}>View cited source values</Button>
  {citations&&<Box component="section" aria-label="Cited source values"><Stack spacing={2}>
   <Typography variant="h3">Cited source values</Typography>
   {!citations.items.length&&<Typography>No citations are available on this page.</Typography>}
   {citations.items.map(item=><Box key={item.id} sx={{border:1,borderColor:'divider',borderRadius:1,p:2}}>
    <Typography sx={{fontWeight:600}}>{item.column_name?humanLabel(item.column_name):humanLabel(item.location_kind)}</Typography>
    <Typography variant="body2">{locationLabel(item)}</Typography>
    <Button disabled={busy} onClick={()=>showQuote(item)}>Show quoted value</Button>
    {item.document_id&&<Button component="a" href={`/api/v1/organizations/${org}/documents/${item.document_id}/content`}>Open source document</Button>}
    {quote?.id===item.id&&<Box><Typography component="blockquote" sx={{m:0,p:1,whiteSpace:'pre-wrap',overflowWrap:'anywhere',bgcolor:'action.hover'}}>{quote.text||'(Empty source value)'}</Typography>{quote.truncated&&<Typography variant="caption">Source excerpt only; the value continues in the original document.</Typography>}</Box>}
   </Box>)}
   {citations.next_url&&<Button disabled={busy} onClick={()=>showCitations(citations.next_url!)}>More source citations</Button>}
  </Stack></Box>}
 </Stack></Paper>
}
function locationLabel(item:SourceCitation) {
 if(item.location_kind==='csv')return `CSV row ${item.record_number??'not available'} · Column: ${item.column_name??'not available'}`
 if(item.location_kind==='pdf')return `PDF page ${item.page??'not available'}`
 if(item.location_kind==='eml_header')return `Email header: ${item.header_name??'not available'}`
 if(item.location_kind==='eml_body')return `Email body · Characters ${item.char_start??'not available'}–${item.char_end??'not available'}`
 return 'Derived value; no direct document location is asserted.'
}
