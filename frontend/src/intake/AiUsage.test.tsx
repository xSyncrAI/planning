import { act, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { AiUsage } from './AiUsage'
import { type BatchUsage, type IntakeClient, createIntakeClient, validUsage } from './api'

const org='00000000-0000-0000-0000-000000000001',batch='00000000-0000-0000-0000-000000000002'
function value():BatchUsage {
  const zero={call_count:0,unconfirmed_calls:0,unknown_usage_calls:0,input_tokens:0,output_tokens:0}
  return {organization_id:org,batch_id:batch,call_count:2,unconfirmed_calls:1,unknown_usage_calls:1,input_tokens:100,output_tokens:25,total_tokens:125,stages:[{stage:'extraction',...zero},{stage:'matching',...zero,call_count:2,unconfirmed_calls:1,unknown_usage_calls:1,input_tokens:100,output_tokens:25},{stage:'explanation',...zero}]}
}
afterEach(()=>vi.useRealTimers())
it('shows partial totals and unconfirmed attempts without claiming complete usage',async()=>{
  render(<AiUsage client={{usage:vi.fn().mockResolvedValue(value())} as unknown as IntakeClient} batchId={batch} signal={new AbortController().signal}/>)
  expect(await screen.findByText('125')).toBeVisible()
  expect(screen.getByText('Total tokens (known)')).toBeVisible()
  expect(screen.getByText(/1 call attempts have unknown token usage/)).toBeVisible()
  expect(screen.getByText(/Matching: 2 calls/)).toBeVisible()
})
it('removes stale totals on failure and never labels unavailable usage as zero',async()=>{
  const usage=vi.fn().mockResolvedValueOnce(value()).mockRejectedValue(new Error())
  render(<AiUsage client={{usage} as unknown as IntakeClient} batchId={batch} signal={new AbortController().signal}/>)
  await screen.findByText('125')
  await act(async()=>{screen.getByRole('button',{name:'Refresh AI usage'}).click()})
  expect(await screen.findByText(/AI usage is unavailable/)).toBeVisible()
  expect(screen.queryByText('125')).not.toBeInTheDocument()
})
it('polls without overlap and stops on unmount',async()=>{
  vi.useFakeTimers()
  const usage=vi.fn().mockResolvedValue(value())
  const view=render(<AiUsage client={{usage} as unknown as IntakeClient} batchId={batch} signal={new AbortController().signal}/>)
  await act(async()=>{})
  await act(async()=>vi.advanceTimersByTimeAsync(10_000))
  expect(usage).toHaveBeenCalledTimes(2)
  view.unmount()
  await act(async()=>vi.advanceTimersByTimeAsync(20_000))
  expect(usage).toHaveBeenCalledTimes(2)
})
it('rejects inconsistent counters and foreign batch responses',async()=>{
  expect(validUsage(value())).toBe(true)
  expect(validUsage({...value(),total_tokens:999})).toBe(false)
  expect(validUsage({...value(),call_count:3})).toBe(false)
  const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify({...value(),batch_id:org}),{status:200}))
  const client=createIntakeClient(org,new AbortController().signal,vi.fn(),fetcher)
  await expect(client.usage(batch)).rejects.toBeInstanceOf(Error)
  await waitFor(()=>expect(fetcher).toHaveBeenCalledTimes(1))
})
