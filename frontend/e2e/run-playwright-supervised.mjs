import { spawn, execFile } from 'node:child_process';
import { monitorEventLoopDelay } from 'node:perf_hooks';
import { appendFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '..');
const output = resolve(process.env.CAS9SCOPE_SUPERVISOR_DIR || '../artifacts/playwright-supervised');
const safetyMs = Number(process.env.CAS9SCOPE_SUPERVISOR_SAFETY_MS || 240_000);
const closeGraceMs = Number(process.env.CAS9SCOPE_SUPERVISOR_CLOSE_GRACE_MS || 8_000);
mkdirSync(output, { recursive: true });
const events = resolve(output, 'supervisor.jsonl');
const stdoutFile = resolve(output, 'playwright.stdout.log');
const stderrFile = resolve(output, 'playwright.stderr.log');
writeFileSync(stdoutFile, '');
writeFileSync(stderrFile, '');

const startedAt = process.hrtime.bigint();
const eventLoopDelay = monitorEventLoopDelay({ resolution: 20 });
eventLoopDelay.enable();
const log = (event, fields = {}) => appendFileSync(events, `${JSON.stringify({
  timestamp: new Date().toISOString(),
  elapsed_ms: Number(process.hrtime.bigint() - startedAt) / 1e6,
  event,
  ...fields,
})}\n`, 'utf8');

function childCommand() {
  const selfTest = process.env.CAS9SCOPE_SUPERVISOR_SELF_TEST;
  if (!selfTest) {
    const cli = resolve(root, 'node_modules/playwright/cli.js');
    return { command: process.execPath, args: [cli, 'test', ...process.argv.slice(2)], cwd: root, label: 'playwright' };
  }
  const scripts = {
    normal: 'process.stdout.write("normal stdout\\n"); process.stderr.write("normal stderr\\n");',
    nonzero: 'process.stdout.write("nonzero stdout\\n"); process.stderr.write("nonzero stderr\\n"); process.exitCode = 7;',
    timeout: 'process.stdout.write("timeout child started\\n"); setInterval(() => {}, 1000);',
    output: 'for (let i = 0; i < 100; i++) { process.stdout.write(`out ${i}\\n`); process.stderr.write(`err ${i}\\n`); }',
    tree: 'const { spawn } = require("node:child_process"); const c = spawn(process.execPath, ["-e", "setTimeout(() => process.exit(0), 7000)"], { stdio: "ignore", windowsHide: true }); console.log(JSON.stringify({ descendant_pid: c.pid })); setInterval(() => {}, 1000);',
  };
  if (!(selfTest in scripts)) throw new Error(`Unsupported supervisor self-test case: ${selfTest}`);
  return { command: process.execPath, args: ['-e', scripts[selfTest]], cwd: root, label: `self_test:${selfTest}` };
}

