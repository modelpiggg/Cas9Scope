const fs = require('node:fs');
const path = require('node:path');
const { monitorEventLoopDelay } = require('node:perf_hooks');

class DiagnosticReporter {
  constructor(options = {}) {
    this.file = path.resolve(options.outputFile || process.env.CAS9SCOPE_REPORTER_JSONL || '../artifacts/playwright-runner.jsonl');
    this.startedAt = 0;
    this.eventLoopDelay = null;
    this.eventLoopTimer = null;
  }

  write(event, fields = {}) {
    const row = { timestamp: new Date().toISOString(), monotonic_ms: Number(process.hrtime.bigint()) / 1e6, pid: process.pid, event, ...fields };
    fs.mkdirSync(path.dirname(this.file), { recursive: true });
    fs.appendFileSync(this.file, `${JSON.stringify(row)}\n`, { encoding: 'utf8', flush: true });
  }

  onBegin(config, suite) {
    this.startedAt = Number(process.hrtime.bigint()) / 1e6;
    this.eventLoopDelay = monitorEventLoopDelay({ resolution: 20 });
    this.eventLoopDelay.enable();
    this.eventLoopTimer = setInterval(() => {
      const h = this.eventLoopDelay;
      if (!h) return;
      this.write('eventLoopDelaySample', {
        mean_ms: Number(h.mean) / 1e6,
        max_ms: Number(h.max) / 1e6,
        p99_ms: Number(h.percentile(99)) / 1e6,
      });
      h.reset();
    }, 5_000);
    this.write('onBegin', {
      workers: config.workers,
      fully_parallel: config.fullyParallel,
      timeout_ms: config.timeout,
      expect_timeout_ms: config.expect?.timeout ?? null,
      projects: config.projects.map(project => project.name),
      total_tests: suite.allTests().length,
    });
  }

  onTestBegin(test, result) {
    this.write('onTestBegin', { title: test.titlePath(), worker_index: result.workerIndex, retry: result.retry, timeout_ms: test.timeout });
  }

  onStepBegin(test, result, step) {
    this.write('onStepBegin', { title: test.titlePath(), worker_index: result.workerIndex, retry: result.retry, step_title: step.title, category: step.category });
  }

  onStepEnd(test, result, step) {
    this.write('onStepEnd', { title: test.titlePath(), worker_index: result.workerIndex, retry: result.retry, step_title: step.title, category: step.category, duration_ms: step.duration, error: step.error?.message });
  }

  onTestEnd(test, result) {
    this.write('onTestEnd', { title: test.titlePath(), worker_index: result.workerIndex, retry: result.retry, elapsed_ms: result.duration, status: result.status, expected_status: test.expectedStatus, error: result.error?.message, errors: result.errors?.map(error => error.message) });
  }

  onError(error) {
    this.write('onError', { error: error.message, stack: error.stack });
  }

  onEnd(result) {
    if (this.eventLoopTimer) clearInterval(this.eventLoopTimer);
    this.eventLoopDelay?.disable();
    const eventLoopDelay = this.eventLoopDelay;
    this.write('onEnd', { elapsed_ms: this.startedAt ? Number(process.hrtime.bigint()) / 1e6 - this.startedAt : null, status: result.status, failed: result.failed, timed_out: result.timedOut, interrupted: result.interrupted });
    if (eventLoopDelay) this.write('eventLoopDelayFinal', {
      mean_ms: Number(eventLoopDelay.mean) / 1e6,
      max_ms: Number(eventLoopDelay.max) / 1e6,
      p99_ms: Number(eventLoopDelay.percentile(99)) / 1e6,
    });
  }
}

module.exports = DiagnosticReporter;
