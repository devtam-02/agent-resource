#!/usr/bin/env node
// Status line, two lines:
//   folder · git branch (changed files) · lines added / removed
//   model · input / output of the last prompt (context fill) · input / output of the whole session · plan limits
// Subagents are counted. What was read of each transcript is remembered, so a refresh reads only the new part.
const fs = require('fs');
const path = require('path');
const os = require('os');
const { execFileSync } = require('child_process');

const fmt = n => n >= 1_000_000 ? (n / 1_000_000).toFixed(1).replace(/\.0$/, '') + 'M' : n >= 1000 ? (n / 1000).toFixed(n >= 100_000 ? 0 : 1).replace(/\.0$/, '') + 'k' : String(n);

function color(ctx) {
  if (ctx >= 300_000) return '\x1b[31m';   // red
  if (ctx >= 150_000) return '\x1b[33m';   // yellow
  return '\x1b[32m';                        // green
}

// Line 1: short path, git branch (changed files), lines added / removed.
function shortPath(p) {
  const home = os.homedir();
  if (p.toLowerCase() === home.toLowerCase() || p.toLowerCase().startsWith(home.toLowerCase() + path.sep)) p = '~' + p.slice(home.length);
  return p.length > 40 ? p.split(/[\\/]/).filter(Boolean).slice(-2).join('/') : p;
}

function git(cwd) {
  try {
    const out = execFileSync('git', ['-C', cwd, 'status', '--porcelain=v2', '--branch'], {
      encoding: 'utf8', timeout: 1500, windowsHide: true, maxBuffer: 16 * 1024 * 1024,
      stdio: ['ignore', 'pipe', 'ignore'], env: { ...process.env, GIT_OPTIONAL_LOCKS: '0' },
    });
    const lines = out.split('\n');
    const head = k => (lines.find(l => l.startsWith(`# branch.${k} `)) || '').slice(`# branch.${k} `.length);
    const branch = head('head') === '(detached)' ? head('oid').slice(0, 7) : head('head');
    return { branch, changed: lines.filter(l => l && l[0] !== '#').length };
  } catch { return null; }                  // not a repository, no git, or too slow
}

function placeLine(input, cwd) {
  let s = `\x1b[36m${shortPath(cwd)}\x1b[0m`;
  const g = git(cwd);
  if (g && g.branch) s += `  \x1b[2m@\x1b[0m ${g.branch}` + (g.changed ? ` \x1b[33m(${g.changed})\x1b[0m` : '');
  const add = (input.cost && input.cost.total_lines_added) || 0, del = (input.cost && input.cost.total_lines_removed) || 0;
  if (add || del) s += `  \x1b[32m+${add}\x1b[0m \x1b[31m-${del}\x1b[0m`;
  return s;
}

function bar(pct) {
  const n = Math.max(0, Math.min(5, Math.floor(pct / 20)));
  return '#'.repeat(n) + '\x1b[90m' + '.'.repeat(5 - n) + '\x1b[0m';
}

const fresh = () => ({ v: 3, files: {}, by: {}, last: null, promptAt: '' });

// Reads the new part of one transcript into c.by[id] = [input, cacheRead, cacheWrite, output, isSub, timestamp].
function scan(c, file, isSub) {
  let size;
  try { size = fs.statSync(file).size; } catch { return false; }
  let offset = c.files[file] || 0;
  if (size < offset) offset = 0;            // the file was rewritten
  if (size === offset) return false;
  const fd = fs.openSync(file, 'r');
  const buf = Buffer.alloc(size - offset);
  fs.readSync(fd, buf, 0, buf.length, offset);
  fs.closeSync(fd);
  const end = buf.lastIndexOf(0x0a) + 1;    // complete lines only
  for (const line of buf.toString('utf8', 0, end).split('\n')) {
    const human = !isSub && line.includes('"kind":"human"');
    if (!human && !line.includes('"usage"')) continue;
    let o; try { o = JSON.parse(line); } catch { continue; }
    // A message the user sent starts a new prompt (a subagent's notification does not).
    if (o.type === 'user' && !isSub && !o.isMeta && o.origin && o.origin.kind === 'human') c.promptAt = o.timestamp || c.promptAt;
    if (o.type !== 'assistant') continue;
    const u = o.message && o.message.usage;
    if (!u) continue;
    const i = u.input_tokens || 0, r = u.cache_read_input_tokens || 0, w = u.cache_creation_input_tokens || 0;
    // One API call writes several lines with the same message.id: the last one wins.
    c.by[(o.message.id || o.uuid) + (isSub ? ':s' : '')] = [i, r, w, u.output_tokens || 0, isSub ? 1 : 0, o.timestamp || ''];
    if (!isSub && !o.isSidechain) c.last = { i, r, w, o: u.output_tokens || 0 };
  }
  c.files[file] = offset + end;
  return true;
}

