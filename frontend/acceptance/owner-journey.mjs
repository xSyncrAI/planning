// Only the uniquely owned 069 harness supplies worker identity. Business responses
// are never intercepted: process pauses make durable progress observable.
import {expect} from '@playwright/test'
import {execFileSync} from 'node:child_process'
import {writeFileSync} from 'node:fs'

export async function cleanJourney({page,context,config,upload,accepted,row,pass}) {
 const url=await upload('069 clean connected intake',row('clean069','CLEAN-069',2))
 const batch=new URL(url).pathname.split('/').at(-1)
 execFileSync('docker',['stop',config.worker],{stdio:'pipe',timeout:60000})
 try {
  await page.getByRole('button',{name:'Start analysis',exact:true}).click()
  const dialog=page.getByRole('dialog',{name:'Batch processing',exact:true})
  await expect(dialog).toBeVisible()
  await page.getByRole('button',{name:'Continue browsing',exact:true}).click()
  await page.goto(config.origin+'/overview')
  await page.getByRole('button',{name:'View progress',exact:true}).first().click()
  await expect(dialog).toBeVisible()
  await page.keyboard.press('Escape')
  await page.reload()
  await page.getByRole('button',{name:'View progress',exact:true}).first().click()
  await expect(dialog).toBeVisible()
  await page.screenshot({path:config.evidence+'/real-progress.png',fullPage:true})
  await page.keyboard.press('Escape')
 } finally {execFileSync('docker',['start',config.worker],{stdio:'pipe',timeout:60000})}
 await accepted(url,1)
 const api=config.origin+'/api/v1/organizations/'+config.org
 const list=await context.request.get(api+'/cases?batch_id='+batch+'&limit=1')
 expect(list.ok()).toBe(true)
 const body=await list.json();expect(body.items).toHaveLength(1)
 const clean=body.items[0];expect(clean.invoice_number).toBe('CLEAN-069')
 const detailResponse=await context.request.get(api+'/cases/'+clean.id)
 expect(detailResponse.ok()).toBe(true)
 const detail=await detailResponse.json()
 expect(detail.state.current_outcome).toBe('auto_cleared')
 const batchResponse=await context.request.get(api+'/batches/'+batch)
 expect(batchResponse.ok()).toBe(true)
 const recorded=await batchResponse.json();expect(recorded.finalization.included_document_ids.length).toBeGreaterThan(0)
 // Discovery is organization scoped, so retain the authoritative batch detail
 // and assert the exact submission through the batch's readiness projection.
 const readiness=await context.request.get(api+'/batches/'+batch+'/analysis-readiness')
 expect(readiness.ok()).toBe(true)
 const ready=await readiness.json();expect(ready.submission.id).toBeTruthy()
 const progressResponse=await context.request.get(api+'/batches/'+batch+'/analysis-submissions/'+ready.submission.id+'/progress')
 expect(progressResponse.ok()).toBe(true)
 const progress=await progressResponse.json()
 expect(progress.batch_id).toBe(batch);expect(progress.execution.accepted).toBe(1)
 await page.goto(config.origin+'/overview')
 await page.getByRole('heading',{name:'Where attention is needed',exact:true}).waitFor()
 const summaryResponse=await context.request.get(api+'/summary');expect(summaryResponse.ok()).toBe(true)
 const summary=await summaryResponse.json()
 await expect(page.getByRole('region',{name:'Auto-cleared',exact:true})).toContainText(summary.cases.outcomes.auto_cleared)
 await page.goto(config.origin+'/review?batch_id='+batch+'&limit=25')
 await page.getByRole('button',{name:'Open CLEAN-069 '+clean.id,exact:true}).click()
 await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor()
 await page.getByRole('link',{name:'View source evidence',exact:true}).click()
 await page.getByRole('heading',{name:'Batch files',level:1,exact:true}).waitFor()
 await page.reload();await page.getByRole('heading',{name:'Batch files',level:1,exact:true}).waitFor()
 writeFileSync(config.evidence+'/connected-lineage.json',JSON.stringify({batch,case:clean.id,submission:ready.submission.id,documents:recorded.finalization.included_document_ids,execution:progress.execution,method:'real browser intake and durable workers; no seeded cases or response fulfillment'},null,2)+'\n')
 pass('069 real intake-to-clearance identity, paused-worker progress/navigation/reload, authoritative counts and original-evidence navigation')
}
