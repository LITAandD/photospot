// 링크는 키보드 Enter로도 열려야 한다 (2026-12-28). react-native-web은 role="link"의 Enter를 브라우저에 맡기므로 주소(href)가 없으면 열리지 않는다.
// 공용 부품 AddressLink의 동작과, 화면 어디에도 주소 없는 link가 새로 생기지 않는지를 본다. 실제 키 입력은 e2e의 *_smoke.py가 맡는다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
const root = path.resolve(__dirname, '..');

// --- 앞으로의 화면: role="link"는 AddressLink와, expo-router Link로 감싸 주소를 받는 ui.tsx의 공용 부품에만 둔다 ---------------------
/** 소스에서 값으로 쓴 'link'(role을 변수·표·기본값으로 돌려 줘도)와 주소 없는 <a>·AddressLink의 줄 번호. 주석·타입은 세지 않도록 구문을 읽는다 */
function bareLinks(text, name = 'sample.tsx') {
  const source = ts.createSourceFile(name, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX), found = [];
  const add = node => found.push(source.getLineAndCharacterOfPosition(node.getStart()).line + 1);
  const creates = node => ts.isCallExpression(node.parent) && /(^|\.)createElement$/.test(node.parent.expression.getText());
  const visit = node => {
    if (ts.isStringLiteralLike(node) && !ts.isLiteralTypeNode(node.parent)) {
      if (node.text === 'link' && !creates(node)) add(node);         // createElement('link')는 글꼴 파일을 부르는 <link>
      if (node.text === 'a' && creates(node)) add(node);
    }
    if ((ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) && ['a', 'AddressLink'].includes(node.tagName.getText())) {
      const href = node.attributes.properties.find(p => p.name?.getText() === 'href')?.initializer;
      if (!href || /^\{?\s*(""|\'\'|``|undefined|null)\s*\}?$/.test(href.getText())) add(node);
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return found;
}
/** 붙인 주소와 눌렀을 때 여는 주소가 다른 AddressLink. 여는 함수가 화면 밖에서 온 것(onPress={onOpen})은 화면별 검사가 본다 */
function crossedLinks(text, name = 'sample.tsx') {
  const source = ts.createSourceFile(name, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX), found = [];
  const plain = node => (ts.isJsxExpression(node) ? node.expression : node).getText().replaceAll('!', '').replaceAll("'", '"');
  const visit = node => {
    if ((ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) && node.tagName.getText() === 'AddressLink') {
      const given = key => node.attributes.properties.find(p => p.name?.getText() === key)?.initializer;
      const opens = call => { if (ts.isCallExpression(call) && /(^|\.)(open|openSource|openURL|push)$/.test(call.expression.getText()) && plain(call.arguments[0]) !== plain(given('href'))) found.push(source.getLineAndCharacterOfPosition(node.getStart()).line + 1); ts.forEachChild(call, opens); };
      if (given('href') && given('onPress')) opens(given('onPress'));
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return found;
}
// 검사 자신이 잡아낼 수 있는지부터 본다
for (const caught of ['<Pressable accessibilityRole="link" onPress={go} />', "<Text role={href ? 'link' : 'button'}>x</Text>", "{ accessibilityRole: 'link' }", "{ ['role']: 'link' }", "cloneElement(x, { role: 'link' })",
  "({ role = 'link' }) => <View role={role} />", "{ web: 'link' }[os]", '<a onClick={go}>x</a>', '<a href={undefined}>x</a>', "React.createElement('a', { onClick: go })", '<AddressLink href="" onPress={go} />'])
  assert.deepEqual(bareLinks(`\nconst a = ${caught};`), [2], caught);
assert.deepEqual(bareLinks("const role = href ? 'link' : 'button';\nconst a = <Pressable accessibilityRole={role} />;"), [1]);
assert.deepEqual(bareLinks(`// accessibilityRole="link"
type Role = 'link' | 'button';
const a = <><AddressLink href="/x" onPress={go} /><a href="/x">x</a><Pressable accessibilityRole="button" /><Text>link</Text></>, b = doc.createElement('link');`), []);
assert.deepEqual(crossedLinks("const a = <AddressLink href={s.url} onPress={() => { clear(); Linking.openURL(s!.url).catch(fail); }} />;\nconst b = <AddressLink href={s.url} onPress={() => open(s.photo)} />;\nconst c = <AddressLink href=\"/privacy\" onPress={()=>router.push('/privacy')} />;"), [2]);

const files = dir => fs.readdirSync(dir, { withFileTypes: true }).flatMap(entry => entry.isDirectory() ? files(path.join(dir, entry.name)) : /\.[jt]sx?$/.test(entry.name) ? [path.join(dir, entry.name)] : []);
const found = {}, crossed = [];
for (const file of [...files(path.join(root, 'app')), ...files(path.join(root, 'src'))]) {
  const text = fs.readFileSync(file, 'utf8'), name = path.relative(root, file).replaceAll('\\', '/'), lines = bareLinks(text, file);
  if (lines.length) found[name] = lines;
  crossed.push(...crossedLinks(text, file).map(line => `${name}:${line}`));
}
const allowed = { 'src/components/address-link.tsx': 1, 'src/components/ui.tsx': 3 };   // ui.tsx: 건너뛰기·ListRow·IconButton (test-ui-aria.cjs가 href와 짝인지 본다)
const extra = Object.entries(found).filter(([file, lines]) => lines.length !== allowed[file]).map(([file, lines]) => `${file}:${lines.join(',')}`);
assert.deepEqual(extra, [], '주소 없는 link는 키보드 Enter로 열리지 않는다. src/components/address-link.tsx의 AddressLink를 쓰세요');
assert.deepEqual(crossed, [], '링크에 붙인 주소(href)와 눌렀을 때 여는 주소가 다르다');

// --- AddressLink -------------------------------------------------------------------------------------------------------------------
const compiled = ts.transpileModule(fs.readFileSync(path.join(root, 'src/components/address-link.tsx'), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
}).outputText;
function load(reactNative) {
  const mod = { exports: {} };
  vm.runInNewContext(compiled, { module: mod, exports: mod.exports, require: name => {
    if (name === 'react') return React;
    if (name === 'react-native') return reactNative;
    throw Error(name);
  } });
  return mod.exports.AddressLink;
}
// 설치된 react-native-web이 실제로 <a href>를 그린다. 바깥 주소는 새 탭, 앱 안 화면은 같은 탭
const Web = load({ ...require('react-native-web'), Platform: { OS: 'web' } });
const html = props => renderToStaticMarkup(React.createElement(Web, { onPress() {}, ...props }, '출처'));
const outside = html({ href: 'https://example.com/a?b=1&c=2', accessibilityLabel: '사진 출처' });
for (const part of [/^<a /, / role="link"/, / href="https:\/\/example\.com\/a\?b=1&amp;c=2"/, / target="_blank"/, / rel="noopener"/, / aria-label="사진 출처"/]) assert.match(outside, part);
const inside = html({ href: '/privacy', inApp: true });
assert.match(inside, /^<a [^>]*href="\/privacy"/);
assert.doesNotMatch(inside, / target=| rel=/);

const draw = (os, props) => {
  const Link = load({ Pressable: 'Pressable', Platform: { OS: os } });
  let presses = 0, tree;
  act(() => { tree = create(React.createElement(Link, { href: '/privacy', onPress: () => { presses += 1; }, ...props }, '안내')); });
  const link = tree.root.findByType('Pressable').props;
  /** 눌렀을 때 [화면이 연 횟수, 브라우저에 맡긴 횟수] */
  const press = keys => { let left = 1; const before = presses; act(() => link.onPress({ preventDefault() { left = 0; }, ...keys })); return [presses - before, left]; };
  return { link, press };
};
for (const os of ['web', 'ios', 'android']) {
  assert.deepEqual({ ...draw(os).link.style }, { minHeight: 44, justifyContent: 'center' }, `${os}: 누르는 높이 44px`);
  assert.deepEqual({ ...draw(os, { style: { minWidth: 44, justifyContent: 'flex-start' } }).link.style }, { minHeight: 44, justifyContent: 'flex-start', minWidth: 44 });
}
// 어떻게 눌러도 여는 쪽은 하나뿐이다: 화면이 열면 브라우저는 막고, 브라우저에 맡기면 화면은 열지 않는다
for (const keys of [{}, { ctrlKey: true }, { metaKey: true }, { shiftKey: true }]) assert.deepEqual(draw('web').press(keys), [1, 0], `바깥 주소는 늘 새 탭이라 화면이 연다 ${JSON.stringify(keys)}`);
assert.deepEqual(draw('web', { inApp: true }).press({}), [1, 0]);
for (const keys of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }]) assert.deepEqual(draw('web', { inApp: true }).press(keys), [0, 1], `앱 안 화면을 새 탭·새 창으로 ${JSON.stringify(keys)}`);
for (const os of ['ios', 'android']) {
  const { link, press } = draw(os);
  assert.ok(!('href' in link) && !('hrefAttrs' in link), `${os}: 웹 속성을 넘기지 않는다`);
  assert.equal(link.accessibilityRole, 'link');
  assert.deepEqual(press({}), [1, 1], `${os}: 전처럼 onPress 한 번, 웹 이벤트는 건드리지 않는다`);
}
console.log('Address link: no bare role=link in screens, real <a href>, one opener per press, native unchanged.');
