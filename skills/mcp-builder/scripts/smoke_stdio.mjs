#!/usr/bin/env node
/**
 * Language-agnostic JSON-RPC 2.0 stdio smoke tester for MCP servers.
 * Verifies: spawn -> initialize -> notifications/initialized -> tools/list -> optional tools/call,
 * while failing immediately on any non-JSON stdout pollution or premature server exit.
 */
import { spawn } from 'node:child_process';
import readline from 'node:readline';
import process from 'node:process';

const MAX_STDERR_BYTES = 8192;

function printUsage() {
  console.error(`Usage:
  node smoke_stdio.mjs [options] -- <command> [args...]

Options:
  --call <toolName>       Call a tool after tools/list succeeds
  --args <json>           JSON object string for --call (default: "{}")
  --expect-error          Expect tools/call to return isError: true
  --allow-empty-tools     Allow tools/list to return an empty array
  --env KEY=VAL           Inject environment variable (repeatable)
  --cwd <dir>             Working directory for the server process
  --timeout <ms>          Per-request timeout in ms (default: 15000)
  --verbose               Stream server stderr continuously
  -h, --help              Show this help`);
}

function parseCli(argv) {
  const sepIndex = argv.indexOf('--');
  const optionArgs = sepIndex === -1 ? argv : argv.slice(0, sepIndex);
  const cmdArgs = sepIndex === -1 ? [] : argv.slice(sepIndex + 1);

  const opts = {
    callTool: null,
    callArgs: {},
    expectError: false,
    allowEmptyTools: false,
    extraEnv: {},
    cwd: undefined,
    timeoutMs: 15000,
    verbose: false,
    help: false,
  };

  for (let i = 0; i < optionArgs.length; i += 1) {
    const flag = optionArgs[i];
    if (flag === '-h' || flag === '--help') {
      opts.help = true;
      return { opts, cmdArgs };
    }
    if (flag === '--expect-error') {
      opts.expectError = true;
    } else if (flag === '--allow-empty-tools') {
      opts.allowEmptyTools = true;
    } else if (flag === '--verbose') {
      opts.verbose = true;
    } else if (flag === '--call') {
      opts.callTool = optionArgs[++i];
      if (!opts.callTool) throw new Error('--call requires a tool name');
    } else if (flag === '--args') {
      const raw = optionArgs[++i];
      if (raw === undefined) throw new Error('--args requires a JSON string');
      const parsed = JSON.parse(raw);
      if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
        throw new Error('--args must parse to a JSON object');
      }
      opts.callArgs = parsed;
    } else if (flag === '--env') {
      const pair = optionArgs[++i];
      const eq = pair ? pair.indexOf('=') : -1;
      if (eq <= 0) throw new Error('--env requires KEY=VALUE');
      opts.extraEnv[pair.slice(0, eq)] = pair.slice(eq + 1);
    } else if (flag === '--cwd') {
      opts.cwd = optionArgs[++i];
      if (!opts.cwd) throw new Error('--cwd requires a directory path');
    } else if (flag === '--timeout') {
      const val = Number(optionArgs[++i]);
      if (!Number.isInteger(val) || val <= 0) {
        throw new Error('--timeout requires a positive integer');
      }
      opts.timeoutMs = val;
    } else {
      throw new Error(`Unknown option: ${flag}`);
    }
  }

  return { opts, cmdArgs };
}

function appendStderr(current, chunk) {
  const combined = current + chunk;
  if (combined.length <= MAX_STDERR_BYTES) return combined;
  return combined.slice(combined.length - MAX_STDERR_BYTES);
}

