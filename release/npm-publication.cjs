// Shared npm publication: pack in a job without OIDC, publish in the caller's Trusted Publishing job,
// and verify the registry before the GitHub Release is created.
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { registryHas, fileIntegrity, assertIdentity } = require('./npm-artifact.cjs');

const MANIFEST = 'npm-manifest.json';
const WAIT_MS = 600000;
const POLL_MS = 15000;
// Emitted while signing provenance, before anything is written to the registry, so publishing again is safe.
const TRANSIENT = 'TLOG_CREATE_ENTRY_ERROR';
const TRANSIENT_PAUSES_MS = [30000, 60000, 120000];
const CONFLICT = 'You cannot publish over the previously published versions';
const RESERVED_ENV = /^(PATH|NODE_OPTIONS|(GITHUB|RUNNER|ACTIONS)_.*)$/;

function run(command, args, { quiet = false } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'pipe'] });
    let output = '';
    for (const [stream, target] of [[child.stdout, process.stdout], [child.stderr, process.stderr]]) {
      stream.setEncoding('utf8');
      stream.on('data', data => {
        // Quiet callers parse stdout, so warnings on stderr must not mix into it.
        if (quiet && stream === child.stderr) {
          target.write(data);
          return;
        }
        output += data;
        if (!quiet) target.write(data);
      });
    }
    child.on('error', reject);
    child.on('close', code => resolve({ code, output }));
  });
}

const defaults = {
  run,
  fetchImpl: fetch,
  sleep: ms => new Promise(resolve => setTimeout(resolve, ms)),
  clock: () => Date.now(),
};

async function succeed(runner, command, args, options) {
  const { code, output } = await runner(command, args, options);
  if (code !== 0) throw new Error(`${command} ${args.join(' ')} failed with exit code ${code}`);
  return output;
}

function readManifest(manifestPath) {
  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  if (!Array.isArray(manifest.packages) || manifest.packages.length === 0) {
    throw new Error('npm manifest lists no package');
  }
  for (const { name, file, integrity } of manifest.packages) {
    assertIdentity(name, manifest.version);
    if (typeof file !== 'string' || file !== path.basename(file) || !file.endsWith('.tgz') ||
        typeof integrity !== 'string' || !integrity.startsWith('sha512-')) {
      throw new Error(`Invalid npm manifest entry for ${name}`);
    }
  }
  return manifest;
}

async function waitForRegistry(name, version, integrity, deadline, { fetchImpl, sleep, clock }) {
  for (;;) {
    let reason = 'not found';
    try {
      if (await registryHas(name, version, integrity, fetchImpl)) return;
    } catch (error) {
      if (!error.retryable) throw error;
      reason = error.message;
    }
    const remaining = deadline - clock();
    if (remaining <= 0) {
      throw new Error(`${name}@${version} is not on the npm registry after ${WAIT_MS / 1000}s (${reason})`);
    }
    process.stdout.write(`${name}@${version}: ${reason}; retrying (${Math.round(remaining / 1000)}s left)\n`);
    await sleep(Math.min(POLL_MS, remaining));
  }
}

async function verify(manifestPath, options = {}) {
  const context = { ...defaults, ...options };
  const manifest = readManifest(manifestPath);
  const deadline = context.clock() + WAIT_MS;
  for (const { name, integrity } of manifest.packages) {
    await waitForRegistry(name, manifest.version, integrity, deadline, context);
    process.stdout.write(`${name}@${manifest.version}: verified on the npm registry\n`);
  }
}

async function publishArchive(name, version, integrity, archive, context) {
  for (let attempt = 0; ; attempt += 1) {
    if (await registryHas(name, version, integrity, context.fetchImpl)) {
      process.stdout.write(`${name}@${version}: already published\n`);
      return;
    }
    const { code, output } = await context.run('npm', ['publish', archive, '--provenance', '--access', 'public']);
    if (code === 0) return;
    if (output.includes(CONFLICT)) {
      // An earlier attempt was accepted but the registry does not show it yet.
      await waitForRegistry(name, version, integrity, context.clock() + WAIT_MS, context);
      return;
    }
    if (!output.includes(TRANSIENT) || attempt >= TRANSIENT_PAUSES_MS.length) {
      const cause = output.includes(TRANSIENT) ? ` (${TRANSIENT} after ${attempt + 1} attempts)` : '';
      throw new Error(`npm publish failed for ${name}@${version}${cause}`);
    }
    await context.sleep(TRANSIENT_PAUSES_MS[attempt]);
  }
}

