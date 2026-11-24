import {afterEach,expect,it,vi} from 'vitest'
import {render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {PdfExtraction} from './PdfExtraction'
import {createPdfReader,PdfReadError,type PdfField,type PdfMetadata} from './pdfReads'
import {org,id,row} from './fixtures.test-support'
import type {CaseDetail} from './api'
import type {ReadContext} from './sourceReads'
const analysis='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const base=`/api/v1/organizations/${org}/cases/${id}/extraction`
const content=`/api/v1/organizations/${org}/documents/${id}/content`
const context:ReadContext={input_revision:'1',case_version:'1',accepted_result_id:analysis,analysis_current:true}
const field=():PdfField=>({field_path:'header.invoice_total',line_id:null,original_value:'9007199254740993.01',value:'9007199254740993.01',classification:'present',original_classification:'present',method:'openai',correction_id:null,original_raw_preview:'9007199254740993.01',original_raw_complete:true,original_raw_url:base+'/fields/header.invoice_total?version=1&record='+id,citations:[{region:'r1',page:1,bbox:[0,0,100,100],start:0,end:19,text_preview:'9007199254740993.01',text_complete:true,text_url:base+'/fields/header.invoice_total?version=1&record='+id+'&region=r1',content_url:content}],citations_complete:true,citation_count:1})
const body=():{organization_id:string;case_id:string;context:ReadContext;metadata:PdfMetadata;items:PdfField[];next_cursor:string|null;next_url:string|null}=>({organization_id:org,case_id:id,context,metadata:{state:'completed',current:true,document_id:id,preparation_id:id,extraction_id:id,requested_model:'gpt-4.1-mini',returned_model:'gpt-4.1-mini-2025-04-14',prompt_version:'invoice-extraction-v1',parser_version:'pdf-regions-v1/pdfplumber-0.11.10',schema_version:'durable-extraction-v1',recorded_call_count:1,input_tokens:100,output_tokens:50,failure_code:null,content_url:content},items:[field()],next_cursor:null,next_url:null})
const detail=()=>({...row(),extraction_url:base,accepted_analysis:{id:analysis,current:true}} as CaseDetail)
const json=(v:unknown)=>new Response(JSON.stringify(v))
afterEach(()=>vi.unstubAllGlobals())

it('retains exact decimal strings and rejects a foreign source URL before use',async()=>{
 const wire=body();const fetcher=vi.fn(async()=>json(wire))
 const reader=createPdfReader(org,id,id,context,new AbortController().signal,vi.fn(),fetcher)
 expect((await reader.page()).items[0].value).toBe('9007199254740993.01')
 wire.items[0].citations[0].content_url='https://example.invalid/private'
 await expect(reader.page()).rejects.toBeInstanceOf(PdfReadError)
 expect(fetcher).toHaveBeenCalledTimes(2)
})

it.each(['case','version','source','continuation'])('rejects a mismatched %s binding',async change=>{
 const wire=body()
 if(change==='case')wire.case_id=analysis
 if(change==='version')wire.context={...context,case_version:'2'}
 if(change==='source')wire.metadata.document_id=analysis
 if(change==='continuation')Object.assign(wire,{next_cursor:'opaque',next_url:'https://example.invalid/?cursor=opaque&limit=25'})
 const reader=createPdfReader(org,id,id,context,new AbortController().signal,vi.fn(),vi.fn(async()=>json(wire)))
 await expect(reader.page()).rejects.toBeInstanceOf(PdfReadError)
})

it('shows original and owner-corrected values and opens an exact page quote with keyboard access',async()=>{
 const wire=body();wire.items[0]={...field(),value:'20.00',method:'correction',correction_id:id}
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path.includes('/fields/')?json({text:'9007199254740993.01',offset:0,next_offset:null,next_url:null,encoding:'text'}):json(wire)))
 render(<PdfExtraction org={org} detail={detail()} unauthorized={vi.fn()} onRefresh={vi.fn()}/>)
 const table=within(await screen.findByRole('table',{name:'Extracted PDF fields'}))
 expect(table.getByText('9007199254740993.01')).toBeVisible()
 expect(table.getByText('20.00')).toBeVisible()
 expect(table.getByText('Owner correction')).toBeVisible()
 const button=table.getByRole('button',{name:/Page 1 quote/});button.focus();await userEvent.keyboard('{Enter}')
 const quote=within(await screen.findByRole('dialog',{name:'Exact PDF source quote'}))
 expect(quote.getByText('9007199254740993.01')).toBeVisible()
 await userEvent.click(quote.getByRole('button',{name:'Close quote'}))
 expect(button).toHaveFocus()
 expect(screen.queryByRole('button',{name:/extract now|approve|clear/i})).not.toBeInTheDocument()
})

