// 없는 주소의 404 화면(deploy/vercel/404.html): 앱 번들 없이 나가는 정적 페이지라 theme.ts 를 가져다 쓸 수 없다.
// 그래서 여기서 theme.ts 의 값(아이보리 배경, 시안 버튼, 글자색, 모서리, 초점 테두리)과 앱이 쓰는 글꼴 주소를 그대로 쓰는지 확인한다.
// 2026-12-27 전에는 이 화면만 회색 배경(#f6f3ee)·짙은 녹색 버튼(#426557)·시스템 글꼴이었다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

function loadTs(file, modules) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
  }).outputText, { module: mod, exports: mod.exports, require: name => { if (name in modules) return modules[name]; throw Error(name); } });
  return mod.exports;
}
const { colors, radius, focusRing } = loadTs('theme.ts', { 'react-native': { Platform: { OS: 'web' } } });
const { GOOGLE_FONTS_CSS } = loadTs('fonts.web.ts', { react: { useEffect() {} } });
const html = fs.readFileSync(path.resolve(__dirname, '../../deploy/vercel/404.html'), 'utf8');
const css = /<style>([\s\S]*?)<\/style>/.exec(html)[1];
const rule = selector => {
  const found = new RegExp(`(?:^|})${selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\{([^}]*)\\}`).exec(css);
  assert.ok(found, `404.html 에 ${selector} 규칙이 있다`);
  return Object.fromEntries(found[1].split(';').filter(Boolean).map(part => { const at = part.indexOf(':'); return [part.slice(0, at).trim(), part.slice(at + 1).trim()]; }));
};

// 문구와 구조는 그대로: 제목 하나, 안내 한 줄, 처음으로 가는 링크 하나. 화면 이름은 "… · 포토스팟"
assert.match(html, /<html lang="ko">/);
assert.match(html, /<title>페이지를 찾을 수 없어요 · 포토스팟<\/title>/);
assert.equal(html.match(/<h1[ >]/g).length, 1, '1단계 제목은 하나');
assert.match(html, /<h1>페이지를 찾을 수 없어요<\/h1><p>주소가 잘못되었거나 더 이상 제공되지 않는 페이지예요\.<\/p><a href="\/">처음으로 돌아가기<\/a>/);
assert.match(html, /<meta name="viewport" content="width=device-width,initial-scale=1">/);

// 색은 theme.ts 에 있는 값만 쓴다(새 색을 만들지 않는다)
const allowed = new Set(Object.values(colors).map(value => value.toUpperCase()));
const used = css.match(/#[0-9a-fA-F]{3,8}\b/g) ?? [];
assert.ok(used.length > 0);
for (const color of used) assert.ok(allowed.has(color.toUpperCase()), `${color} 는 theme.ts 에 없는 색`);
assert.doesNotMatch(css, /rgb|hsl/i, '색은 theme.ts 의 16진수 값으로만 적는다');

const body = rule('body'), heading = rule('h1'), paragraph = rule('p'), link = rule('a'), focus = rule('a:focus-visible');
assert.equal(body.background, colors.bg, '배경은 아이보리');
assert.equal(body.color, colors.ink);
assert.equal(paragraph.color, colors.muted, '안내 문장은 앱의 보조 글자색(Muted)');
// 버튼은 ui.tsx Button(primary) 모양: 시안 바탕 + 짙은 글자 + 1px 테두리, 모서리 12, 높이 48 이상
assert.equal(link.background, colors.accent, '버튼 바탕은 시안');
assert.equal(link.color, colors.onAccent);
assert.equal(link.border, `1px solid ${colors.accentBorder}`);
assert.equal(link['border-radius'], `${radius.button}px`);
assert.equal(link['min-height'], '48px', '누르는 영역은 44px 이상(앱 버튼과 같은 48px)');
assert.equal(link['font-size'], '15px');
assert.equal(link['font-weight'], '600');
assert.equal(link['text-decoration'], 'none');
// 키보드 초점 테두리도 앱과 같은 값
assert.equal(focus.outline, `${focusRing.width}px solid ${focusRing.color}`);
assert.equal(focus['outline-offset'], `${focusRing.offset}px`);

// 글꼴: 앱과 같은 Google Fonts 주소(브라우저 캐시를 같이 쓴다)의 IBM Plex Sans KR. 못 받으면 시스템 글꼴로 바로 보인다
assert.ok(html.includes(`<link rel="stylesheet" href="${GOOGLE_FONTS_CSS}">`), '앱(fonts.web.ts)과 같은 글꼴 CSS 주소');
assert.match(GOOGLE_FONTS_CSS, /display=swap/);
// 글꼴 CSS 는 본문 뒤에 둔다. <head> 에 두면 글꼴 서버가 느릴 때 그동안 빈 화면이다(8초 지연 → 8초 동안 빈 화면이었다)
assert.doesNotMatch(html.slice(0, html.indexOf('</main>')), /rel="stylesheet"/, '글꼴 CSS 가 첫 화면을 막지 않는다');
assert.match(body.font, /^16px\/1\.7 "IBM Plex Sans KR",system-ui,sans-serif$/);
assert.equal(heading['font-weight'], '600', '제목은 앱 제목과 같은 굵기(SemiBold)');
const sizes = (css.match(/font(?:-size)?:\s*(\d+)px/g) ?? []).map(text => Number(/(\d+)px/.exec(text)[1]));
assert.ok(sizes.length >= 3 && sizes.every(size => size >= 12), `글자는 12px 이상: ${sizes}`);

// 운영 CSP(vercel.json)가 허용하는 것만 쓴다: 인라인 <style>, fonts.googleapis.com 스타일. 스크립트·이미지·다른 출처는 없다
assert.doesNotMatch(html, /<script|<img|javascript:| on[a-z]+=/i);
const origins = [...html.matchAll(/(?:href|src)="(https?:\/\/[^/"]+)/g)].map(match => match[1]);
assert.deepEqual([...new Set(origins)].sort(), ['https://fonts.googleapis.com', 'https://fonts.gstatic.com']);

console.log('404 page: ivory background, cyan primary button, theme ink/muted colors only, app font stylesheet, focus ring, copy and structure unchanged.');