async function publish(directory, options = {}) {
  const context = { ...defaults, ...options };
  const manifest = readManifest(path.join(directory, MANIFEST));
  for (const { file, integrity } of manifest.packages) {
    if (fileIntegrity(path.join(directory, file)) !== integrity) {
      throw new Error(`Downloaded archive ${file} differs from the manifest`);
    }
  }
  for (const { name, file, integrity } of manifest.packages) {
    // Absolute: npm reads a bare dir/file.tgz as a GitHub shorthand, not as a file.
    await publishArchive(name, manifest.version, integrity, path.resolve(directory, file), context);
  }
}

async function pack(policyPath, tag, output, options = {}) {
  const context = { ...defaults, ...options };
  const { tag_prefix: prefix, outputs: { packages: names } } = JSON.parse(fs.readFileSync(policyPath, 'utf8'));
  if (!Array.isArray(names) || names.length === 0) throw new Error('Release policy lists no npm package');
  if (!tag.startsWith(prefix)) throw new Error(`Tag ${tag} does not start with ${prefix}`);
  const version = tag.slice(prefix.length);
  names.forEach(name => assertIdentity(name, version));
  const directory = path.resolve(output);
  fs.mkdirSync(directory, { recursive: true });
  // Build everything first: a package may need a sibling's build output when it is packed.
  for (const name of names) await succeed(context.run, 'pnpm', ['--filter', name, 'run', 'build']);
  const packages = [];
  for (const name of names) {
    const before = new Set(fs.readdirSync(directory));
    await succeed(context.run, 'pnpm', ['--filter', name, 'pack', '--pack-destination', directory]);
    const created = fs.readdirSync(directory).filter(file => file.endsWith('.tgz') && !before.has(file));
    if (created.length !== 1) throw new Error(`Expected one new archive for ${name}, found ${created.length}`);
    const archive = path.join(directory, created[0]);
    const packed = JSON.parse(await succeed(context.run, 'tar', ['-xzOf', archive, 'package/package.json'], { quiet: true }));
    if (packed.name !== name || packed.version !== version) {
      throw new Error(`Packed ${packed.name}@${packed.version} does not match ${name}@${version}`);
    }
    packages.push({ name, file: created[0], integrity: fileIntegrity(archive) });
  }
  fs.writeFileSync(path.join(directory, MANIFEST), `${JSON.stringify({ version, packages }, null, 2)}\n`);
}

function parseBuildEnv(text) {
  const entries = new Map();
  for (const line of text.split('\n')) {
    if (!line.trim()) continue;
    const match = /^([A-Z][A-Z0-9_]*)=(.*)$/.exec(line.replace(/\r$/, ''));
    // The value is never echoed: only the key, or nothing for a malformed line.
    if (!match) throw new Error('build-env lines must be KEY=value with an upper-case key');
    const [, key, value] = match;
    if (RESERVED_ENV.test(key) || entries.has(key)) throw new Error(`build-env key ${key} is reserved or repeated`);
    entries.set(key, value);
  }
  return [...entries];
}

module.exports = { MANIFEST, pack, publish, verify, readManifest, parseBuildEnv };

if (require.main === module) {
  const commands = {
    pack: [3, async (policyPath, tag, output) => {
      for (const [key, value] of parseBuildEnv(process.env.BUILD_ENV ?? '')) process.env[key] = value;
      await pack(policyPath, tag, output);
    }],
    publish: [1, publish],
    verify: [1, verify],
  };
  const [name, ...args] = process.argv.slice(2);
  (async () => {
    if (!Object.hasOwn(commands, name) || args.length !== commands[name][0]) {
      throw new Error('Usage: npm-publication.cjs pack POLICY TAG OUTPUT_DIR | publish DIR | verify MANIFEST');
    }
    await commands[name][1](...args);
  })().catch(error => { process.stderr.write(`${error.message}\n`); process.exitCode = 1; });
}
