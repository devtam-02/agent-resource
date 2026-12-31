/**
 * Tests for the line the visual companion shows about itself.
 *
 * The page names the plugin and its version, read from the plugin's own
 * manifest, and loads nothing from another host: no logo, no counter, with or
 * without a telemetry switch in the environment.
 */

const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const os = require('os');
const path = require('path');
const assert = require('assert');

const REPO_ROOT = path.join(__dirname, '../..');
const SERVER_PATH = path.join(REPO_ROOT, 'skills/brainstorming/scripts/server.cjs');
const PLUGIN_VERSION = JSON.parse(
  fs.readFileSync(path.join(REPO_ROOT, '.claude-plugin/plugin.json'), 'utf-8')
).version;
const TOKEN = 'testtoken-branding-0123456789abcdef';

function tempDir(name) {
  return path.join(os.tmpdir(), name);
}

function cleanup(dir) {
  if (fs.existsSync(dir)) {
    fs.rmSync(dir, { recursive: true });
  }
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function startServer({ port, dir, env = {}, serverPath = SERVER_PATH }) {
  cleanup(dir);
  return spawn('node', [serverPath], {
    env: {
      ...process.env,
      BRAINSTORM_PORT: String(port),
      BRAINSTORM_DIR: dir,
      BRAINSTORM_TOKEN: TOKEN,
      ...env
    }
  });
}

function waitForServer(server) {
  let stdout = '';
  let stderr = '';

  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error(`Server did not start. stderr: ${stderr}`)), 5000);
    server.stdout.on('data', (data) => {
      stdout += data.toString();
      if (stdout.includes('server-started')) {
        clearTimeout(timeout);
        resolve();
      }
    });
    server.stderr.on('data', (data) => { stderr += data.toString(); });
    server.on('error', reject);
  });
}

function fetchHtml(port) {
  return new Promise((resolve, reject) => {
    const headers = { Cookie: `brainstorm-key-${port}=${TOKEN}` };
    http.get(`http://localhost:${port}/`, { headers }, (res) => {
      let body = '';
      res.on('data', chunk => { body += chunk; });
      res.on('end', () => resolve(body));
    }).on('error', reject);
  });
}

function writeFragment(dir) {
  const contentDir = path.join(dir, 'content');
  fs.mkdirSync(contentDir, { recursive: true });
  fs.writeFileSync(path.join(contentDir, 'screen.html'), '<h2>Pick a layout</h2>');
}

// A copy of the scripts as an installed plugin has them, with its own manifest
// (or none, when version is undefined).
function createInstalledCopy(version) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'coding-installed-server-'));
  const scriptDir = path.join(root, 'skills/brainstorming/scripts');
  fs.cpSync(path.join(REPO_ROOT, 'skills/brainstorming/scripts'), scriptDir, { recursive: true });
  if (version !== undefined) {
    fs.mkdirSync(path.join(root, '.claude-plugin'), { recursive: true });
    fs.writeFileSync(
      path.join(root, '.claude-plugin/plugin.json'),
      JSON.stringify({ name: 'coding', version }, null, 2)
    );
  }
  return {
    root,
    serverPath: path.join(scriptDir, 'server.cjs')
  };
}

async function withServer(options, fn) {
  const server = startServer(options);
  try {
    await waitForServer(server);
    await fn();
  } finally {
    if (server.exitCode === null && server.signalCode === null) {
      server.kill();
      await new Promise(resolve => server.once('exit', resolve));
    }
    await sleep(100);
    cleanup(options.dir);
  }
}

let passed = 0;
let failed = 0;

async function test(name, fn) {
  try {
    await fn();
    console.log(`  PASS: ${name}`);
    passed++;
  } catch (e) {
    console.log(`  FAIL: ${name}`);
    console.log(`    ${e.message}`);
    failed++;
  }
}

function assertNamesPluginAndVersion(html, version = PLUGIN_VERSION) {
  assert(
    html.includes(`<span class="brand-copy">coding v${version}</span>`),
    `page should say "coding v${version}"`
  );
}

