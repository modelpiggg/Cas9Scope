import { appendFileSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { test as base, expect } from '@playwright/test';

type WorkerTelemetryFixtures = { workerTelemetry: void };

function record(event: string, fields: Record<string, unknown>) {
  const target = process.env.CAS9SCOPE_WORKER_EVENTS_JSONL;
  if (!target) return;
  const file = resolve(process.cwd(), target);
  mkdirSync(dirname(file), { recursive: true });
  appendFileSync(file, `${JSON.stringify({
    timestamp: new Date().toISOString(),
    monotonic_ms: Number(process.hrtime.bigint()) / 1e6,
    event,
    pid: process.pid,
    ...fields,
  })}\n`, 'utf8');
}

export const test = base.extend<WorkerTelemetryFixtures>({
  workerTelemetry: [async ({}, use, workerInfo) => {
    record('worker_created', {
      worker_index: workerInfo.workerIndex,
      parallel_index: workerInfo.parallelIndex,
      configured_workers: workerInfo.config.workers,
      project: workerInfo.project.name,
    });
    try {
      await use();
    } finally {
      record('worker_exiting', {
        worker_index: workerInfo.workerIndex,
        parallel_index: workerInfo.parallelIndex,
        configured_workers: workerInfo.config.workers,
        project: workerInfo.project.name,
      });
    }
  }, { scope: 'worker', auto: true }],
});

export { expect };
