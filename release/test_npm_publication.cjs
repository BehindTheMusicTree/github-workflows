const { test, beforeEach, afterEach } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { fileIntegrity } = require('./npm-artifact.cjs');
const publication = require('./npm-publication.cjs');

const TLOG = 'npm error code TLOG_CREATE_ENTRY_ERROR\nnpm error error creating tlog entry - (500)';
const CONFLICT = 'npm error You cannot publish over the previously published versions: 1.2.3.';
let dir;

beforeEach(() => { dir = fs.mkdtempSync(path.join(os.tmpdir(), 'npm-publication-')); });
afterEach(() => { fs.rmSync(dir, { recursive: true, force: true }); });

function manifest(names = ['@org/first']) {
  const packages = names.map((name, index) => {
    const file = `p${index}.tgz`;
    fs.writeFileSync(path.join(dir, file), name);
    return { name, file, integrity: fileIntegrity(path.join(dir, file)) };
  });
  const content = { version: '1.2.3', packages };
  fs.writeFileSync(path.join(dir, publication.MANIFEST), JSON.stringify(content));
  return content;
}

const found = (name, integrity) => ({ status: 200, ok: true, json: async () => ({ name, version: '1.2.3', dist: { integrity } }) });
const status = code => ({ status: code, ok: false, json: async () => ({}) });
const decoded = url => decodeURIComponent(url.split('/')[3]);

function clockedSleep() {
  let now = 0;
  const pauses = [];
  return { pauses, clock: () => now, sleep: async ms => { pauses.push(ms); now += ms; } };
}

function registry(content, visible) {
  return async url => {
    const pkg = content.packages.find(p => p.name === decoded(url));
    return visible.has(pkg.name) ? found(pkg.name, pkg.integrity) : status(404);
  };
}

const verify = (timing, fetchImpl) => publication.verify(path.join(dir, publication.MANIFEST), { ...timing, fetchImpl });

test('verify waits for a delayed registry and then succeeds', async () => {
  const content = manifest();
  const timing = clockedSleep();
  let calls = 0;
  await verify(timing, async () => (++calls < 4 ? status(404) : found('@org/first', content.packages[0].integrity)));
  assert.equal(timing.pauses.length, 3);
});

test('verify fails after 600 s of 404 shared between packages', async () => {
  manifest(['@org/first', '@org/second']);
  const timing = clockedSleep();
  await assert.rejects(verify(timing, async () => status(404)), /@org\/first@1\.2\.3/);
  assert.equal(timing.clock(), 600000);
});

test('verify fails at once on a different integrity, a 403 or invalid JSON', async () => {
  manifest();
  for (const response of [found('@org/first', 'sha512-other'), status(403),
    { status: 200, ok: true, json: async () => { throw new SyntaxError('invalid JSON'); } }]) {
    const timing = clockedSleep();
    await assert.rejects(verify(timing, async () => response));
    assert.deepEqual(timing.pauses, []);
  }
});

test('verify retries 429, 5xx and network errors', async () => {
  const content = manifest();
  const responses = [status(503), status(429), new Error('network'), found('@org/first', content.packages[0].integrity)];
  const timing = clockedSleep();
  await verify(timing, async () => {
    const response = responses.shift();
    if (response instanceof Error) throw response;
    return response;
  });
  assert.equal(timing.pauses.length, 3);
});

function npm(results) {
  const calls = [];
  const run = async (command, args) => {
    calls.push([command, ...args]);
    return results.length > 1 ? results.shift() : results[0];
  };
  return { calls, run };
}
const ok = { code: 0, output: '' };
const fail = output => ({ code: 1, output });

test('publish retries a transient transparency log error', async () => {
  const content = manifest();
  const { calls, run } = npm([fail(TLOG), fail(TLOG), ok]);
  const timing = clockedSleep();
  await publication.publish(dir, { ...timing, run, fetchImpl: registry(content, new Set()) });
  assert.equal(calls.length, 3);
  assert.deepEqual(calls[0], ['npm', 'publish', path.join(dir, 'p0.tgz'), '--provenance', '--access', 'public']);
  assert.deepEqual(timing.pauses, [30000, 60000]);
});

test('publish fails after four transparency log errors', async () => {
  const content = manifest();
  const { calls, run } = npm([fail(TLOG)]);
  await assert.rejects(publication.publish(dir, { ...clockedSleep(), run, fetchImpl: registry(content, new Set()) }),
    /TLOG_CREATE_ENTRY_ERROR/);
  assert.equal(calls.length, 4);
});

test('publish does not retry other errors', async () => {
  const content = manifest();
  const { calls, run } = npm([fail('npm error code ENEEDAUTH')]);
  await assert.rejects(publication.publish(dir, { ...clockedSleep(), run, fetchImpl: registry(content, new Set()) }));
  assert.equal(calls.length, 1);
});

