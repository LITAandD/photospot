// 웹 폰트(F004): Google Fonts CSS의 @font-face를 theme.ts 가족명으로 복제하고, CSS는 한 번만 요청하며, 실패해도 첫 화면을 막지 않는다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const file = path.resolve(__dirname, '../src/fonts.web.ts');
/** 모듈을 새로 읽는다: loadWebFonts 는 모듈 단위로 한 번만 요청하므로(pending) 시나리오마다 새 모듈이 필요하다. */
function loadModule() {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true } }).outputText,
    { module: mod, exports: mod.exports, console, Promise, require: name => { assert.equal(name, 'react'); return { useEffect() {} }; } }, { filename: file });
  return mod.exports;
}
const { GOOGLE_FONTS_CSS, FAMILY_ALIASES, aliasRules, loadWebFonts, useAppFonts } = loadModule();

assert.ok(GOOGLE_FONTS_CSS.startsWith('https://fonts.googleapis.com/css2?'));
assert.match(GOOGLE_FONTS_CSS, /display=swap/);
assert.match(GOOGLE_FONTS_CSS, /family=Gowun\+Batang:wght@700/);
assert.match(GOOGLE_FONTS_CSS, /family=IBM\+Plex\+Sans\+KR:wght@400;500;600/);
// 모든 화면에 쓰는 산세리프 가족명이 웹 별칭에 있다. 이전 명조 별칭도 유지한다.
const theme = fs.readFileSync(path.resolve(__dirname, '../src/theme.ts'), 'utf8');
for (const name of ['IBMPlexSansKR_400Regular', 'IBMPlexSansKR_500Medium', 'IBMPlexSansKR_600SemiBold']) {
  assert.ok(theme.includes(`"${name}"`), name + ' in theme.ts');
  assert.ok(Object.values(FAMILY_ALIASES).some(weights => Object.values(weights).includes(name)), name + ' aliased');
}
assert.ok(!fs.readFileSync(file, 'utf8').includes('@expo-google-fonts'), '웹 번들에 TTF를 싣지 않는다');

const face = (family, weight, range) => ({ cssText: `@font-face { font-family: ${family}; font-style: normal; font-weight: ${weight}; font-display: swap; src: url("https://fonts.gstatic.com/s/x/${weight}.woff2") format("woff2"); unicode-range: ${range}; }` });
const rules = [face('"Gowun Batang"', 700, 'U+AC00-D7A3'), face("'IBM Plex Sans KR'", 400, 'U+0000-00FF'), face('"IBM Plex Sans KR"', 600, 'U+1100-11FF'),
  face('"IBM Plex Sans KR"', 300, 'U+0000-00FF'), face('"Other"', 400, 'U+0000-00FF'), { cssText: '.x { color: red; }' }];
const css = aliasRules(rules);
const faces = css.split('\n');
assert.equal(faces.length, 3, '알 수 없는 가족·굵기와 일반 규칙은 빼고 조각마다 한 규칙');
assert.match(faces[0], /^@font-face \{ font-family: GowunBatang_700Bold; .*unicode-range: U\+AC00-D7A3; \}$/);
assert.match(faces[1], /font-family: IBMPlexSansKR_400Regular;/);
assert.match(faces[2], /font-family: IBMPlexSansKR_600SemiBold;/);
for (const line of faces) { assert.match(line, /font-display: swap/); assert.match(line, /fonts\.gstatic\.com/); assert.doesNotMatch(line, /Gowun Batang|Plex Sans/); }

