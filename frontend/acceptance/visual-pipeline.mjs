// Production-build visual acceptance against the approved mock. Synthetic API
// observations only: these do not claim real workflow execution or capacity.
import {chromium,expect as baseExpect} from '@playwright/test'
const expect=baseExpect.configure({timeout:20000})
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
const origin=process.env.XS_PROGRESS_ORIGIN??'http://127.0.0.1:5193'
const out=resolve(process.env.XS_PROGRESS_EVIDENCE??'../tasks/evidence/xSyncrAI-078')
mkdirSync(out,{recursive:true})
const mockPath=resolve('../mocks/index.html'),hash=createHash('sha256').update(readFileSync(mockPath)).digest('hex')
if(hash!=='76b882edc91320da351ff2527165748917191c69b773a6c55483a29f04b904ce')throw Error('Approved mock hash changed; review reference drift first')
const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001',id='40000000-0000-4000-8000-000000000001'
const stages=['readiness','extraction','matching','reconciliation','outcomes']
const profile={user:{id,display_name:'Synthetic Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic organization',role:'owner'}]}
const stamp='2026-11-29T19:00:00Z'
let revision=1
function snapshot(s){return {progress_version:'batch-progress-v2',organization_id:org,batch_id:batch,submission_id:id,revision:revision++,observed_at:stamp,last_progress_at:stamp,active_stage:stages[s.stage],processing:s.terminal?'completed':s.running?'running':'queued',observation:['stage-unavailable','unavailable'].includes(s.observation)?'unavailable':s.observation,files:{included:4,ready:4,pending:0,failed:0,excluded:0},execution:{total:s.total,pending:s.queued,running:s.running,completed:s.completed,failed:s.failed,accepted:s.accepted,outcome_pending:s.awaiting,historical:0,invalid:0,superseded:0,sync_available:true,reason_codes:[]},stages:s.stages.map((v,i)=>({stage:stages[i],unit:i===0?'files':'requests',blocked:0,...v}))}}
const browser=await chromium.launch({headless:true}),results=[]
try{
 for(const width of [1440,390]){
  let current,fullOutage=false,summaryOutage=false,activityOutage=false,summaryReads=0,activityReads=0
  const context=await browser.newContext({viewport:{width,height:1000}}),page=await context.newPage(),mock=await context.newPage(),errors=[]
  page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(20000)
  await mock.goto(pathToFileURL(mockPath).href)
  await mock.evaluate(()=>{enterMockWorkspace();openPipelineDesign();processingPreview.playing=false})
  const mockState=async(scenario,stage)=>{
   await mock.evaluate(({scenario,stage})=>{setProcessingScenario(scenario);if(stage!==undefined){processingPreview.stage=stage;refreshProcessingPreview()}}, {scenario,stage})
   return mock.evaluate(()=>processingSnapshot())
  }
  current=snapshot(await mockState('live',0))
  await page.route('**/api/**',async route=>{
   const p=new URL(route.request().url()).pathname;let value={items:[],next_cursor:null},status=200
   if(p.endsWith('/auth/me'))value=profile
   else if(p.includes('/analysis-progress')){value={items:[current],next_cursor:null};if(fullOutage)status=503}
   else if(p.endsWith('/progress/outcomes')){summaryReads++;value={summary_version:'accepted-run-outcomes-v1',organization_id:org,batch_id:batch,submission_id:id,observed_at:stamp,basis:'recorded_run_acceptance',total:current.execution.total,accepted:current.execution.accepted,auto_cleared:Math.min(6,current.execution.accepted),review_required:Math.max(0,current.execution.accepted-6),human_resolved:0,unavailable:0,historical:0,invalid:0,superseded:0};if(fullOutage||summaryOutage)status=503}
   else if(p.endsWith('/progress/v2')||p.endsWith('/progress')){value=current;if(fullOutage)status=503}
   else if(p.endsWith('/execution')){value=current.execution;if(fullOutage)status=503}
   else if(p.endsWith('/progress/requests')){activityReads++;value={items:[{request_id:id,observation:null}],next_cursor:null};if(activityOutage)status=503}
   else if(p.endsWith('/execution/requests'))value={items:[{id,processing:'completed',last_error:null}],next_cursor:null}
   await route.fulfill({status,contentType:'application/json',body:JSON.stringify(value)})
  })
  const open=async()=>{await page.getByRole('button',{name:'View progress',exact:true}).first().click();await expect(page.getByRole('dialog')).toBeVisible()}
  const capture=async(name)=>{
   // Only the body may scroll: clipped announcements must not enlarge the paper.
   await expect.poll(()=>page.getByRole('dialog').evaluate(e=>e.scrollHeight<=e.clientHeight+1&&e.scrollWidth<=e.clientWidth+1)).toBe(true)
   await page.locator('.MuiDialogContent-root').evaluate(e=>e.scrollTop=e.scrollHeight)
   await page.getByRole('dialog').evaluate(e=>e.scrollTop=100000)
   await expect(page.getByRole('button',{name:'Close progress',exact:true})).toBeInViewport()
   await expect(page.getByRole('button',{name:'Continue browsing',exact:true})).toBeInViewport()
   await expect.poll(()=>page.getByRole('dialog').evaluate(e=>e.scrollTop)).toBe(0)

   await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
   await expect.poll(()=>page.locator('.MuiDialogContent-root').evaluate(e=>e.scrollWidth<=e.clientWidth+1)).toBe(true)
   await expect.poll(()=>page.locator('.workload-stat span').evaluateAll(nodes=>nodes.every(e=>e.scrollWidth<=e.clientWidth+1))).toBe(true)
   await page.locator('.MuiDialogContent-root').evaluate(e=>e.scrollTop=0)
   await mock.locator('.modal-body').evaluate(e=>e.scrollTop=0)
   await mock.evaluate(()=>document.activeElement?.blur())
   await page.screenshot({path:`${out}/app-${name}-${width}.png`,animations:'disabled'})
   await mock.screenshot({path:`${out}/mock-${name}-${width}.png`,animations:'disabled'})
  }
  await page.goto(origin+'/evaluation');await open()
  for(let i=0;i<5;i++){
   const s=await mockState('live',i);current=snapshot(s)
   // Listener is installed before the refresh action, avoiding a response race.
   await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/progress/v2')),page.getByRole('button',{name:'Refresh progress',exact:true}).click()])
   await expect(page.locator('.pipeline-scene')).toHaveAttribute('data-stage',stages[i])
   if(i>0)await expect(page.locator('.pipeline-scene')).toHaveAttribute('data-running','true')
   await capture(stages[i])
  }
  for(const scenario of ['concurrent','stage-unavailable','disconnected','stalled','failure','completed','recap','large']){
   const s=await mockState(scenario),target=s.stage
   // Start a fresh presentation at the target stage while observations are
   // available, then deliver the fault/terminal observation to the same run.
   current=snapshot(s);current.observation='available'
   await page.reload();await open();await expect(page.locator('.pipeline-scene')).toHaveAttribute('data-stage',stages[target])
   current=snapshot(s);fullOutage=scenario==='disconnected'
   await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/progress/v2')),page.getByRole('button',{name:'Refresh progress',exact:true}).click()])
   if(scenario==='stage-unavailable'||scenario==='disconnected')await expect(page.getByRole('alert').filter({hasText:'Stage progress could not be refreshed'})).toBeVisible()
   if(['stage-unavailable','disconnected','stalled','completed','recap'].includes(scenario))await expect(page.locator('.pipeline-scene')).toHaveAttribute('data-running','false')
   if(scenario==='large')await expect(page.locator('.request-tile')).toHaveCount(0)
   if(scenario==='completed')await expect(page.getByText('9 need review',{exact:true})).toBeVisible()
   await capture(scenario);fullOutage=false
  }
  // Independently failed activity and post-terminal outcome-summary recovery.
  current=snapshot(await mockState('completed'));summaryOutage=true
  await page.reload();await open();await expect(page.getByText(/Accepted-run outcome summary could not/)).toBeVisible()
  const failedReads=summaryReads;summaryOutage=false
  await expect.poll(()=>summaryReads,{timeout:15000}).toBeGreaterThan(failedReads)
  await expect(page.getByText(/Accepted-run outcome summary could not/)).toHaveCount(0)
  await expect(page.getByText('9 need review',{exact:true})).toBeVisible()
  expect(activityReads).toBe(0)
  await page.getByText('Request activity',{exact:true}).click();await expect(page.getByRole('cell',{name:id.slice(0,8)})).toBeVisible()
  await page.getByText('Processing details',{exact:true}).click()
  await page.getByText('Request activity',{exact:true}).scrollIntoViewIfNeeded()
  await page.screenshot({path:`${out}/app-expanded-${width}.png`,animations:'disabled'})
  await page.getByText('Request activity',{exact:true}).click()
  await page.getByRole('checkbox',{name:'Pause motion',exact:true}).check()
  await expect(page.locator('.pipeline')).toHaveClass(/motion-off/)
  await page.emulateMedia({reducedMotion:'reduce'})
  await expect.poll(()=>page.locator('[aria-current="step"]').evaluate(e=>getComputedStyle(e).transitionDuration)).toBe('0s')
  await page.keyboard.press('Escape');await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('button',{name:'View progress',exact:true}).first()).toBeFocused()
  await page.reload();await open();await expect(page.getByRole('dialog')).toBeVisible()
  expect(errors).toEqual([])
  results.push({width,matchedScenes:5,matchedScenarios:9,unknownStageAndFullOutage:true,boundedLargeBatch:true,terminalSummaryRecovery:true,activityOnDemand:true,reducedMotion:true,keyboardFocus:true,reloadDiscovery:true,pageErrors:errors})
  await context.close()
 }
 writeFileSync(out+'/browser-results.json',JSON.stringify({kind:'production build with synthetic API observations; not worker E2E',origin,mockSha256:hash,productionIndexSha256:createHash('sha256').update(readFileSync(resolve('dist/index.html'))).digest('hex'),paidProviderCalls:0,results},null,2)+'\n')
 console.log('PASS expanded processing scenes/scenarios at 1440px and 390px; matched mock captures, summary recovery, activity, focus and reduced motion')
}finally{await browser.close()}