it('keeps pending fields unknown and distinguishes a genuine missing field',async()=>{
 const wire=body();const pendingContext={...context,accepted_result_id:null,analysis_current:false}
 Object.assign(wire,{context:pendingContext,metadata:{...wire.metadata,state:'pending',current:false,extraction_id:null,recorded_call_count:0,input_tokens:null,output_tokens:null},items:[{...field(),field_path:'header.tax',original_raw_url:base+'/fields/header.tax?version=1&record=pending',original_value:null,value:null,classification:'unknown',original_classification:'unknown',method:'pending',citations:[],citation_count:0,original_raw_preview:null}]})
 vi.stubGlobal('fetch',vi.fn(async()=>json(wire)))
 const view=render(<PdfExtraction org={org} detail={{...detail(),accepted_analysis:null}} unauthorized={vi.fn()} onRefresh={vi.fn()}/>)
 expect(await screen.findByText('Invoice fields are unknown until analysis finishes.')).toBeVisible()
 expect(within(screen.getByRole('table')).getAllByText('Unknown').length).toBeGreaterThan(0)
 Object.assign(wire,{context,metadata:body().metadata,items:[{...field(),field_path:'header.tax',original_raw_url:base+'/fields/header.tax?version=1&record='+id,original_value:null,value:null,classification:'missing',original_classification:'missing',method:'openai',citations:[],citation_count:0,original_raw_preview:null}]})
 view.rerender(<PdfExtraction org={org} detail={detail()} unauthorized={vi.fn()} onRefresh={vi.fn()}/>)
 expect(await screen.findByText('Missing')).toBeVisible()
 expect(within(screen.getByRole('table')).queryByText('0')).not.toBeInTheDocument()
})

it.each(['transient_failed','indeterminate','unavailable'] as const)('reports %s without dispatching another extraction',async state=>{
 const wire=body();wire.metadata={...wire.metadata,state,failure_code:'extraction_'+state}
 if(state==='unavailable')Object.assign(wire.metadata,{current:false,extraction_id:null,recorded_call_count:0,input_tokens:null,output_tokens:null})
 if(state==='unavailable')wire.context={...context,analysis_current:false,accepted_result_id:null}
 Object.assign(wire,{items:[{...field(),original_raw_url:base+'/fields/header.invoice_total?version=1&record='+(state==='unavailable'?'pending':id),original_value:null,value:null,classification:'unknown',original_classification:'unknown',original_raw_preview:null,method:'unavailable',citations:[],citation_count:0}]})
 const fetcher=vi.fn(async()=>json(wire));vi.stubGlobal('fetch',fetcher)
 render(<PdfExtraction org={org} detail={state==='unavailable'?{...detail(),accepted_analysis:null}:detail()} unauthorized={vi.fn()} onRefresh={vi.fn()}/>)
 expect(await screen.findByRole('alert')).toBeVisible()
 expect(fetcher).toHaveBeenCalledTimes(1)
 expect(screen.queryByRole('button',{name:/retry extraction|extract now/i})).not.toBeInTheDocument()
})
