import {render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {afterEach,expect,it,vi} from 'vitest'
import {MemoryRouter} from 'react-router'
import {CaseComparison} from './CaseComparison'
import {id,org,row,outcomes} from './fixtures.test-support'
import type {CaseDetail} from './api'
const invoice=()=>row({accepted_analysis:{id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current:true}}) as CaseDetail
afterEach(()=>vi.unstubAllGlobals())
it('keeps exact accepted measures, shared interpretation and keyboard-scrollable comparison context',async()=>{
 const values=outcomes([{id,check_type:'unit_price_vs_po',result:'fail',scope:'line',compared:{invoice_price:'9007199254740993.012345',po_price:'100.01',price_variance:'0.02'},sentence:'Recorded price comparison.',sentence_url:`/api/v1/organizations/${org}/cases/${id}/values/explanations/${id}`,incomplete:false}])
 const fetcher=vi.fn(async()=>new Response(JSON.stringify(values)));vi.stubGlobal('fetch',fetcher)
 render(<MemoryRouter><CaseComparison invoice={invoice()} unauthorized={()=>{}}/></MemoryRouter>)
 expect(fetcher).not.toHaveBeenCalled()
 await userEvent.click(screen.getByText('Invoice, purchase order and receipt comparison'))
 expect(await screen.findByText('9007199254740993.012345')).toBeVisible()
 expect(screen.getByText('Recorded total price variance: 0.02')).toBeVisible()
 const region=screen.getByRole('region',{name:'Accepted comparison values'});expect(region).toHaveAttribute('tabindex','0')
 expect(within(region).getAllByText('Not available')).toHaveLength(1)
 expect(fetcher).toHaveBeenCalledTimes(1)
 expect(fetcher.mock.calls[0].length).toBeGreaterThan(0)
})
it('rejects a comparison bound to another input revision instead of mixing accepted observations',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(outcomes([],{input_revision:'2'})))))
 render(<MemoryRouter><CaseComparison invoice={invoice()} unauthorized={()=>{}}/></MemoryRouter>)
 await userEvent.click(screen.getByText('Invoice, purchase order and receipt comparison'))
 expect(await screen.findByRole('alert')).toHaveTextContent('Comparisons unavailable')
 expect(screen.queryByRole('table')).not.toBeInTheDocument()
})
