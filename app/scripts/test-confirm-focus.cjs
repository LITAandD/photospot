// 확인 상자 초점 (2026-12-24): 저장 '목록 비우기', 설정 '이 브라우저의 데이터 삭제'.
// - 키보드로 열면 초점이 확인 상자로 간다. 지우기 버튼이 아니어서 Enter 를 누르고 있거나 두 번 눌러도 지워지지 않는다.
// - 취소하면 연 버튼으로, 다 지우면 결과 안내로 간다. 어느 순간에도 초점이 화면 밖(body)으로 빠지지 않는다.
// 실제 화면 파일을 그려 놓고, 초점과 키 입력(누르고 있는 동안의 반복 포함)만 흉내 낸다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const h = React.createElement;
const flush = () => act(async () => { for (let i = 0; i < 6; i++) await Promise.resolve(); });
const text = (node) => typeof node === 'string' ? node : node.children.map(text).join('');

/** 화면 하나를 띄운다. os 가 web 이면 작은 document 를 함께 준다 */
async function open(file, { os = 'web', stubs }) {
  let tree;
  const body = { name: 'body' };
  const listeners = [];
  const state = { active: body, sawBody: false };
  const hosts = () => (tree ? tree.root.findAll((n) => typeof n.type === 'string') : []);
  // 화면 요소마다 하나씩 두는 가짜 DOM 노드. ref 로 받아 간 노드가 있으면 그것을 쓴다
  const made = new WeakMap();
  const el = (host) => host._fiber.ref?.current ?? made.get(host._fiber.stateNode) ?? made.set(host._fiber.stateNode, createNodeMock()).get(host._fiber.stateNode);
  const hostOf = (node) => hosts().find((n) => el(n) === node);
  const document = {
    body, title: '',
    // 초점을 가진 요소가 화면에서 사라지면 브라우저처럼 body 가 된다
    get activeElement() { return hostOf(state.active) ? state.active : body; },
    addEventListener(type, fn, o) { listeners.push({ type, fn, once: !!o?.once }); },
    removeEventListener(type, fn) { const i = listeners.findIndex((l) => l.type === type && l.fn === fn); if (i >= 0) listeners.splice(i, 1); },
  };
  function createNodeMock() { const node = {
    style: {}, attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, scrollIntoView() {},
    focus() { state.active = node; }, matches: () => true,
    contains: (other) => !!hostOf(node)?.findAll((n) => typeof n.type === 'string' && el(n) === other).length,
    closest() { let n = hostOf(node); while (n && n.props.role !== 'main') n = n.parent; return n ? el(n) : null; },
  }; return node; }
  const root = path.resolve(__dirname, '..');
  const cache = {};
  const FlatList = ({ data, ListHeaderComponent, ListEmptyComponent }) => h('List', null, ListHeaderComponent, data.length ? data.map((d) => h('Tile', { key: d.place_id })) : ListEmptyComponent);
  const base = {
    react: React,
    'react-native': { ...Object.fromEntries(['ActivityIndicator', 'Pressable', 'ScrollView', 'Text', 'TextInput', 'View'].map((n) => [n, n])), FlatList, Platform: { OS: os },
      StyleSheet: { create: (s) => s, flatten: (s) => Object.assign({}, ...[].concat(s).flat(Infinity).filter(Boolean)) } },
    'expo-router': { Link: 'Link', useRouter: () => ({ push() {}, replace() {} }), useFocusEffect() {} },
    'react-native-safe-area-context': { SafeAreaView: 'SafeAreaView' }, '@photospot/client': { ApiError: class extends Error {} },
    '@/components/icons': { BackIcon: 'BackIcon' }, '@/components/place-photo': { PlacePhoto: 'PlacePhoto' }, ...stubs,
  };
  const load = (relative) => {
    if (cache[relative]) return cache[relative].exports;
    const mod = cache[relative] = { exports: {} };
    const output = ts.transpileModule(fs.readFileSync(path.join(root, relative), 'utf8'), { compilerOptions: {
      module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText;
    vm.runInNewContext(output, { module: mod, exports: mod.exports, console, AbortController, Error, TypeError, ...(os === 'web' ? { document } : {}),
      require(name) {
        if (name in base) return base[name];
        const found = ['.ts', '.tsx'].map((ext) => name.replace(/^@\//, 'src/') + ext).find((f) => name.startsWith('@/') && fs.existsSync(path.join(root, f)));
        if (!found) throw Error(`${relative}: ${name}`);
        return load(found);
      } }, { filename: relative });
    return mod.exports;
  };
  await act(async () => { tree = create(h(load(file).default), { createNodeMock }); });
  await flush();
  const button = (name) => hosts().find((n) => n.type === 'Pressable' && n.props.accessibilityLabel === name);
  const dispatch = (type, e) => { for (const l of listeners.filter((x) => x.type === type)) { if (l.once) listeners.splice(listeners.indexOf(l), 1); l.fn(e); } };
  const at = () => hostOf(document.activeElement);
  /** Enter 를 한 번 내려 누름. 브라우저는 누르고 있는 동안의 반복 입력마다 초점이 있는 버튼을 누른다 */
  const down = async (repeat = false) => {
    let stopped = false;
    dispatch('keydown', { key: 'Enter', repeat, preventDefault() { stopped = true; } });
    const target = at();
    if (!stopped && target?.type === 'Pressable' && !target.props.disabled) { await act(async () => { target.props.onPress(); }); await flush(); }
    if (!at()) state.sawBody = true;
  };
  const up = () => dispatch('keyup', { key: 'Enter' });
  return { button, at, el, text: () => text(tree.root), listeners, state,
    find: (id) => hosts().find((n) => n.props.testID === id),
    group: () => hosts().find((n) => n.props.role === 'group'), hosts,
    name: (n) => n.props['aria-label'] ?? text(hosts().find((x) => x.props.id === n.props['aria-labelledby'])),
    description: (n) => (n.props['aria-describedby'] ?? '').split(' ').filter(Boolean).map((id) => text(hosts().find((x) => x.props.id === id))),
    focus: (name) => { const n = button(name); assert.ok(n, `버튼 없음: ${name}`); el(n).focus(); },
    enter: async () => { await down(); up(); },
    hold: async (times = 30) => { await down(); for (let i = 0; i < times; i++) await down(true); },
    release: up, close: () => act(() => tree.unmount()) };
}

function savedStubs({ fail = () => false, wait } = {}) {
  const db = { items: ['a', 'b', 'c'].map((place_id) => ({ place_id, name: place_id })), removed: [], loads: 0 };
  return { db, stubs: { '@/api': { today: () => '2026-12-24', api: {
    getBookmarks: async () => { if (db.loads++ && wait) await wait; return [...db.items]; },
    removeBookmark: async (id) => { if (fail(id)) throw new Error('지우지 못했어요'); db.removed.push(id); db.items = db.items.filter((p) => p.place_id !== id); },
  } } } };
}
function settingsStubs({ demo = true, fail = false } = {}) {
  const db = { deleted: 0, routes: [] };
  return { db, stubs: {
    '@/api': { DEMO: demo, api: { getProfile: async () => ({ saju_enabled: false }), session: async () => ({}) } },
    '@/analytics': { analyticsAllowed: async () => false, shotAnalyticsAllowed: async () => false },
    '@/auth/providers': { LoginCancelled: class extends Error {}, deleteAccountWithProvider: async () => { db.deleted++; if (fail) throw new Error('삭제하지 못했어요'); } },
    '@/state/onboarding': { useOnboarding: () => ({ dispatch() {} }) }, '@/state/sign-out': { signOutTo: (r) => db.routes.push(r), takeSignOutRoute() {} },
    '@/components/analytics-choice': { AnalyticsChoice: 'AnalyticsChoice' }, '@/components/profile-summary': { ProfileSummary: 'ProfileSummary' }, '@/components/shoot-plan': { SajuSummary: 'SajuSummary' },
  } };
}
const screens = [
  { file: 'app/saved.tsx', make: savedStubs, opener: '저장 목록 비우기', go: '모두 지우기', gone: (db) => db.removed.length,
    question: '저장한 장소 3곳을 모두 지울까요? 되돌릴 수 없어요.', details: [] },
  { file: 'app/settings.tsx', make: settingsStubs, opener: '이 브라우저의 데이터 삭제', go: '브라우저 데이터 삭제 확인', gone: (db) => db.deleted,
    question: '이 브라우저의 데이터를 삭제할까요?', details: ['이 브라우저에 보관한 프로필, 오행, 저장한 장소, 후기와 의견 메모를 삭제해요. 되돌릴 수 없어요.'] },
  { file: 'app/settings.tsx', make: () => settingsStubs({ demo: false }), opener: '회원 탈퇴', go: '계정과 개인정보 영구 삭제', gone: (db) => db.deleted,
    question: '계정을 삭제할까요?', details: ['프로필, 오행, 저장한 장소, 후기와 업로드한 사진이 삭제돼요. 되돌릴 수 없어요.', '유료 구독은 탈퇴로 취소되지 않아요. 먼저 후원·Plus 화면에서 스토어 구독을 관리해 주세요.'] },
];

(async () => {
  for (const { file, make, opener, go, gone, question, details } of screens) {
    const start = async () => { const { db, stubs } = make(); const p = await open(file, { stubs }); p.focus(opener); return { db, p }; };
    const inBox = (p, why) => { assert.ok(p.at(), `${opener}: ${why} — 초점이 사라졌어요`); assert.ok(p.at() === p.group(), `${opener}: ${why} — 초점은 확인 상자`); };

    // 열기: 상자가 초점을 받고, 이름(질문)과 설명(안내)을 읽는다
    let { db, p } = await start();
    await p.enter();
    inBox(p, 'Enter 로 열면');
    assert.equal(p.group().props.tabIndex, -1, 'Tab 순서에는 끼지 않는다');
    assert.equal(p.name(p.group()), question);
    assert.deepEqual(p.description(p.group()), details);
    assert.ok(!('outline' in (p.group().props.style ?? {})) && !('outlineColor' in (p.group().props.style ?? {})), '테두리 선은 :focus-visible 만 그린다 (마우스·터치에는 없음)');
    const order = p.hosts().filter((n) => n.type === 'Pressable' && [go, '취소'].includes(n.props.accessibilityLabel)).map((n) => n.props.accessibilityLabel);
    assert.deepEqual(order, [go, '취소'], '버튼 순서는 그대로');

    // 이어서 한 번 더 / 누르고 있기: 지워지지 않고 상자에 머문다
    await p.enter(); await p.enter();
    inBox(p, 'Enter 를 여러 번 눌러도');
    assert.equal(gone(db), 0, 'Enter 를 여러 번 눌러도 지워지지 않는다');
    await p.close();
    ({ db, p } = await start());
    await p.hold(); p.release();
    inBox(p, 'Enter 를 누르고 있어도');
    assert.equal(gone(db), 0, 'Enter 를 누르고 있어도 지워지지 않는다');

    // 취소: 연 버튼으로 돌아가고 지운 것이 없다. 누르고 있어도 다시 열리지 않고, 뗀 뒤에는 평소처럼 열린다
    p.focus('취소');
    await p.hold();
    assert.equal(p.at()?.props.accessibilityLabel, opener, '취소하면 연 버튼으로 돌아간다');
    assert.ok(!p.group(), '취소에서 Enter 를 누르고 있어도 다시 열리지 않는다');
    p.release();
    assert.equal(p.listeners.length, 0, '키를 떼면 막던 것도 풀린다');
    await p.enter();
    inBox(p, '뗀 뒤 다시 열면');
    assert.equal(gone(db), 0);
    assert.equal(p.state.sawBody, false, '초점이 body 로 빠진 적이 없다');
    await p.close();

    // 앱: 웹 전용 속성을 넣지 않고 초점도 건드리지 않는다 (document 가 없어도 오류가 없다)
    ({ db, p } = { db: null, p: await open(file, { os: 'ios', stubs: make().stubs }) });
    await act(async () => { p.button(opener).props.onPress(); });
    assert.ok(!p.group() && p.button(go), '앱에서는 상자 역할·이름을 따로 넣지 않는다');
    assert.ok(p.text().includes(question) && details.every((d) => p.text().includes(d)), '문구는 같다');
    await act(async () => { p.button('취소').props.onPress(); });
    assert.ok(p.button(opener));
    await p.close();
  }

  // 저장: 다 지우면 빈 목록 안내로. 누르고 있어도 하나씩 한 번만 지운다
  let { db, stubs } = savedStubs();
  let p = await open('app/saved.tsx', { stubs });
  p.focus('저장 목록 비우기'); await p.enter(); p.focus('모두 지우기'); await p.hold(); p.release();
  assert.deepEqual(db.removed, ['a', 'b', 'c']);
  assert.equal(text(p.at()), '아직 저장한 장소가 없어요. 장소 상세에서 저장을 눌러보세요.');
  assert.equal(p.state.sawBody, false);
  await p.close();

  // 목록을 다시 받는 게 늦으면 그동안 화면 맨 앞(main)에 있다가, 안내가 나오면 옮긴다
  for (const moved of [false, true]) {
    let arrive; const wait = new Promise((r) => { arrive = r; });
    ({ db, stubs } = savedStubs({ wait }));
    p = await open('app/saved.tsx', { stubs });
    p.focus('저장 목록 비우기'); await p.enter(); p.focus('모두 지우기'); await p.enter();
    assert.equal(p.at()?.props.role, 'main', '기다리는 동안 body 로 빠지지 않는다');
    assert.equal(p.el(p.at()).attrs.tabindex, '-1');
    if (moved) p.focus('추천 목록으로');
    arrive(); await flush();
    if (moved) assert.equal(p.at().props.accessibilityLabel, '추천 목록으로', '그사이 옮겨 간 초점은 빼앗지 않는다');
    else assert.match(text(p.at()), /^아직 저장한 장소가 없어요/);
    await p.close();
  }

  // 지우다 실패: 상자에 머물고 오류와 버튼이 그대로 있다
  ({ db, stubs } = savedStubs({ fail: (id) => id === 'b' }));
  p = await open('app/saved.tsx', { stubs });
  p.focus('저장 목록 비우기'); await p.enter(); p.focus('모두 지우기'); await p.hold(); p.release();
  assert.deepEqual(db.removed, ['a'], '누르고 있어도 다시 지우기를 시작하지 않는다');
  assert.ok(p.at() === p.group(), '실패해도 확인 상자에 머문다'); assert.ok(text(p.group()).includes('지우지 못했어요') && p.button('모두 지우기'));
  await p.close();
  ({ db, stubs } = settingsStubs({ fail: true }));
  p = await open('app/settings.tsx', { stubs });
  p.focus('이 브라우저의 데이터 삭제'); await p.enter(); p.focus('브라우저 데이터 삭제 확인'); await p.hold(); p.release();
  assert.equal(db.deleted, 1); assert.deepEqual(db.routes, ['/'], '삭제 뒤 이동할 곳은 그대로 첫 화면');
  assert.ok(p.at() === p.group(), '실패해도 확인 상자에 머문다'); assert.ok(p.text().includes('삭제하지 못했어요'));
  await p.close();
  console.log('Confirm focus: saved and settings confirmations take focus with a name, held or repeated Enter never deletes, cancel returns to the opener, deletion lands on the result, native unchanged.');
})().catch((error) => { console.error(error); process.exitCode = 1; });