test('publish waits for an accepted but invisible version and checks its integrity', async () => {
  const content = manifest();
  for (const [integrity, succeeds] of [[content.packages[0].integrity, true], ['sha512-other', false]]) {
    const { calls, run } = npm([fail(CONFLICT)]);
    let reads = 0;
    const attempt = publication.publish(dir, { ...clockedSleep(), run,
      fetchImpl: async () => (++reads < 3 ? status(404) : found('@org/first', integrity)) });
    if (succeeds) await attempt; else await assert.rejects(attempt, /differs/);
    assert.equal(calls.length, 1);
  }
});

test('publish sends only the missing archive, in manifest order', async () => {
  const content = manifest(['@org/first', '@org/second']);
  const { calls, run } = npm([ok]);
  await publication.publish(dir, { ...clockedSleep(), run, fetchImpl: registry(content, new Set(['@org/first'])) });
  assert.deepEqual(calls.map(call => call[2]), [path.join(dir, 'p1.tgz')]);
});

test('publish passes npm an absolute path for a relative directory', async () => {
  // npm reads a bare dir/file.tgz as a GitHub shorthand, not as a file.
  const content = manifest();
  const { calls, run } = npm([ok]);
  const relative = path.relative(process.cwd(), dir);
  await publication.publish(relative, { ...clockedSleep(), run, fetchImpl: registry(content, new Set()) });
  assert.deepEqual(calls.map(call => call[2]), [path.resolve(relative, 'p0.tgz')]);
});

test('publish rejects a modified archive before calling npm', async () => {
  const content = manifest(['@org/first', '@org/second']);
  fs.writeFileSync(path.join(dir, 'p1.tgz'), 'tampered');
  const { calls, run } = npm([ok]);
  await assert.rejects(publication.publish(dir, { ...clockedSleep(), run, fetchImpl: registry(content, new Set()) }), /p1\.tgz/);
  assert.equal(calls.length, 0);
});

test('manifest rejects file paths outside its directory', () => {
  const content = manifest();
  content.packages[0].file = '../p0.tgz';
  fs.writeFileSync(path.join(dir, publication.MANIFEST), JSON.stringify(content));
  assert.throws(() => publication.readManifest(path.join(dir, publication.MANIFEST)));
});

function packSetup(packages) {
  const policy = path.join(dir, 'policy.json');
  fs.writeFileSync(policy, JSON.stringify({ tag_prefix: 'v', outputs: { packages: Object.keys(packages) } }));
  const output = path.join(dir, 'out');
  const calls = [];
  const run = async (command, args) => {
    calls.push([command, ...args]);
    if (command === 'pnpm' && args[2] === 'pack') {
      const { name = args[1], version = '1.2.3' } = packages[args[1]];
      fs.writeFileSync(path.join(args[4], `${args[1].replace('@', '').replace('/', '-')}.tgz`), JSON.stringify({ name, version }));
    }
    if (command === 'tar') return { code: 0, output: fs.readFileSync(args[1], 'utf8') };
    return ok;
  };
  return { policy, output, calls, run };
}

test('pack builds every package before packing and records integrity', async () => {
  const { policy, output, calls, run } = packSetup({ '@org/first': {}, '@org/second': {} });
  await publication.pack(policy, 'v1.2.3', output, { run });
  assert.deepEqual(calls.filter(c => c[0] === 'pnpm').map(c => `${c[2]} ${c[3]}`),
    ['@org/first run', '@org/second run', '@org/first pack', '@org/second pack']);
  const written = publication.readManifest(path.join(output, publication.MANIFEST));
  assert.equal(written.version, '1.2.3');
  assert.deepEqual(written.packages.map(p => p.name), ['@org/first', '@org/second']);
  assert.equal(written.packages[0].integrity, fileIntegrity(path.join(output, written.packages[0].file)));
});

test('pack rejects a package name or version that differs from the policy and tag', async () => {
  for (const spec of [{ version: '1.2.4' }, { name: '@org/other' }]) {
    const { policy, output, run } = packSetup({ '@org/first': spec });
    await assert.rejects(publication.pack(policy, 'v1.2.3', output, { run }));
    fs.rmSync(output, { recursive: true, force: true });
  }
});

test('build-env accepts empty values and rejects reserved, duplicate or malformed keys', () => {
  assert.deepEqual(publication.parseBuildEnv('A_1=x=y\n\nEMPTY=\n'), [['A_1', 'x=y'], ['EMPTY', '']]);
  for (const text of ['PATH=x', 'NODE_OPTIONS=x', 'GITHUB_TOKEN=x', 'RUNNER_TEMP=x', 'ACTIONS_X=x', 'A=1\nA=2', 'a=1', 'NOVALUE']) {
    assert.throws(() => publication.parseBuildEnv(text), undefined, text);
  }
});