// The cache of each session: read by the next refresh, which may run at the same time as this one.
const WEEK = 7 * 24 * 3600 * 1000;

function dropOldCaches(dir) {
  for (const name of fs.readdirSync(dir)) {
    if (!/^statusline-.*\.(json|tmp)$/.test(name)) continue;
    const file = path.join(dir, name);
    try { if (Date.now() - fs.statSync(file).mtimeMs > WEEK) fs.unlinkSync(file); } catch {}
  }
}

function writeCache(file, c) {
  const own = `${file.slice(0, -'.json'.length)}.${process.pid}.tmp`;
  try {
    fs.writeFileSync(own, JSON.stringify(c));
    fs.renameSync(own, file);
  } catch {                                 // another refresh holds the file: the next one reads the part again
    try { fs.unlinkSync(own); } catch {}
  }
}

// Share of the plan's 5-hour and weekly limits. Claude Code sends them for a Claude subscription only, after the first answer.
function limits(input) {
  const show = (label, w) => {
    const p = w && w.used_percentage;
    if (typeof p !== 'number') return '';
    return `${p >= 90 ? '\x1b[31m' : p >= 70 ? '\x1b[33m' : ''}${label} ${Math.round(p)}%\x1b[0m`;
  };
  const r = input.rate_limits || {};
  return [show('5h', r.five_hour), show('week', r.seven_day)].filter(Boolean).join(' · ');
}

let raw = '';
process.stdin.on('data', d => (raw += d)).on('end', () => {
  let input = {};
  try { input = JSON.parse(raw || '{}'); } catch {}
  const model = (input.model && (input.model.display_name || input.model.id)) || 'Claude';
  const cwd = (input.workspace && input.workspace.current_dir) || input.cwd || process.cwd();
  const parts = [`\x1b[36m${model}\x1b[0m`];

  try {
    const tp = input.transcript_path;
    const sid = input.session_id || 'unknown';
    if (tp && fs.existsSync(tp)) {
      const cacheDir = path.join(os.homedir(), '.claude', 'hooks', 'state');
      fs.mkdirSync(cacheDir, { recursive: true });
      const cf = path.join(cacheDir, `statusline-${sid}.json`);
      if (!fs.existsSync(cf)) { try { dropOldCaches(cacheDir); } catch {} }
      let c = fresh();
      try { const j = JSON.parse(fs.readFileSync(cf, 'utf8')); if (j && j.v === 3) c = j; } catch {}

      let changed = scan(c, tp, false);
      // Subagent transcripts: <session>/subagents/agent-*.jsonl
      const subDir = path.join(tp.replace(/\.jsonl$/, ''), 'subagents');
      let subs = [];
      try { subs = fs.readdirSync(subDir).filter(f => f.endsWith('.jsonl')); } catch {}
      for (const f of subs) changed = scan(c, path.join(subDir, f), true) || changed;
      if (changed) writeCache(cf, c);

      let inp = 0, cacheRead = 0, out = 0, calls = 0, pin = 0, pout = 0;
      for (const [i, r, w, o, , t] of Object.values(c.by)) {
        inp += i + r + w; cacheRead += r; out += o;
        if (t >= c.promptAt) { pin += i + r + w; pout += o; }
        calls++;
      }
      if (c.last) {
        // in/out: every API call of the last prompt, subagents included.
        // Percentage and colour: how full the context window is, from the last call.
        const ctx = c.last.i + c.last.r + c.last.w + (c.last.o || 0);
        const win = (input.context_window && input.context_window.context_window_size) || 200_000;
        const pct = Math.round((ctx / win) * 100);
        parts.push(`${color(ctx)}${bar(pct)} ${color(ctx)}ctx in ${fmt(pin)} + out ${fmt(pout)} (${pct}% full / ${fmt(win)})\x1b[0m`);
      }
      if (calls) {
        parts.push(
          `in ${fmt(inp)} \x1b[2m(cache ${fmt(cacheRead)})\x1b[0m`,
          `out ${fmt(out)}`,
        );
      }
    }
  } catch {}

  const plan = limits(input);
  if (plan) parts.push(plan);
  process.stdout.write(placeLine(input, cwd) + '\n' + parts.join(' │ '));
});