function fakeDocument({ readable = true, fail = false } = {}) {
  const head = { children: [], append(...nodes) { this.children.push(...nodes); for (const node of nodes) if (node.rel === 'stylesheet') setTimeout(() => fail ? node.onerror() : node.onload()); }, appendChild(node) { this.children.push(node); } };
  const byId = {};
  return { head, byId, createElement(tag) {
    const node = { tag, set id(value) { byId[value] = this; this._id = value; }, get id() { return this._id; } };
    if (tag === 'link') Object.defineProperty(node, 'sheet', { get() { if (!readable) throw new Error('SecurityError'); return { cssRules: rules }; } });
    return node;
  }, getElementById: id => byId[id] ?? null };
}
(async () => {
  let doc = fakeDocument();
  const first = loadWebFonts(doc);
  assert.equal(loadWebFonts(doc), first, 'CSS는 한 번만 요청한다');
  assert.equal(await first, true);
  const link = doc.head.children.find(n => n.rel === 'stylesheet');
  assert.equal(link.href, GOOGLE_FONTS_CSS);
  assert.equal(link.crossOrigin, 'anonymous', 'cssRules를 읽으려면 CORS 링크여야 한다');
  assert.ok(doc.head.children.some(n => n.rel === 'preconnect' && n.href === 'https://fonts.gstatic.com'));
  assert.equal(doc.byId['app-font-aliases'].textContent, css);
  assert.equal(useAppFonts(), true, '폰트를 기다리지 않고 첫 화면을 그린다');

  // 2026-12-17 E안: 빌드가 <link id="app-fonts" rel="preload" as="style"> 를 미리 넣어 두면(렌더 비차단) 번들이 stylesheet 로 전환해 적용한다.
  function preloadDocument({ rel = 'preload', as = 'style', loaded = false } = {}) {
    const listeners = {};
    let sheet = loaded ? { cssRules: rules } : null;
    const link = { tag: 'link', _id: 'app-fonts', rel, href: GOOGLE_FONTS_CSS, crossOrigin: 'anonymous',
      get id() { return this._id; },
      removeAttribute(name) { delete this[name]; },
      addEventListener(type, fn) { (listeners[type] ??= []).push(fn); },
      get sheet() { return sheet; },
      /** 브라우저가 CSS 를 적용해 sheet 를 붙인 상태 */
      attachSheet() { sheet = { cssRules: rules }; },
      dispatch(type) { for (const fn of listeners[type] ?? []) fn(); } };
    if (as !== undefined) link.as = as;
    const inner = fakeDocument();
    inner.head.children.push(link);
    inner.byId['app-fonts'] = link;
    return Object.assign(inner, { link });
  }
  const stillPending = promise => Promise.race([promise.then(() => 'settled'), new Promise(r => setTimeout(() => r('pending'), 20))]);
  const fontLinks = d => d.head.children.filter(n => n.href === GOOGLE_FONTS_CSS);

  // (1) preload 링크 재사용: 새 링크를 만들지 않고(CSS 요청 1회) rel → stylesheet, as 제거, load 뒤 별칭 설치 → true
  {
    const m = loadModule();
    const d = preloadDocument();
    const result = m.loadWebFonts(d);
    assert.equal(m.loadWebFonts(d), result, '한 번만');
    assert.equal(fontLinks(d).length, 1, 'preload 링크가 있으면 새 링크를 만들지 않는다(CSS 요청 1회)');
    assert.equal(fontLinks(d)[0], d.link);
    assert.equal(d.link.rel, 'stylesheet', 'preload → stylesheet 로 전환해 미리 받은 CSS 를 적용한다');
    assert.equal(d.link.as, undefined, 'as="style" 은 지운다');
    assert.equal(d.link.crossOrigin, 'anonymous', 'crossorigin 은 그대로(같아야 재요청 없이 캐시를 쓴다)');
    assert.equal(d.byId['app-font-aliases'], undefined, 'load 전에는 별칭이 없다');
    assert.equal(await stillPending(result), 'pending', 'load 전에는 끝내지 않는다');
    d.link.attachSheet(); d.link.dispatch('load');
    assert.equal(await result, true);
    assert.equal(d.byId['app-font-aliases'].textContent, css, 'load 뒤 #app-font-aliases 가 들어간다');
    assert.equal(fontLinks(d).length, 1, '그 뒤에도 링크는 하나');
  }
  // (2) 전환 전에 preload 의 load 가 먼저 와도(sheet 없음) 끝내지 않고 다음 load(stylesheet) 에서 설치한다
  {
    const m = loadModule();
    const d = preloadDocument();
    const result = m.loadWebFonts(d);
    d.link.dispatch('load');                                                    // preload 의 load: sheet 아직 null
    assert.equal(await stillPending(result), 'pending', 'sheet 없는 load 로는 끝내지 않는다(false 도 아니다)');
    assert.equal(d.byId['app-font-aliases'], undefined);
    d.link.attachSheet(); d.link.dispatch('load');
    assert.equal(await result, true, '다음 load 에서 설치');
    assert.equal(d.byId['app-font-aliases'].textContent, css);
  }
  // (3) error → false (시스템 폰트 유지), 별칭 없음
  {
    const m = loadModule();
    const d = preloadDocument();
    const result = m.loadWebFonts(d);
    d.link.dispatch('error');
    assert.equal(await result, false);
    assert.equal(d.byId['app-font-aliases'], undefined);
    assert.equal(fontLinks(d).length, 1, '실패해도 다시 요청하지 않는다');
  }
  // (4) 이미 stylesheet 로 붙어 있고 sheet 가 있으면(이전 빌드·개발 서버) 전과 같이 바로 설치
  {
    const m = loadModule();
    const d = preloadDocument({ rel: 'stylesheet', as: undefined, loaded: true });
    assert.equal(await m.loadWebFonts(d), true);
    assert.equal(d.link.rel, 'stylesheet');
    assert.equal(d.byId['app-font-aliases'].textContent, css);
  }

  // 빌드 스크립트(scripts/build-web-preview.cjs) 의 META: preload 링크 + preconnect 둘, googleapis 에 rel="stylesheet" 없음, 인라인 onload 없음
  {
    const build = fs.readFileSync(path.resolve(__dirname, '../../scripts/build-web-preview.cjs'), 'utf8');
    const start = build.indexOf('const META = [');
    const end = build.indexOf('].join(', start);
    assert.ok(start > 0 && end > start, '빌드 스크립트의 META 배열을 찾지 못했어요');
    const meta = build.slice(start, end);
    const tags = meta.split('\n').filter(line => !line.trim().startsWith('//')).join('\n');   // 주석 줄은 빼고 실제 태그만
    const links = [...tags.matchAll(/<link [^>]*>/g)].map(m => m[0]);
    const fontLink = links.filter(l => l.includes('fonts.googleapis.com/css2'));
    assert.equal(fontLink.length, 1, '글꼴 CSS 링크는 하나');
    assert.match(fontLink[0], /\bid="app-fonts"/, 'fonts.web.ts 가 재사용하는 id');
    assert.match(fontLink[0], /\brel="preload"/, '렌더를 막지 않는 preload (2026-12-17 E안)');
    assert.match(fontLink[0], /\bas="style"/);
    assert.match(fontLink[0], /\bcrossorigin="anonymous"/, 'cssRules 를 읽으려면 CORS 링크');
    assert.match(fontLink[0], /display=swap/);
    assert.ok(fontLink[0].includes(`href="${GOOGLE_FONTS_CSS}"`), '글꼴 가족·굵기 URL 은 fonts.web.ts 의 GOOGLE_FONTS_CSS 와 한 글자도 다르지 않다');
    assert.ok(!links.some(l => l.includes('fonts.googleapis.com') && /\brel="stylesheet"/.test(l)), 'googleapis 에 렌더 차단 rel="stylesheet" 링크가 없다');
    assert.ok(links.some(l => /\brel="preconnect"/.test(l) && l.includes('href="https://fonts.googleapis.com"')), 'googleapis preconnect');
    assert.ok(links.some(l => /\brel="preconnect"/.test(l) && l.includes('href="https://fonts.gstatic.com"') && /\bcrossorigin\b/.test(l)), 'gstatic preconnect(crossorigin) 유지');
    assert.ok(!/\bonload=/i.test(tags), '인라인 onload 는 CSP script-src \'self\' 가 막으므로 쓰지 않는다');
    assert.ok(!/<noscript/i.test(tags), 'noscript 폴백 없음(JS 필수 앱)');
    assert.match(meta, /script-src 'self'/, '왜 인라인 onload 가 없는지 주석으로 남긴다');
  }
  console.log('fonts.web ok (preload link reuse: rel→stylesheet, wait for sheet, error→false; build META preload+preconnect, no blocking stylesheet, no inline onload)');
})().catch(error => { console.error(error); process.exit(1); });
