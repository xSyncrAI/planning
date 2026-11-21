import {useEffect,useRef,useState,type ReactNode,type MouseEvent} from 'react'
import {IntakeError} from '../intake/api'
import {Alert,Box,Button,MenuItem,Paper,Stack,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,TextField,Typography} from '@mui/material'
import {humanLabel} from './checkPresentation'
import {usePaginationFocus} from './paginationFocus'
import {citationGroups,sourceLocation} from './sourcePresentation'
import {sourceReader,SourceReadError,type InvoiceLine,type ReadContext,type SourceCitation,type SourcePage} from './sourceReads'

type Props={org:string;caseId:string;batchId?:string;context:ReadContext;currency:string|null;unauthorized:()=>void}
export function CaseSources(props:Props) {
 // A changed authority/revision starts with an empty private view, even before effects run.
 const {org,caseId,context}=props
 return <ScopedSources key={JSON.stringify([org,caseId,context])} {...props}/>
}
function ReadButton({busy,children,onClick}:{busy:boolean;children:ReactNode;onClick:(event:MouseEvent<HTMLButtonElement>)=>void}) {
 // Keep the control focusable while loading. The read lock also guards rapid repeats.
 return <Button aria-disabled={busy} onClick={event=>{if(!busy)onClick(event)}} sx={{'&[aria-disabled="true"]':{color:'text.disabled'}}}>{children}</Button>
}
function ScopedSources({org,caseId,batchId,context,currency,unauthorized}:Props) {
 const [lines,setLines]=useState<SourcePage<InvoiceLine>|null>(null)
 const [citations,setCitations]=useState<SourcePage<SourceCitation>|null>(null)
 const [names,setNames]=useState<Record<string,string>>({})
 const [namesUnavailable,setNamesUnavailable]=useState(false)
 const [quote,setQuote]=useState<{id:string;text:string;truncated:boolean}|null>(null)
 const [error,setError]=useState<string|null>(null);const [busy,setBusy]=useState(true)
 const [lineUrl,setLineUrl]=useState('');const [lineTrail,setLineTrail]=useState<string[]>([])
 const [blockUrl,setBlockUrl]=useState('');const [blockTrail,setBlockTrail]=useState<string[]>([])
 const [sourcePage,setSourcePage]=useState(0);const [document,setDocument]=useState('');const [query,setQuery]=useState('');const [derived,setDerived]=useState(false)
 const lineFocus=usePaginationFocus();const sourceFocus=usePaginationFocus()
 const lock=useRef(false);const active=useRef<AbortController|null>(null)
 async function read(action:(reader:ReturnType<typeof sourceReader>,signal:AbortSignal)=>Promise<void>) {
  const controller=active.current
  if(lock.current||!controller||controller.signal.aborted)return
  lock.current=true;setBusy(true);setError(null)
  try{await action(sourceReader(org,caseId,context,controller.signal,unauthorized),controller.signal)}catch(e){if(!controller.signal.aborted){lineFocus.cancel();sourceFocus.cancel();setLines(null);setCitations(null);setNames({});setNamesUnavailable(false);setQuote(null);setError(e instanceof SourceReadError?e.message:'Case evidence could not be loaded.')}}finally{if(active.current===controller)lock.current=false;if(!controller.signal.aborted)setBusy(false)}
 }
 useEffect(()=>{
  const request=new AbortController();active.current=request;lock.current=true
  // eslint-disable-next-line react-hooks/set-state-in-effect -- A new revision starts a fresh scoped read.
  setBusy(true)
  const initial=sourceReader(org,caseId,context,request.signal,unauthorized)
  void initial.lines().then(page=>{if(!request.signal.aborted)setLines(page)}).catch(e=>{if(!request.signal.aborted)setError(e instanceof SourceReadError?e.message:'Case evidence could not be loaded.')}).finally(()=>{if(!request.signal.aborted){lock.current=false;setBusy(false)}})
  return()=>request.abort()
 },[org,caseId,context,unauthorized])
 const showLines=(next='',previous=false)=>void read(async(reader,signal)=>{
  const p=await reader.lines(next||undefined);if(signal.aborted)return
  setLines(p);setLineUrl(next);setLineTrail(previous?lineTrail.slice(0,-1):next?[...lineTrail,lineUrl]:[]);lineFocus.complete()
 })
 const showCitations=(next='',previous=false)=>void read(async(reader,signal)=>{
  const lookup=batchId?reader.documentNames(batchId).then(names=>({names,unavailable:false})).catch(e=>{
   signal.throwIfAborted()
   if(e instanceof IntakeError&&[401,403,409].includes(e.status))throw new SourceReadError(e.status)
   return {names:{},unavailable:true}
  }):Promise.resolve({names:{},unavailable:false})
  const [p,documents]=await Promise.all([reader.citationBlock(next||undefined),lookup]);if(signal.aborted)return
  setCitations(p);setNames(documents.names);setNamesUnavailable(documents.unavailable);setQuote(null);setSourcePage(0);setBlockUrl(next);setBlockTrail(previous?blockTrail.slice(0,-1):next?[...blockTrail,blockUrl]:[]);sourceFocus.complete()
 })
 const showQuote=(item:SourceCitation)=>void read(async(reader,signal)=>{const q=await reader.quotedText(item);if(!signal.aborted)setQuote({...q,id:item.id})})
 const groups=citationGroups(citations?.items??[],derived,document,query)
 const visible=groups.slice(sourcePage*10,(sourcePage+1)*10)
 const documents=[...new Set(citations?.items.flatMap(c=>c.document_id&&c.location_kind!=='derived'?[c.document_id]:[])??[])]
 const derivedCount=citations?.items.filter(c=>c.location_kind==='derived').length??0
 return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,overflowWrap:'anywhere',minWidth:0}}><Stack spacing={2}>
  <Typography variant="h2">Invoice lines and source evidence</Typography>
  <Typography variant="body2" color="text.secondary">Current invoice values and authorized case-level citations. A source reference does not imply that it supports every check.</Typography>
  {error&&<Alert severity="warning">{error}</Alert>}
  {busy&&<Typography role="status">Loading case evidence…</Typography>}
  {lines&&<><Typography component="h3" variant="subtitle1" ref={lineFocus.target} tabIndex={-1} sx={{fontWeight:600,'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}}>Current invoice lines</Typography><TableContainer sx={{maxWidth:'100%',minWidth:0}}><Table size="small" aria-label="Current invoice lines" sx={{minWidth:720}}><TableHead sx={{'& th':{whiteSpace:'nowrap',overflowWrap:'normal',wordBreak:'normal'}}}><TableRow>{['Line','PO line','Item','Quantity','Unit','Invoice unit price','Line amount'].map(x=><TableCell key={x}>{x}</TableCell>)}</TableRow></TableHead><TableBody>{lines.items.map(line=><TableRow key={line.id}>{[line.line_number,line.po_line_number,line.item_code,line.quantity,line.unit,line.unit_price===null?null:line.unit_price+(currency?' '+currency:''),line.line_amount===null?null:line.line_amount+(currency?' '+currency:'')].map((value,i)=><TableCell key={i} sx={{overflowWrap:'normal',wordBreak:'normal'}}>{value??'Not available'}</TableCell>)}</TableRow>)}</TableBody></Table></TableContainer>{!lines.items.length&&<Typography>No current invoice lines are available.</Typography>}
   {(lineTrail.length>0||lines.next_url)&&<Stack direction="row" sx={{gap:1,flexWrap:'wrap',alignItems:'center'}}>{lineTrail.length>0&&<ReadButton busy={busy} onClick={event=>{lineFocus.start(event.currentTarget);showLines(lineTrail.at(-1)!,true)}}>Previous invoice lines</ReadButton>}<Typography variant="body2">Line page {lineTrail.length+1}</Typography>{lines.next_url&&<ReadButton busy={busy} onClick={event=>{lineFocus.start(event.currentTarget);showLines(lines.next_url!)}}>More invoice lines</ReadButton>}</Stack>}
  </>}
  {!lines&&!busy&&<Button onClick={()=>showLines()}>Load invoice lines</Button>}
  <ReadButton busy={busy} onClick={()=>showCitations()}>View cited source values</ReadButton>
  {citations&&<Box component="section" aria-label="Cited source values"><Stack spacing={2}>
   <Typography component="h3" variant="subtitle1" ref={sourceFocus.target} tabIndex={-1} sx={{fontWeight:600,'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}}>Cited source values</Typography>
   {namesUnavailable&&<Alert severity="info" role="status">Document names could not be loaded. Sources are identified by document ID.</Alert>}
   <Typography variant="body2">{citations.items.length} references loaded in this block. References to the same source location are grouped; every original reference remains available in its details.{citations.next_url?' Additional server references are available below.':''}</Typography>
   <Stack direction={{xs:'column',sm:'row'}} spacing={1}><TextField select label="Source document" value={document} onChange={e=>{setDocument(e.target.value);setSourcePage(0)}} fullWidth><MenuItem value="">All loaded documents</MenuItem>{documents.map(id=><MenuItem key={id} value={id}>{names[id]??'Document'} · {id.slice(0,8)}</MenuItem>)}</TextField><TextField label="Find a source field" value={query} onChange={e=>{setQuery(e.target.value);setSourcePage(0)}} fullWidth/></Stack>
   {derivedCount>0&&<Button onClick={()=>{setDerived(!derived);setDocument('');setSourcePage(0)}}>{derived?'Show document citations':`Show derived references (${derivedCount} loaded)`}</Button>}
   {derived&&<Alert severity="info">Derived references are calculation or lineage records, not direct document quotes.</Alert>}
   {!groups.length&&<Typography>No source locations match these filters in the loaded block.</Typography>}
   {visible.map(group=>{const first=group.references[0];return <Box key={group.key} sx={{border:1,borderColor:'divider',borderRadius:1,p:2}}>
    <Typography sx={{fontWeight:600}}>{group.document?(names[group.document]??'Source document')+' · '+group.document.slice(0,8):first.location_kind==='derived'?'Derived reference':'Source document not available'}</Typography>
    <Typography>{first.column_name?humanLabel(first.column_name):humanLabel(first.field_path.split('.').at(-1)??first.location_kind)}</Typography>
    {first.location_kind==='derived'&&<Typography variant="body2">Calculation field: {first.field_path}</Typography>}
    <Typography variant="body2">{sourceLocation(first)}</Typography>
    <ReadButton busy={busy} onClick={()=>showQuote(first)}>Show quoted value</ReadButton>
    {first.document_id&&<Button component="a" href={`/api/v1/organizations/${org}/documents/${first.document_id}/content`}>Open source document</Button>}
    <Box component="details" sx={{mt:1}}><Typography component="summary" variant="body2">Reference details ({group.references.length})</Typography>
     {group.document&&<Typography variant="caption" component="p">Document ID: {group.document}</Typography>}
     {group.references.map(item=><Box key={item.id} sx={{mt:1}}><Typography variant="body2">Field path: {item.field_path}</Typography><Typography variant="caption">Reference ID: {item.id}</Typography>{group.references.length>1&&<ReadButton busy={busy} onClick={()=>showQuote(item)}>Show this reference value</ReadButton>}</Box>)}
    </Box>
    {quote&&group.references.some(r=>r.id===quote.id)&&<Box><Typography component="blockquote" sx={{m:0,p:1,whiteSpace:'pre-wrap',overflowWrap:'anywhere',bgcolor:'action.hover'}}>{quote.text||'(Empty source value)'}</Typography>{quote.truncated&&<Typography variant="caption">Source excerpt only; the value continues in the original document.</Typography>}</Box>}
   </Box>})}
   {groups.length>10&&<Stack direction="row" sx={{gap:1,flexWrap:'wrap',alignItems:'center'}}><Button disabled={busy||sourcePage===0} onClick={event=>{sourceFocus.start(event.currentTarget);setSourcePage(sourcePage-1);sourceFocus.complete()}}>Previous source page</Button><Typography variant="body2">Source page {sourcePage+1} of {Math.ceil(groups.length/10)} in this block</Typography><Button disabled={busy||(sourcePage+1)*10>=groups.length} onClick={event=>{sourceFocus.start(event.currentTarget);setSourcePage(sourcePage+1);sourceFocus.complete()}}>Next source page</Button></Stack>}
   {(citations.next_url||blockTrail.length>0)&&<Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{blockTrail.length>0&&<ReadButton busy={busy} onClick={event=>{sourceFocus.start(event.currentTarget);showCitations(blockTrail.at(-1)!,true)}}>Previous reference block</ReadButton>}{citations.next_url&&<ReadButton busy={busy} onClick={event=>{sourceFocus.start(event.currentTarget);showCitations(citations.next_url!)}}>More source references</ReadButton>}</Stack>}
  </Stack></Box>}
 </Stack></Paper>
}