async function main() {
  const { opts, cmdArgs } = parseCli(process.argv.slice(2));
  if (opts.help) {
    printUsage();
    process.exit(0);
  }
  if (cmdArgs.length === 0) {
    printUsage();
    throw new Error('Missing server command after "--"');
  }

  const [cmd, ...args] = cmdArgs;
  const useShell = process.platform === 'win32' && /\.(cmd|bat)$/i.test(cmd);

  const child = spawn(cmd, args, {
    stdio: ['pipe', 'pipe', 'pipe'],
    cwd: opts.cwd,
    env: { ...process.env, ...opts.extraEnv },
    windowsHide: true,
    shell: useShell,
  });

  let stderrTail = '';
  let shuttingDown = false;
  let nextId = 1;
  const pending = new Map();

  const rejectAll = (err) => {
    for (const entry of pending.values()) {
      clearTimeout(entry.timer);
      entry.reject(err);
    }
    pending.clear();
  };

  child.stderr.setEncoding('utf8');
  child.stderr.on('data', (chunk) => {
    stderrTail = appendStderr(stderrTail, chunk);
    if (opts.verbose) process.stderr.write(chunk);
  });

  child.on('error', (err) => {
    rejectAll(new Error(`Failed to start server "${cmd}": ${err.message}`));
  });

  child.on('exit', (code, signal) => {
    if (!shuttingDown && pending.size > 0) {
      rejectAll(
        new Error(
          `Server exited prematurely (code=${code}, signal=${signal}).`
        )
      );
    }
  });

  const rl = readline.createInterface({
    input: child.stdout,
    crlfDelay: Infinity,
  });

  rl.on('line', (line) => {
    const trimmed = line.trim();
    if (!trimmed) return;

    let msg;
    try {
      msg = JSON.parse(trimmed);
    } catch {
      rejectAll(
        new Error(
          `Non-JSON output written to stdout (stdout pollution): ${trimmed.slice(0, 200)}`
        )
      );
      return;
    }

    if (typeof msg !== 'object' || msg === null || msg.jsonrpc !== '2.0') {
      rejectAll(
        new Error(
          `Unexpected non-JSON-RPC JSON on stdout: ${trimmed.slice(0, 200)}`
        )
      );
      return;
    }

    if (msg.id !== undefined && msg.id !== null && pending.has(msg.id)) {
      const entry = pending.get(msg.id);
      pending.delete(msg.id);
      clearTimeout(entry.timer);
      if (msg.error) {
        entry.reject(
          new Error(
            `JSON-RPC error (${msg.error.code}): ${msg.error.message}`
          )
        );
      } else {
        entry.resolve(msg.result);
      }
    }
  });

  const sendRequest = (method, params) =>
    new Promise((resolve, reject) => {
      const id = nextId++;
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error(`Timed out after ${opts.timeoutMs}ms waiting for ${method}`));
      }, opts.timeoutMs);

      pending.set(id, { resolve, reject, timer });
      const payload = JSON.stringify({ jsonrpc: '2.0', id, method, params });
      child.stdin.write(`${payload}\n`, (err) => {
        if (err && pending.has(id)) {
          clearTimeout(timer);
          pending.delete(id);
          reject(err);
        }
      });
    });

  const sendNotification = (method, params) => {
    const msg =
      params === undefined
        ? { jsonrpc: '2.0', method }
        : { jsonrpc: '2.0', method, params };
    child.stdin.write(`${JSON.stringify(msg)}\n`);
  };

  try {
    const initResult = await sendRequest('initialize', {
      protocolVersion: '2025-06-18',
      capabilities: {},
      clientInfo: { name: 'mcp-builder-smoke', version: '1.0.0' },
    });

    if (!initResult || typeof initResult !== 'object') {
      throw new Error('initialize returned empty or invalid result');
    }
    const serverName = initResult.serverInfo?.name ?? 'unknown';
    const serverVersion = initResult.serverInfo?.version ?? 'unknown';
    console.log(
      `[PASS] initialize -> ${serverName}@${serverVersion} (protocol ${initResult.protocolVersion ?? 'unspecified'})`
    );

    sendNotification('notifications/initialized');

    const listResult = await sendRequest('tools/list', {});
    if (!Array.isArray(listResult?.tools)) {
      throw new Error('tools/list did not return a tools array');
    }
    if (listResult.tools.length === 0 && !opts.allowEmptyTools) {
      throw new Error('tools/list returned 0 tools (pass --allow-empty-tools to permit)');
    }

    for (const tool of listResult.tools) {
      if (typeof tool?.name !== 'string' || !tool.name) {
        throw new Error('Found a tool entry missing a valid name');
      }
      if (typeof tool.description !== 'string' || !tool.description.trim()) {
        throw new Error(`Tool "${tool.name}" is missing a description`);
      }
      if (!tool.inputSchema || typeof tool.inputSchema !== 'object') {
        throw new Error(`Tool "${tool.name}" is missing inputSchema`);
      }
      if (!tool.annotations) {
        console.warn(`[WARN] Tool "${tool.name}" has no annotations`);
      }
    }

    console.log(
      `[PASS] tools/list -> ${listResult.tools.length} tool(s): ${listResult.tools.map((t) => t.name).join(', ')}`
    );

    if (opts.callTool) {
      const callResult = await sendRequest('tools/call', {
        name: opts.callTool,
        arguments: opts.callArgs,
      });

      if (!callResult || typeof callResult !== 'object') {
        throw new Error(`tools/call "${opts.callTool}" returned invalid result`);
      }

      const isError = Boolean(callResult.isError);
      if (isError !== opts.expectError) {
        const preview = JSON.stringify(callResult.content ?? callResult).slice(0, 400);
        throw new Error(
          `tools/call "${opts.callTool}" expected isError=${opts.expectError} but got isError=${isError}: ${preview}`
        );
      }

      const contentCount = Array.isArray(callResult.content) ? callResult.content.length : 0;
      const hasStructured = callResult.structuredContent !== undefined;
      console.log(
        `[PASS] tools/call "${opts.callTool}" -> isError=${isError}, contentBlocks=${contentCount}, structuredContent=${hasStructured}`
      );
    }

    console.log('[PASS] Smoke check completed with clean stdout');
  } catch (err) {
    console.error(`[FAIL] ${err.message}`);
    if (stderrTail.trim() && !opts.verbose) {
      console.error('--- Server stderr (tail) ---');
      console.error(stderrTail.trim());
    }
    process.exitCode = 1;
  } finally {
    shuttingDown = true;
    rl.close();
    if (!child.stdin.destroyed) {
      child.stdin.end();
    }
    await new Promise((resolve) => {
      if (child.exitCode !== null || child.signalCode !== null) {
        resolve();
        return;
      }
      const killTimer = setTimeout(() => {
        child.kill();
        resolve();
      }, 1000);
      killTimer.unref();
      child.once('exit', () => {
        clearTimeout(killTimer);
        resolve();
      });
    });
  }
}

main().catch((err) => {
  console.error(`[FAIL] ${err.message}`);
  process.exit(1);
});
