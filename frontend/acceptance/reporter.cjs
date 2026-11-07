// Never serialize Playwright errors: assertion details can include email-link secrets.
module.exports = class {
  onBegin(_, suite) { process.stdout.write(`Discovered ${suite.allTests().length} acceptance test(s)\n`) }
  onTestEnd(test, result) { process.stdout.write(`${result.status}: ${test.title} ${result.error?.stack?.match(/lifecycle\.spec\.ts:\d+:\d+/)?.[0] || ""}\n`) }
  onStdOut(chunk) { const line = String(chunk); if (/^(PASS |STAGE )/.test(line)) process.stdout.write(line) }
  onError() { process.stdout.write('Acceptance runner failed; check prerequisites.\n') }
}
