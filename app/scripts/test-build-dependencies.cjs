// Exercise the real Expo consumers, not only the overridden version strings.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createRequire } = require('node:module');
const { execFileSync } = require('node:child_process');
const req = createRequire(path.resolve(__dirname, '../package.json'));
const tempRoot = fs.realpathSync(os.tmpdir());
const dir = fs.mkdtempSync(path.join(tempRoot, 'photospot-build-deps-'));

async function main() {
  try {
    for (const name of ['app/a.ts', 'app/.hidden.ts', 'app/b.js', 'app/skip/c.ts']) {
      const file = path.join(dir, name);
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, '');
    }
    const glob = req('glob');
    // All modern Expo callers must resolve the same tested implementation.
    const expo = createRequire(req.resolve('expo/package.json'));
    for (const consumer of ['@expo/config-plugins', '@expo/cli', '@expo/config', '@expo/fingerprint', '@expo/metro-config']) {
      const consumerRequire = createRequire(expo.resolve(`${consumer}/package.json`));
      assert.equal(consumerRequire('glob'), glob, consumer);
      const files = await consumerRequire('glob').glob('app/**/*.{ts,js}', {
        cwd: dir, dot: true, nodir: true, ignore: ['app/skip/**'],
      });
      assert.deepEqual(files.map(f => f.replace(/\\/g, '/')).sort(), ['app/.hidden.ts', 'app/a.ts', 'app/b.js']);
    }
    // Aborting a walk must not keep scanning the filesystem (GHSA-3g3m-2fjr-6pw4).
    let reads = 0;
    const io = {
      readdir: (...args) => { reads++; return fs.readdir(...args); },
      readdirSync: (...args) => { reads++; return fs.readdirSync(...args); },
    };
    await assert.rejects(glob.glob('**/*', { cwd: dir, signal: AbortSignal.abort(), fs: io }), /abort/i);
    assert.equal(reads, 0);
    // Both primary and ignore patterns must enforce brace expansion limits.
    // A bounded child timeout protects the test runner if the dependency regresses.
    execFileSync(process.execPath, ['-e', `
      const assert = require('node:assert/strict');
      const { Ignore, globSync } = require(${JSON.stringify(req.resolve('glob'))});
      assert.ok(new Ignore(['{1..101}{1..101}'], {}).relative.length <= 10000);
      assert.equal(new Ignore(['{a,b,c,d}'], {braceExpandMax:3}).relative.length, 3);
      globSync('app/*', {cwd:${JSON.stringify(dir)}, ignore:['{1..101}{1..101}']});
    `], { timeout: 5000, windowsHide: true, stdio: 'pipe' });

    const fingerprint = createRequire(expo.resolve('@expo/fingerprint/package.json'));
    assert.equal(fingerprint('minimatch'), req('minimatch'));
    const paths = fingerprint('./build/utils/Path.js');
    const ignore = ['**/node_modules/**', '!**/node_modules/keep/**', 'android/**', 'ios/**'];
    for (const [file, expected] of [
      ['node_modules/pkg/index.js', true], ['../node_modules/pkg/.config', true],
      ['node_modules/keep/index.js', false], ['app/main.ts', false],
      ['android/app/build.gradle', true], ['ios/Podfile', true],
    ]) assert.equal(paths.isIgnoredPath(file, ignore), expected, file);
    const matches = paths.buildPathMatchObjects(['app/**', '!app/keep.ts']);
    assert.equal(paths.isIgnoredPathWithMatchObjects('app/keep.ts', matches), false);
    assert.equal(paths.isIgnoredPathWithMatchObjects('app/.hidden.ts', matches), true);
    assert.equal(paths.buildDirMatchObjects(matches).some(m => m.match('app')), false);

    // plist 5 is ESM-only: Expo's xcode -> simple-plist chain must still load and round-trip it (GHSA-rwwr-mcmf-whxp).
    const configPlugins = createRequire(expo.resolve('@expo/config-plugins/package.json'));
    const xcode = createRequire(configPlugins.resolve('xcode/package.json'));
    const plist = xcode('simple-plist');
    const plistFile = path.join(dir, 'version.plist');
    const plistValue = { _XCCurrentVersionName: 'Model 2.xcdatamodel', list: ['한국어', '1 & 2'], on: true };
    plist.writeFileSync(plistFile, plistValue);
    assert.deepEqual({ ...plist.readFileSync(plistFile) }, plistValue);

    // domutils 4 is ESM-only (GHSA-42h4-gpjh-8xhf and five more). Its one consumer, react-native-svg's CSS inliner, must still load
    // css-select and match nodes. It passes its own adapter: css-select 5's default adapter does not work with domutils 4.
    const svg = createRequire(req.resolve('react-native-svg/package.json'));
    const loadSvg = (file, stubs) => {
      const mod = { exports: {} };
      const source = fs.readFileSync(path.join(path.dirname(svg.resolve('./package.json')), 'lib/commonjs', file), 'utf8');
      new Function('require', 'module', 'exports', source)(name => stubs[name] ?? svg(name), mod, mod.exports);
      return mod.exports;
    };
    const xml = loadSvg('xml.js', { './utils/fetchData': {}, './xmlTags': { tags: new Proxy({}, { get: (_, name) => name }) } });
    const { inlineStyles } = loadSvg('css/css.js', { 'react-native-svg': xml });
    const parsed = xml.parse('<svg><style>.on{fill:#FE7235} g > path{stroke:red} #t{opacity:.5} [id="dot"]{fill:blue}</style>'
      + '<g><path class="on"/><circle id="dot"/></g><path/><text id="t">한국어</text></svg>', inlineStyles);
    const styles = {};
    (function walk(children) { for (const { type, props } of children) if (type) { (styles[type] ??= []).push(props.style); walk([].concat(props.children ?? [])); } })(parsed.children);
    assert.deepEqual({ path: styles.path, circle: styles.circle, text: styles.text },
      { path: [{ fill: '#FE7235', stroke: 'red' }, undefined], circle: [{ fill: 'blue' }], text: [{ opacity: '.5' }] });

    const spawn = req('cross-spawn');
    const probe = path.join(dir, 'args.cjs');
    fs.writeFileSync(probe, 'process.stdout.write(JSON.stringify(process.argv.slice(2)));');
    const values = ['with space', '한국어', 'quote" & echo unexpected', '%PHOTOSPOT_TEST_VALUE%', '!PHOTOSPOT_TEST_VALUE!', '^caret', '(group)'];
    const options = { encoding: 'utf8', windowsHide: true, timeout: 5000,
      env: { ...process.env, PHOTOSPOT_TEST_VALUE: 'must-not-expand' } };
    const direct = spawn.sync(process.execPath, [probe, ...values], options);
    assert.equal(direct.status, 0, direct.stderr);
    assert.deepEqual(JSON.parse(direct.stdout), values);
    if (process.platform === 'win32') {
      // Harmless local .cmd shim: arguments must remain data across cmd's two parses.
      const batch = path.join(dir, 'probe.cmd');
      fs.writeFileSync(batch, `@echo off\r\n"${process.execPath}" "${probe}" %*\r\n`);
      const result = spawn.sync(batch, values, options);
      assert.equal(result.status, 0, result.stderr);
      assert.deepEqual(JSON.parse(result.stdout), values);
      assert.throws(() => spawn.sync(batch, ['line\nbreak'], options), /line|newline|CR|LF/i);
      console.log('Windows batch arguments: quotes, metacharacters and environment references remain literal.');
    } else console.log('Windows batch execution is covered on Windows; this runner verified direct spawning.');
  } finally {
    const target = fs.realpathSync(dir);
    assert.equal(path.dirname(target), tempRoot);
    assert.ok(path.basename(target).startsWith('photospot-build-deps-'));
    fs.rmSync(target, { recursive: true, force: true });
  }
  console.log('Expo glob/fingerprint consumers, cancellation, bounded ignore patterns and spawning passed.');
}
main().catch(error => { console.error(error); process.exitCode = 1; });
