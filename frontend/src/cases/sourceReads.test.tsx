import {StrictMode} from 'react'
import {afterEach,expect,it,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {CaseSources} from './CaseSources'
import {sourceReader,type ReadContext} from './sourceReads'
import {clearReviewRecovery,saveSourceIntent,verifyReviewAuthority} from './reviewRecovery'
import {org,id} from './fixtures.test-support'
const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const base=`/api/v1/organizations/${org}/cases/${id}`
const context:ReadContext={input_revision:'1',case_version:'2',accepted_result_id:a,analysis_current:true}
const line={id:a,line_id:a,line_number:1,po_line_number:1,item_code:'ITM-1',quantity:'60',unit:'EA',unit_price:'9007199254740993.012345',line_amount:'3600'}
const citation={id:a,document_id:id,field_path:'invoice.unit_price',location_kind:'csv',record_number:2,column_name:'unit_price',page:null,header_name:null,char_start:null,char_end:null,method:'normalized',text_url:base+'/values/citations/'+a,document_provenance_url:`/api/v1/organizations/${org}/documents/${id}/provenance`}
const page=(items:unknown[],overrides={})=>({context,items,next_cursor:null,next_url:null,...overrides})
function reader(end=vi.fn(),signal=new AbortController().signal){return sourceReader(org,id,context,signal,end)}
afterEach(()=>{clearReviewRecovery();vi.unstubAllGlobals()})
it('preserves current line decimals exactly and uses only scoped GETs',async()=>{
 const fetcher=vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(page([line]))));vi.stubGlobal('fetch',fetcher)
 const result=await reader().lines();expect(result.items[0].unit_price).toBe('9007199254740993.012345')
 expect(fetcher).toHaveBeenCalledWith(base+'/lines',expect.objectContaining({credentials:'same-origin',cache:'no-store'}))
 expect(fetcher.mock.calls[0][1]).not.toHaveProperty('method')
})
it.each(['input_revision','case_version','accepted_result_id','analysis_current'])('refuses %s drift rather than mixing revisions',async key=>{
 vi.stubGlobal('fetch',vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(page([line],{context:{...context,[key]:key==='analysis_current'?false:'changed'}})))))
 await expect(reader().lines()).rejects.toMatchObject({status:409})
})
it.each(['https://elsewhere.test','/api/v1/organizations/'+a+'/cases/'+id+'/lines?cursor=x',base+'/citations?cursor=x',base+'/lines?cursor=x&url=https://elsewhere.test'])('rejects foreign or malformed continuation %s without a dispatch',async next=>{
 const fetcher=vi.fn();vi.stubGlobal('fetch',fetcher)
 await expect(reader().lines(next)).rejects.toThrow();expect(fetcher).not.toHaveBeenCalled()
})
it('accepts a valid bounded next page and refuses duplicate records',async()=>{
 const next=base+'/lines?limit=25&cursor=next'
 const fetcher=vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(page([line],{next_url:next,next_cursor:'next'}))));vi.stubGlobal('fetch',fetcher)
 expect((await reader().lines()).next_url).toBe(next)
 await reader().lines(next);expect(fetcher.mock.calls[1][0]).toBe(next)
 fetcher.mockImplementation(async()=>new Response(JSON.stringify(page([line,line]))))
 await expect(reader().lines()).rejects.toThrow()
})
it('refuses a citation with a foreign fragment URL before fetching its text',async()=>{
 vi.stubGlobal('fetch',vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(page([{...citation,text_url:'https://elsewhere.test'}])))))
 await expect(reader().citations()).rejects.toThrow()
})
it('rechecks the revision before and after quoted text and labels excerpts',async()=>{
 const fetcher=vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/values/')?{text:'105',offset:0,encoding:'text',next_offset:3,next_url:citation.text_url+'?offset=3'}:page([]))));vi.stubGlobal('fetch',fetcher)
 expect(await reader().quotedText(citation)).toEqual({text:'105',truncated:true})
 expect(fetcher.mock.calls.map(c=>c[0])).toEqual([base+'/citations?limit=1',citation.text_url,base+'/citations?limit=1'])
 fetcher.mockImplementationOnce(async()=>new Response(JSON.stringify(page([])))).mockImplementationOnce(async()=>new Response(JSON.stringify({text:'unsafe stale value',offset:0,encoding:'text',next_offset:null,next_url:null}))).mockImplementationOnce(async()=>new Response(JSON.stringify(page([],{context:{...context,case_version:'3'}}))))
 await expect(reader().quotedText(citation)).rejects.toMatchObject({status:409})
})
it('ends the session on 401 and treats 403 as denial',async()=>{
 const end=vi.fn();const fetcher=vi.fn<typeof fetch>(async()=>new Response('{}',{status:401}));vi.stubGlobal('fetch',fetcher)
 await expect(reader(end).citations()).rejects.toMatchObject({status:401});expect(end).toHaveBeenCalledOnce()
 fetcher.mockImplementation(async()=>new Response('{}',{status:403}));await expect(reader(end).lines()).rejects.toMatchObject({status:403});expect(end).toHaveBeenCalledOnce()
})
it('supports StrictMode attachment and shows actual quoted cells as plain text',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/lines')?page([line]):path.includes('/values/')?{text:'<img src=x onerror=alert(1)>',offset:0,encoding:'text',next_offset:null,next_url:null}:page([citation])))))
 render(<StrictMode><CaseSources org={org} caseId={id} context={context} currency="USD" unauthorized={vi.fn()}/></StrictMode>)
 expect(await screen.findByText('9007199254740993.012345 USD')).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 expect(await screen.findByText('CSV row 2 · Column: unit_price')).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Show quoted value'}))
 expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeVisible()
 expect(screen.queryByRole('img')).not.toBeInTheDocument()
 expect(screen.getByRole('link',{name:'Open source document'})).toHaveAttribute('href',`/api/v1/organizations/${org}/documents/${id}/content`)
})
it('clears loaded lines and quotations after a denied evidence read',async()=>{
 const fetcher=vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(page([line]))));vi.stubGlobal('fetch',fetcher)
 render(<CaseSources org={org} caseId={id} context={context} currency="USD" unauthorized={vi.fn()}/>)
 await screen.findByText('ITM-1');fetcher.mockImplementation(async()=>new Response('{}',{status:403}))
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 expect(await screen.findByRole('alert')).toHaveTextContent('no longer available');expect(screen.queryByText('ITM-1')).not.toBeInTheDocument()
})

