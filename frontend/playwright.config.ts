import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './acceptance', workers: 1, retries: 0, timeout: 180_000,
  reporter: [['./acceptance/reporter.cjs']],
  outputDir: (process.env.XS_ACCOUNT_EVIDENCE??'../output/account-acceptance')+'/artifacts',
  use: { baseURL: process.env.XS_ACCEPTANCE_ORIGIN, browserName: 'chromium', actionTimeout: 10_000, navigationTimeout: 15_000, trace: 'off', video: 'off', screenshot: 'off' },
})