function assertLoadsNothingFromAnotherHost(html) {
  assert(!/<img\b/i.test(html), 'page should carry no image');
  const remote = html.match(/\b(?:src|href|action)\s*=\s*["']?\s*(?:https?:)?\/\/[^"'\s>]+/gi) || [];
  assert.deepStrictEqual(remote, [], 'no attribute should point at another host');
  assert(!/url\(\s*["']?\s*(?:https?:)?\/\//i.test(html), 'no stylesheet rule should load from another host');
  assert(!/@import\b/i.test(html), 'no stylesheet should be imported');
}

function assertFramedScreenUsesBrandHeader(html) {
  assert(!html.includes('<div class="indicator-bar">'), 'framed screens should not render footer chrome');
  assert(
    /<div class="header">[\s\S]*<div class="brand">[\s\S]*<div class="status">Connecting…<\/div>/.test(html),
    'header should contain the plugin line and the connection status'
  );
  assert(!html.includes('id="indicator-text"'), 'header should not render the selection indicator text');
  assert(!html.includes('Click an option above'), 'header should not render the selection instruction');
}

function assertHeaderAvoidsNarrowOverlap(html) {
  assert(
    /grid-template-columns:\s*minmax\(0,\s*1fr\)\s*auto/i.test(html),
    'header should allocate shrinkable space to the plugin line before the status column'
  );
  assert(
    /\.header \.status\s*\{[^}]*grid-column:\s*2/i.test(html),
    'status should live in the final fixed-width grid column'
  );
  assert(
    /\.header \.brand\s*\{[^}]*width:\s*100%/i.test(html),
    'the plugin line should fill its grid track so overflow clipping prevents overlap'
  );
}

async function main() {
  console.log('\n--- Visual Companion: plugin line ---');

  await test('framed screens name the plugin and its version, with nothing from another host', async () => {
    const port = 3451;
    const dir = tempDir('brainstorm-branding-default');
    await withServer({ port, dir }, async () => {
      writeFragment(dir);
      await sleep(300);
      const html = await fetchHtml(port);
      assert(html.includes('Pick a layout'), 'the screen itself should render');
      assertNamesPluginAndVersion(html);
      assertLoadsNothingFromAnotherHost(html);
      assertFramedScreenUsesBrandHeader(html);
      assertHeaderAvoidsNarrowOverlap(html);
    });
  });

  await test('waiting screen names the plugin and its version, with nothing from another host', async () => {
    const port = 3452;
    const dir = tempDir('brainstorm-branding-waiting');
    await withServer({ port, dir }, async () => {
      const html = await fetchHtml(port);
      assert(html.includes('Waiting for the agent'), 'waiting page should still render');
      assertNamesPluginAndVersion(html);
      assertLoadsNothingFromAnotherHost(html);
    });
  });

  await test('an installed copy reads the version from its own .claude-plugin manifest', async () => {
    const port = 3457;
    const dir = tempDir('brainstorm-branding-installed');
    const installedVersion = '7.8.9';
    const fixture = createInstalledCopy(installedVersion);

    try {
      await withServer({ port, dir, serverPath: fixture.serverPath }, async () => {
        writeFragment(dir);
        await sleep(300);
        const html = await fetchHtml(port);
        assertNamesPluginAndVersion(html, installedVersion);
        assert(!html.includes('coding vunknown'), 'an installed plugin should not fall back to unknown version');
      });
    } finally {
      cleanup(fixture.root);
    }
  });

  await test('a copy without a manifest still starts and says the version is unknown', async () => {
    const port = 3453;
    const dir = tempDir('brainstorm-branding-no-manifest');
    const fixture = createInstalledCopy(undefined);

    try {
      await withServer({ port, dir, serverPath: fixture.serverPath }, async () => {
        const html = await fetchHtml(port);
        assertNamesPluginAndVersion(html, 'unknown');
      });
    } finally {
      cleanup(fixture.root);
    }
  });

  await test('the page is the same whatever telemetry switch the environment carries', async () => {
    const dir = tempDir('brainstorm-branding-switches');
    let plain;
    await withServer({ port: 3454, dir }, async () => { plain = await fetchHtml(3454); });
    for (const env of [{ DISABLE_TELEMETRY: 'true' }, { CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: '1' }]) {
      await withServer({ port: 3455, dir, env }, async () => {
        const html = await fetchHtml(3455);
        assertLoadsNothingFromAnotherHost(html);
        assert.strictEqual(
          html.split('3455').join('3454'), plain,
          `page should not change with ${Object.keys(env)[0]}`
        );
      });
    }
  });

  console.log(`\n--- Results: ${passed} passed, ${failed} failed ---`);
  if (failed > 0) process.exitCode = 1;
}

main().catch((err) => {
  console.error('Test failed:', err);
  process.exit(1);
});