const command = childCommand();
let child;
try {
  child = spawn(command.command, command.args, {
    cwd: command.cwd,
    env: process.env,
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
} catch (error) {
  log('spawn_threw', { label: command.label, error: error?.stack || String(error) });
  process.exitCode = 1;
  process.exit();
}

let runnerExit = null;
let stdoutClosed = false;
let stderrClosed = false;
let safetyTriggered = false;
let safetyFinalized = false;
let monitorRunning = false;
let latestTree = [];
let safetyTask = null;
let terminationResult = null;
let closeResolve;
const closed = new Promise(resolveClosed => { closeResolve = resolveClosed; });

log('child_started', {
  label: command.label,
  pid: child.pid ?? null,
  command: command.command,
  args: command.args,
  cwd: command.cwd,
  safety_ms: safetyMs,
  close_grace_ms: closeGraceMs,
  supervisor_pid: process.pid,
  node_version: process.version,
});

child.once('spawn', () => log('spawn', { pid: child.pid }));
child.once('error', error => log('spawn_error', { pid: child.pid ?? null, error: error?.stack || String(error) }));
child.once('exit', (code, signal) => {
  runnerExit = { code, signal, timestamp: new Date().toISOString() };
  log('runner_exit', { pid: child.pid, code, signal });
});
child.stdout.on('data', data => {
  appendFileSync(stdoutFile, data);
  process.stdout.write(data);
});
child.stderr.on('data', data => {
  appendFileSync(stderrFile, data);
  process.stderr.write(data);
});
child.stdout.once('end', () => { stdoutClosed = true; log('stdout_end', { pid: child.pid }); });
child.stdout.once('close', () => { stdoutClosed = true; log('stdout_close', { pid: child.pid }); });
child.stderr.once('end', () => { stderrClosed = true; log('stderr_end', { pid: child.pid }); });
child.stderr.once('close', () => { stderrClosed = true; log('stderr_close', { pid: child.pid }); });
child.once('close', (code, signal) => {
  log('runner_close', { pid: child.pid, code, signal, stdout_closed: stdoutClosed, stderr_closed: stderrClosed });
  closeResolve({ code, signal });
});

function runProcessQuery(label, commandName, args, timeout = 4_000) {
  return new Promise(resolveResult => {
    const t0 = process.hrtime.bigint();
    execFile(commandName, args, { encoding: 'utf8', windowsHide: true, timeout, maxBuffer: 4 * 1024 * 1024 }, (error, stdout, stderr) => {
      const result = {
        label,
        command: commandName,
        args,
        elapsed_ms: Number(process.hrtime.bigint() - t0) / 1e6,
        exit_code: error ? (typeof error.code === 'number' ? error.code : null) : 0,
        signal: error?.signal ?? null,
        error: error ? { name: error.name, message: error.message, code: error.code ?? null, killed: error.killed ?? false } : null,
        stdout: String(stdout ?? '').slice(0, 24_000),
        stderr: String(stderr ?? '').slice(0, 12_000),
      };
      log('process_query', result);
      resolveResult(result);
    });
  });
}

const processQueryScript = `$ErrorActionPreference='Stop'; $root=${Number(child.pid || 0)}; $all=Get-CimInstance Win32_Process; $ids=[System.Collections.Generic.HashSet[uint32]]::new(); [void]$ids.Add([uint32]$root); $changed=$true; while($changed){$changed=$false; foreach($p in $all){if($ids.Contains([uint32]$p.ParentProcessId) -and $ids.Add([uint32]$p.ProcessId)){$changed=$true}}}; $all | Where-Object {$ids.Contains([uint32]$_.ProcessId)} | Select-Object ProcessId,ParentProcessId,Name,CommandLine,CreationDate | ConvertTo-Json -Compress -Depth 3`;

async function snapshotProcesses() {
  if (monitorRunning) return;
  monitorRunning = true;
  try {
    const cim = await runProcessQuery('cim_process_tree', 'powershell.exe', ['-NoLogo', '-NoProfile', '-NonInteractive', '-Command', processQueryScript]);
    if (!cim.error && cim.exit_code === 0 && cim.stdout.trim()) {
      try {
        const parsed = JSON.parse(cim.stdout.trim());
        latestTree = Array.isArray(parsed) ? parsed : [parsed];
        log('process_tree_snapshot', { root_pid: child.pid, processes: latestTree });
      } catch (error) {
        log('process_tree_parse_error', { stdout: cim.stdout, error: error?.stack || String(error) });
      }
    } else {
      const fallbackScript = `$ErrorActionPreference='Stop'; Get-Process -Id ${Number(child.pid || 0)} -ErrorAction Stop | Select-Object Id,ProcessName,StartTime,CPU,WorkingSet64 | ConvertTo-Json -Compress`;
      const fallback = await runProcessQuery('get_process_fallback', 'powershell.exe', ['-NoLogo', '-NoProfile', '-NonInteractive', '-Command', fallbackScript]);
      log('process_snapshot_fallback', { root_pid: child.pid, cim_exit_code: cim.exit_code, cim_stderr: cim.stderr, fallback_exit_code: fallback.exit_code, fallback_error: fallback.error, fallback_stderr: fallback.stderr, fallback_stdout: fallback.stdout });
    }
  } catch (error) {
    log('process_snapshot_exception', { error: error?.stack || String(error) });
  } finally {
    monitorRunning = false;
  }
}

const monitor = setInterval(() => { void snapshotProcesses(); }, 15_000);
void snapshotProcesses();

async function terminateOwnedTree() {
  const rootPid = child.pid;
  if (!rootPid) return { confirmed: false, reason: 'no_spawned_pid' };
  const psScript = `$ErrorActionPreference='Stop'; $root=${Number(rootPid)}; $all=Get-CimInstance Win32_Process; $ids=[System.Collections.Generic.HashSet[uint32]]::new(); $parentMap=@{}; foreach($p in $all){$parentMap[[uint32]$p.ProcessId]=[uint32]$p.ParentProcessId}; [void]$ids.Add([uint32]$root); $changed=$true; while($changed){$changed=$false; foreach($p in $all){if($ids.Contains([uint32]$p.ParentProcessId) -and $ids.Add([uint32]$p.ProcessId)){$changed=$true}}}; $targets=@(foreach($p in $all){if($ids.Contains([uint32]$p.ProcessId)){$depth=0; $parent=[uint32]$p.ParentProcessId; while($ids.Contains($parent) -and $depth -lt 128){$depth++; $parent=$parentMap[$parent]}; [pscustomobject]@{ProcessId=[uint32]$p.ProcessId;ParentProcessId=[uint32]$p.ParentProcessId;Name=$p.Name;CommandLine=$p.CommandLine;CreationDate=$p.CreationDate;Depth=$depth}}}); $appTargets=@($targets | Where-Object {$_.Name -notin @('conhost.exe','conhost') } | Sort-Object Depth -Descending); foreach($p in $appTargets){$exists=Get-CimInstance Win32_Process -Filter \"ProcessId=$($p.ProcessId)\" -ErrorAction SilentlyContinue; if($exists){try{Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop}catch{$still=Get-CimInstance Win32_Process -Filter \"ProcessId=$($p.ProcessId)\" -ErrorAction SilentlyContinue; if($still){throw}}}}; Start-Sleep -Milliseconds 100; $remaining=Get-CimInstance Win32_Process | Where-Object {$ids.Contains([uint32]$_.ProcessId)} | Select-Object ProcessId,ParentProcessId,Name,CommandLine; [pscustomobject]@{processes=$targets;remaining=@($remaining)} | ConvertTo-Json -Compress -Depth 4`;
  const ps = await runProcessQuery('terminate_owned_tree_cim', 'powershell.exe', ['-NoLogo', '-NoProfile', '-NonInteractive', '-Command', psScript], 8_000);
  if (!ps.error && ps.exit_code === 0) {
    try {
      const result = JSON.parse(ps.stdout.trim());
      const remaining = Array.isArray(result.remaining) ? result.remaining : result.remaining ? [result.remaining] : [];
      return { confirmed: remaining.length === 0, method: 'powershell_cim', processes: result.processes, remaining };
    } catch (error) {
      log('termination_result_parse_error', { stdout: ps.stdout, error: error?.stack || String(error) });
    }
  }
  const taskkill = await runProcessQuery('terminate_owned_tree_taskkill', 'taskkill.exe', ['/PID', String(rootPid), '/T', '/F'], 3_000);
  if (!taskkill.error && taskkill.exit_code === 0) return { confirmed: true, method: 'taskkill', stdout: taskkill.stdout };
  let directKill = false;
  try { directKill = child.kill('SIGKILL'); } catch (error) { log('direct_kill_error', { pid: rootPid, error: error?.stack || String(error) }); }
  return { confirmed: false, method: 'fallback_direct_kill', direct_kill_returned: directKill, cim_exit_code: ps.exit_code, cim_error: ps.error, taskkill_exit_code: taskkill.exit_code, taskkill_error: taskkill.error, taskkill_stdout: taskkill.stdout, taskkill_stderr: taskkill.stderr };
}

const safety = setTimeout(() => {
  safetyTriggered = true;
  safetyTask = (async () => {
    log('external_safety_limit', { pid: child.pid, safety_ms: safetyMs, runner_exit: runnerExit, stdout_closed: stdoutClosed, stderr_closed: stderrClosed, process_tree_snapshot: latestTree });
    terminationResult = await terminateOwnedTree();
    log('termination_result', terminationResult);
    if (terminationResult.confirmed) {
      const grace = await Promise.race([closed.then(() => true), new Promise(resolveGrace => setTimeout(() => resolveGrace(false), closeGraceMs))]);
      if (!grace) log('runner_close_grace_expired', { pid: child.pid, runner_exit: runnerExit, stdout_closed: stdoutClosed, stderr_closed: stderrClosed });
    }
    if (!runnerExit) {
      try { child.kill('SIGKILL'); } catch (error) { log('post_safety_direct_kill_error', { error: error?.stack || String(error) }); }
    }
    // Descendant processes can inherit stdout/stderr handles after the runner
    // itself exits. Bound supervisor lifetime and record that closure is unverified.
    const completed = await Promise.race([closed.then(() => true), new Promise(resolveGrace => setTimeout(() => resolveGrace(false), closeGraceMs))]);
    if (!completed) {
      log('forced_pipe_close', { pid: child.pid, runner_exit: runnerExit, stdout_closed: stdoutClosed, stderr_closed: stderrClosed, tree_termination_confirmed: terminationResult.confirmed });
      child.stdout.destroy();
      child.stderr.destroy();
      safetyFinalized = true;
      log('supervisor_finalized', { status: 'external_safety_unverified_tree', pid: child.pid, runner_exit: runnerExit, tree_termination_confirmed: terminationResult.confirmed });
      eventLoopDelay.disable();
      log('supervisor_event_loop', { mean_ms: Number(eventLoopDelay.mean) / 1e6, max_ms: Number(eventLoopDelay.max) / 1e6, p99_ms: Number(eventLoopDelay.percentile(99)) / 1e6 });
      process.exitCode = 124;
      clearInterval(monitor);
      process.exit();
    }
  })();
}, safetyMs);

const result = await closed;
if (safetyTask) await safetyTask;
clearTimeout(safety);
clearInterval(monitor);
log('supervisor_finalized', {
  status: safetyTriggered ? (terminationResult?.confirmed ? 'external_safety_tree_terminated' : 'external_safety_unverified_tree') : 'runner_closed',
  pid: child.pid,
  runner_exit: runnerExit,
  close_code: result.code,
  close_signal: result.signal,
  stdout_closed: stdoutClosed,
  stderr_closed: stderrClosed,
  external_safety_triggered: safetyTriggered,
  tree_termination_confirmed: terminationResult?.confirmed ?? null,
  tree_termination_method: terminationResult?.method ?? null,
});
eventLoopDelay.disable();
log('supervisor_event_loop', { mean_ms: Number(eventLoopDelay.mean) / 1e6, max_ms: Number(eventLoopDelay.max) / 1e6, p99_ms: Number(eventLoopDelay.percentile(99)) / 1e6 });
process.exitCode = safetyTriggered ? 124 : (result.code ?? 1);
