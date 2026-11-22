#!/usr/bin/env node
// AI task router: runs a task brief through the model its route selects.
//
//   node harness/run.mjs list                      list tasks and the model each would use
//   node harness/run.mjs model-smg                 run harness/tasks/model-smg.md on its routed model
//   node harness/run.mjs model-smg --model claude-sonnet-5-5     same brief, different model
//   node harness/run.mjs model-smg model-rifle --parallel          several tasks at once
//   node harness/run.mjs model-smg --dry           print the command only
//
// Output is logged to harness/logs/<task>.<model>.<timestamp>.log
import { spawn } from 'node:child_process';
import { readFileSync, readdirSync, mkdirSync, createWriteStream } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = dirname(HERE);
const cfg = JSON.parse(readFileSync(join(HERE, 'routes.json'), 'utf8'));
const tasks = readdirSync(join(HERE, 'tasks')).filter(f => f.endsWith('.md')).map(f => f.slice(0, -3)).sort();

function routeFor(task) {
  const text = readFileSync(join(HERE, 'tasks', task + '.md'), 'utf8');
  const fm = text.match(/^route:\s*(\S+)/m);
  let name = fm?.[1];
  if (!name) for (const [prefix, r] of Object.entries(cfg.prefixes)) if (task.startsWith(prefix)) name = r;
  name ??= cfg.default;
  const route = cfg.routes[name];
  if (!route) throw new Error(`task ${task}: unknown route "${name}"`);
  return { name, ...route };
}

const args = process.argv.slice(2);
const flag = (n) => { const i = args.indexOf(n); if (i < 0) return undefined; const v = args[i + 1]; args.splice(i, 2); return v; };
const bool = (n) => { const i = args.indexOf(n); if (i < 0) return false; args.splice(i, 1); return true; };
const modelOverride = flag('--model');
const dry = bool('--dry');
const parallel = bool('--parallel');

if (args.length === 0 || args[0] === 'list') {
  console.log('task'.padEnd(22), 'route'.padEnd(8), 'model');
  for (const t of tasks) { const r = routeFor(t); console.log(t.padEnd(22), r.name.padEnd(8), r.model); }
  process.exit(0);
}

function run(task) {
  if (!tasks.includes(task)) { console.error(`unknown task "${task}". Known: ${tasks.join(', ')}`); return Promise.resolve(1); }
  const route = routeFor(task);
  const model = modelOverride ?? route.model;
  const prompt = `Read harness/tasks/${task}.md and carry out the task exactly as written. Work in the current directory.`;
  const cmd = process.env.CLAUDE_BIN ?? cfg.command;
  const argv = ['-p', prompt, '--model', model, '--permission-mode', 'acceptEdits', '--allowedTools', 'Bash,Read,Write,Edit,Glob,Grep'];
  console.log(`[${task}] route=${route.name} model=${model}`);
  if (dry) { console.log(' ', cmd, argv.map(a => JSON.stringify(a)).join(' ')); return Promise.resolve(0); }
  mkdirSync(join(HERE, 'logs'), { recursive: true });
  const logPath = join(HERE, 'logs', `${task}.${model}.${new Date().toISOString().replace(/[:.]/g, '-')}.log`);
  const log = createWriteStream(logPath);
  return new Promise((resolve) => {
    const child = spawn(cmd, argv, { cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'] });
    child.on('error', (e) => { console.error(`[${task}] could not start "${cmd}": ${e.message}. Set CLAUDE_BIN to the claude CLI path.`); resolve(1); });
    for (const s of [child.stdout, child.stderr]) s.on('data', (d) => { log.write(d); if (!parallel) process.stdout.write(d); });
    child.on('close', (code) => { log.end(); console.log(`[${task}] exit ${code} -> ${logPath}`); resolve(code ?? 1); });
  });
}

const codes = parallel ? await Promise.all(args.map(run)) : await args.reduce(async (p, t) => [...await p, await run(t)], Promise.resolve([]));
process.exit(codes.some(c => c !== 0) ? 1 : 0);