it('reads a complete current classification JSON only between matching context checks',async()=>{const f=vi.fn<typeof fetch>(async url=>new Response(JSON.stringify(String(url).includes('/values/')?{encoding:'json',offset:0,text:'{"tax":"missing","invoice_total":"valid"}',next_offset:null,next_url:null}:page([]))));vi.stubGlobal('fetch',f);expect(await reader().classifications('revisions',a)).toEqual({tax:'missing',invoice_total:'valid'});expect(f.mock.calls.map(([url])=>url)).toEqual([base+'/citations?limit=1',base+'/values/revisions/'+a,base+'/citations?limit=1'])})
it('does not parse incomplete interpretation JSON or accept drift after its read',async()=>{let read=0;vi.stubGlobal('fetch',vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(++read===2?{encoding:'json',offset:0,text:'{"tax":',next_offset:7,next_url:base+'/values/revisions/'+a+'?offset=7'}:page([])))));expect(await reader().classifications('revisions',a)).toBeNull();read=0;vi.stubGlobal('fetch',vi.fn<typeof fetch>(async()=>new Response(JSON.stringify(++read===2?{encoding:'json',offset:0,text:'{"tax":"valid"}',next_offset:null,next_url:null}:page([],{context:read===3?{...context,case_version:'3'}:context})))));await expect(reader().classifications('revisions',a)).rejects.toMatchObject({status:409})})

it('restores authorized source references with document-ID fallback when filename lookup alone is unavailable',async()=>{
 verifyReviewAuthority({user:{id:a,email:'synthetic@example.test',display_name:'Synthetic'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic',role:'owner'}]},org,'/review/'+id)
 saveSourceIntent(id,{lineUrl:'',lineTrail:[],blockUrl:'',blockTrail:[],sourcePage:0,document:'',query:'',derived:false,showCitations:true,quoteId:null})
 vi.stubGlobal('fetch',vi.fn<typeof fetch>(async url=>{const path=String(url);if(path.includes('/batches/'))return new Response('{}',{status:503});return new Response(JSON.stringify(page(path.includes('/citations')?[citation]:[line])))}))
 render(<CaseSources org={org} caseId={id} batchId={a} context={context} currency="USD" unauthorized={vi.fn()}/>);expect(await screen.findByText('Document names could not be loaded. Sources are identified by document ID.')).toBeVisible();expect(screen.getByRole('heading',{name:'Current invoice lines'})).toBeVisible();expect(screen.getByRole('button',{name:'Show quoted value'})).toBeVisible()
})
