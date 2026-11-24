import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Dialog,DialogActions,DialogContent,DialogTitle,LinearProgress,Paper,Stack,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import type {CaseDetail} from './api'
import {createPdfReader,PdfReadError,type PdfField,type PdfPage} from './pdfReads'
import {createIntakeClient} from '../intake/api'
import {humanLabel} from './checkPresentation'

interface Props {org:string;detail:CaseDetail;unauthorized:()=>void;onRefresh:()=>void}
const messages={pending:'Invoice fields are unknown until analysis finishes.',unavailable:'Analysis could not finish. Your original file and request are retained.',completed:'Extraction completed. Missing or uncertain fields still need review.',transient_failed:'PDF extraction could not finish after a temporary service failure. An owner may rerun analysis using the remaining allowance; successful extractions are reused.',permanent_failed:'This extraction could not be validated. Review the original file or ask the operator to check the service.',indeterminate:'A dispatched call has no confirmed result. It is retained for explicit recovery and will not be sent again automatically.'}
const display=(value:string|number|null)=>value===null?'Unknown':String(value)

export function PdfExtraction(props:Props) {
 const d=props.detail
 return <Scope key={`${props.org}:${d.id}:${d.version}:${d.input_revision}:${d.accepted_analysis?.id??''}:${d.accepted_analysis?.current??false}`} {...props}/>
}
function Scope({org,detail,unauthorized,onRefresh}:Props) {
 const [controller]=useState(()=>new AbortController())
 const [reader]=useState(()=>createPdfReader(org,detail.id,detail.document_id,{input_revision:detail.input_revision,case_version:detail.version,accepted_result_id:detail.accepted_analysis?.id??null,analysis_current:detail.accepted_analysis?.current??false},controller.signal,unauthorized))
 const [page,setPage]=useState<PdfPage|null>(null),[error,setError]=useState<PdfReadError|null>(null),[busy,setBusy]=useState(true)
 const [quote,setQuote]=useState<{text:string;incomplete:boolean}|null>(null),[pdf,setPdf]=useState<{url:string;filename:string}|null>(null)
 const lock=useRef(false),blob=useRef<string|null>(null)
 useEffect(()=>{
  void reader.page().then(value=>{if(!controller.signal.aborted)setPage(value)}).catch(e=>{if(!controller.signal.aborted)setError(e instanceof PdfReadError?e:new PdfReadError())}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})
  return()=>{controller.abort();if(blob.current)URL.revokeObjectURL(blob.current)}
 },[reader,controller])
 async function more(){
  if(lock.current||!page?.next_url)return
  lock.current=true;setBusy(true);setError(null)
  try{const next=await reader.page(page.next_url);controller.signal.throwIfAborted();if(JSON.stringify(next.metadata)!==JSON.stringify(page.metadata))throw new PdfReadError(409);const ids=new Set(page.items.map(f=>f.field_path));if(next.items.some(f=>ids.has(f.field_path)))throw new PdfReadError();setPage({...next,items:[...page.items,...next.items]})}catch(e){if(!controller.signal.aborted)setError(e instanceof PdfReadError?e:new PdfReadError())}finally{lock.current=false;if(!controller.signal.aborted)setBusy(false)}
 }
 async function original(){
  if(lock.current)return
  lock.current=true;setBusy(true);setError(null)
  try{const source=await createIntakeClient(org,controller.signal,unauthorized).content(detail.document_id);controller.signal.throwIfAborted();if(source.type!=='application/pdf')throw new PdfReadError();const url=URL.createObjectURL(source.blob);blob.current=url;setPdf({url,filename:source.filename})}catch{if(!controller.signal.aborted)setError(new PdfReadError())}finally{lock.current=false;if(!controller.signal.aborted)setBusy(false)}
 }
 async function quoted(field:PdfField){
  if(lock.current)return
  lock.current=true;setBusy(true);setError(null)
  try{setQuote(await reader.quote(field,field.citations[0]))}catch(e){if(!controller.signal.aborted)setError(e instanceof PdfReadError?e:new PdfReadError())}finally{lock.current=false;if(!controller.signal.aborted)setBusy(false)}
 }
 function closePdf(){if(blob.current)URL.revokeObjectURL(blob.current);blob.current=null;setPdf(null)}
 return <Paper component="section" variant="outlined" aria-labelledby="pdf-extraction-heading" sx={{p:{xs:2,sm:3},my:3,overflowWrap:'anywhere'}}>
  <Stack spacing={2}>
   <Stack direction="row" sx={{justifyContent:'space-between',gap:2,flexWrap:'wrap'}}><Typography component="h2" variant="h2" id="pdf-extraction-heading">PDF extraction</Typography><Button variant="outlined" aria-disabled={busy} onClick={()=>{if(!busy)void original()}}>View original PDF</Button></Stack>
   {busy&&<LinearProgress aria-label="Loading PDF extraction"/>}
   {error&&<Alert severity="warning" action={<Button onClick={onRefresh}>Refresh case</Button>}>{error.message}</Alert>}
   {page&&<><Alert severity={['transient_failed','permanent_failed','indeterminate','unavailable'].includes(page.metadata.state)?'warning':'info'}>{messages[page.metadata.state]}</Alert>
    {detail.accepted_analysis&&!page.metadata.current&&<Typography variant="body2">Previous extraction retained. Current owner corrections are shown; previous checks are out of date.</Typography>}
    <TableContainer><Table size="small" aria-label="Extracted PDF fields"><TableHead><TableRow><TableCell>Field</TableCell><TableCell>Original extraction</TableCell><TableCell>Current value</TableCell><TableCell>Source / status</TableCell></TableRow></TableHead><TableBody>{page.items.map(field=><TableRow key={field.field_path}><TableCell component="th" scope="row">{humanLabel(field.field_path.replace(/^header\./,'').replace(/^lines\.([1-5])\./,'Invoice row $1 '))}</TableCell><TableCell>{display(field.original_value)}</TableCell><TableCell>{display(field.value)}{field.method==='correction'&&<Typography variant="caption" component="div">Owner correction</Typography>}</TableCell><TableCell><Typography variant="body2">{humanLabel(field.classification)}</Typography>{field.citations.length>0&&<Button size="small" aria-disabled={busy} onClick={()=>{if(!busy)void quoted(field)}}>Page 1 quote: {humanLabel(field.field_path)}</Button>}{!field.citations_complete&&<Typography variant="caption" component="div">More citations are available in the case sources.</Typography>}</TableCell></TableRow>)}</TableBody></Table></TableContainer>
    {page.next_url&&<Button aria-disabled={busy} onClick={()=>void more()}>Load more extracted fields</Button>}
    <Typography role="status" variant="caption">{page.items.length} fields loaded</Typography>
    <Box component="details"><Typography component="summary" sx={{cursor:'pointer'}}>Extraction details</Typography><Stack spacing={.5} sx={{pt:1}}><Typography variant="body2">Requested model: {page.metadata.requested_model} · Returned model: {page.metadata.returned_model??'Not recorded'}</Typography><Typography variant="body2">Parser: {page.metadata.parser_version} · Prompt: {page.metadata.prompt_version}</Typography><Typography variant="body2">{page.metadata.extraction_id?`Calls in retained record: ${page.metadata.recorded_call_count}. Cached records do not mean new calls.`:'No accepted extraction record.'}</Typography><Typography variant="body2">Recorded usage: {page.metadata.input_tokens===null?'Unknown':`${page.metadata.input_tokens} input / ${page.metadata.output_tokens} output tokens`}</Typography></Stack></Box>
   </>}
  </Stack>
  <Dialog open={quote!==null} onClose={()=>setQuote(null)} fullWidth><DialogTitle>Exact PDF source quote</DialogTitle><DialogContent><Typography variant="body2" sx={{mb:1}}>Page 1 · Original evidence</Typography><Typography component="pre" sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{quote?.text}</Typography>{quote?.incomplete&&<Typography variant="caption">This excerpt is incomplete. More text is available in the original PDF.</Typography>}</DialogContent><DialogActions><Button onClick={()=>setQuote(null)}>Close quote</Button><Button onClick={()=>{setQuote(null);void original()}}>View original PDF</Button></DialogActions></Dialog>
  <Dialog open={pdf!==null} onClose={closePdf} maxWidth="lg" fullWidth><DialogTitle>Original PDF evidence</DialogTitle><DialogContent>{pdf&&<><Typography>{pdf.filename}</Typography><Box component="iframe" title="Original PDF evidence" src={pdf.url+'#page=1'} sx={{border:0,width:'100%',height:'65vh'}}/></>}</DialogContent><DialogActions>{pdf&&<Button component="a" href={pdf.url} download={pdf.filename}>Download original PDF</Button>}<Button onClick={closePdf}>Close PDF</Button></DialogActions></Dialog>
 </Paper>
}
