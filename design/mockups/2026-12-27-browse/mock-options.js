/* 시안용: 실제 둘러보기·둘러보기 상세 화면(DOM) 위에 바꿀 부분만 얹는다. 앱 코드는 고치지 않는다.
 * 색·글꼴·모서리 값은 app/src/theme.ts 의 값만 쓴다. 칩·버튼은 화면에 이미 있는 것을 복제해 모양을 그대로 쓴다.
 * capture.py 가 화면을 연 뒤 이 파일을 넣고 browseMock.* / detailMock.* 를 부른다. */
(() => {
  const C = { ink: '#24211F', muted: '#665D56', line: '#E4DAD2', card: '#FFFFFF', accentInk: '#006580' };
  const F = { body: 'IBMPlexSansKR_400Regular, system-ui, sans-serif', medium: 'IBMPlexSansKR_500Medium, system-ui, sans-serif', semibold: 'IBMPlexSansKR_600SemiBold, system-ui, sans-serif' };
  const main = () => document.querySelector('[role=main]');
  const el = (style, text, tag = 'div') => { const n = document.createElement(tag); Object.assign(n.style, { boxSizing: 'border-box', margin: 0 }, style); if (text != null) n.textContent = text; n.dataset.mock = ''; return n; };
  const body = (text, size = 15, extra = {}) => el({ fontFamily: F.body, fontSize: size + 'px', lineHeight: size * 1.55 + 'px', color: C.ink, ...extra }, text);
  const muted = (text, size = 13, extra = {}) => el({ fontFamily: F.body, fontSize: size + 'px', lineHeight: size * 1.6 + 'px', color: C.muted, ...extra }, text);
  const box = n => { const r = n.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left), w: Math.round(r.width), h: Math.round(r.height) }; };
  const byText = (text, root = main()) => [...root.querySelectorAll('*')].find(n => n.children.length === 0 && n.textContent.trim() === text);
  const label = n => n.querySelector('div');           // 칩·버튼 안의 글자 칸
  const limit = () => { const f = document.querySelector('[data-testid=public-place-actions]'); return f && f.getBoundingClientRect().top < innerHeight ? Math.round(f.getBoundingClientRect().top) : innerHeight; };

  /* ---------- 둘러보기 목록 ---------- */
  const cityRow = () => byText('서울').closest('button').parentElement;
  const list = () => { const card = document.querySelector('[data-testid=place-card]'); return card.parentElement.parentElement.parentElement; };
  const heading = () => main().querySelector('h2');

  window.browseMock = {
    /** (가) 도시 칩 아래에 구역 칩 한 줄. mode 'scroll' = 한 줄로 두고 옆으로 넘김(홈의 장소 종류 칩과 같은 방식), 'wrap' = 줄바꿈 */
    areas(names, selected, mode) {
      const row = cityRow(), chips = [...row.children];
      const on = chips.find(c => c.getAttribute('aria-pressed') === 'true'), off = chips.find(c => c.getAttribute('aria-pressed') !== 'true');
      const out = row.cloneNode(false); out.dataset.mock = 'areas'; out.setAttribute('role', 'group'); out.setAttribute('aria-label', '구역 선택');
      names.forEach((name, i) => { const chip = (i === selected ? on : off).cloneNode(true); label(chip).textContent = name; chip.style.flexShrink = '0'; out.append(chip); });
      Object.assign(out.style, { marginTop: '-6px' }, mode === 'scroll' ? { flexWrap: 'nowrap', overflowX: 'auto', scrollbarWidth: 'none' } : { flexWrap: 'wrap' });
      row.after(out);
      if (mode === 'scroll') out.children[selected].scrollIntoView({ block: 'nearest', inline: 'nearest' });
    },
    /** 구역 제목 옆 개수 글자. 예: ' · 66곳 중 12곳' */
    count(text) { heading().querySelector('span').textContent = text; },
    /** (나) 목록 끝의 안내 한 줄과 '더 보기' 버튼. button 이 없으면 끝까지 본 상태 */
    more(note, button) {
      const wrap = el({ display: 'flex', flexDirection: 'column', gap: '10px' }); wrap.dataset.mock = 'more';
      wrap.append(muted(note, 13, { textAlign: 'center' }));
      if (button) { const b = [...main().querySelectorAll('button')].find(n => n.textContent.trim() === '개인정보 안내 · 통계 선택').cloneNode(true); label(b).textContent = button; wrap.append(b); }
      list().after(wrap);
    },
    measure() {
      const card = document.querySelector('[data-testid=place-card]'), name = card.querySelector('[data-testid=place-name]');
      const areas = main().querySelector('[data-mock=areas]'), more = main().querySelector('[data-mock=more]');
      return { viewport: [innerWidth, innerHeight], cities: box(cityRow()), areas: areas && box(areas), heading: box(heading()), headingText: heading().textContent, count: box(heading().querySelector('span')), list: box(list()),
        firstCard: box(card), firstName: box(name), firstNameInFirstScreen: name.getBoundingClientRect().bottom <= innerHeight, cards: document.querySelectorAll('[data-testid=place-card]').length,
        more: more && box(more), moreButton: more && more.querySelector('button') && box(more.querySelector('button')),
        chip: areas && box(areas.children[0]), protectedFrames: [...document.querySelectorAll('[data-testid=place-card] img')].map(i => ({ fit: getComputedStyle(i).objectFit, ...box(i) })).filter(i => i.fit === 'contain').length };
    },
  };

  /* ---------- 둘러보기 상세 ---------- */
  const visit = () => document.querySelector('[data-testid=public-visit-info]');
  const row = (name, value) => { const r = el({ display: 'flex', gap: '12px', alignItems: 'baseline' }); r.dataset.mock = 'row';
    r.append(muted(name, 13, { width: '58px', flexShrink: 0 }), value ? body(value, 15, { flex: 1, minWidth: 0 }) : muted('확인 필요', 15, { flex: 1 })); return r; };
  const sourceLine = text => { const n = muted(text + ' ↗', 12, { minHeight: '44px', display: 'flex', alignItems: 'center', textDecoration: 'underline', textDecorationColor: C.line }); n.setAttribute('role', 'link'); n.dataset.mock = 'source'; return n; };

  window.detailMock = {
    /** '촬영일 기준 방문 정보' 카드: 큰 글자 한 줄과 관람료 한 줄을 이용시간·쉬는 날·요금 세 줄로. rows = [[이름, 값 또는 null]], source = '출처 · 확인일' */
    visitRows(rows, source, note) {
      const card = visit(), kids = [...card.children];            // [제목, 선택한 날짜, 큰 글자, (재확인 문구), 관람료 칸, 펼침 버튼]
      kids.slice(2, -1).forEach(n => n.style.display = 'none');
      const wrap = el({ display: 'flex', flexDirection: 'column', gap: '6px', marginTop: '6px' }); wrap.dataset.mock = 'rows';
      rows.forEach(([name, value]) => wrap.append(row(name, value)));
      const foot = el({ borderTop: `1px solid ${C.line}`, marginTop: '8px', paddingTop: '8px', display: 'flex', flexDirection: 'column' });
      if (note) foot.append(muted(note, 12));
      if (source) foot.append(sourceLine(source));
      kids[kids.length - 1].before(wrap, foot);
      if (source) kids[kids.length - 1].style.display = 'none';   // 출처·확인일이 늘 보이므로 '요금 조건·출처·확인일 ＋' 는 뺀다
    },
    /** 정보가 하나도 없을 때: 큰 '확인 필요' 두 줄 대신 문장 하나 */
    visitEmpty(text, hint) {
      const card = visit(), kids = [...card.children];
      kids.slice(2).forEach(n => n.style.display = 'none');
      const wrap = el({ display: 'flex', flexDirection: 'column', gap: '2px', marginTop: '6px' }); wrap.dataset.mock = 'rows';
      wrap.append(body(text, 15), muted(hint, 13)); card.append(wrap);
    },
    /** 장소 소개. where 'card' = 방문 정보 카드 아래 흰 카드(추천), 'top' = 이름 바로 아래 두 줄까지 */
    intro(text, source, where, more) {
      if (where === 'top') {
        const n = body(text, 15, { display: '-webkit-box', webkitLineClamp: '2', webkitBoxOrient: 'vertical', overflow: 'hidden' }); n.dataset.mock = 'intro';
        main().querySelector('h1').after(n); return;
      }
      const card = el({ backgroundColor: C.card, border: `1px solid ${C.line}`, borderRadius: '18px', padding: '16px', display: 'flex', flexDirection: 'column', gap: '6px' }); card.dataset.mock = 'intro';
      const title = body('장소 소개', 18); title.setAttribute('role', 'heading'); title.setAttribute('aria-level', '2');
      const links = el({ display: 'flex', flexWrap: 'wrap', columnGap: '14px' });   // 사진 출처 줄과 같은 모양: 출처 링크 먼저, 펼침은 끝에
      links.append(sourceLine(source));
      if (more) links.append(el({ fontFamily: F.medium, fontSize: '13px', color: C.accentInk, minHeight: '44px', display: 'flex', alignItems: 'center' }, more));
      card.append(title, body(text, 15), links);
      visit().after(card);
    },
    measure() {
      const q = s => { const n = document.querySelector(s); return n && box(n); }, lim = limit();
      const rows = document.querySelector('[data-mock=rows]'), intro = document.querySelector('[data-mock=intro]'), h1 = main().querySelector('h1');
      const address = [...h1.parentElement.children].find(n => n !== h1 && n.dataset.mock === undefined);
      const seen = b => !!b && b.bottom <= lim;
      const out = { viewport: [innerWidth, innerHeight], limit: lim, name: box(h1), address: address ? { text: address.textContent, ...box(address) } : null,
        photo: q('[data-testid=place-photo-image]'), photoFit: getComputedStyle(document.querySelector('[data-testid=place-photo-image]')).objectFit, credit: q('[data-testid=photo-credit]'),
        visitCheck: q('[data-testid=visit-check]'), visitInfo: q('[data-testid=public-visit-info]'), rows: rows && box(rows), intro: intro && box(intro), sources: [...document.querySelectorAll('[data-mock=source]')].map(n => ({ text: n.textContent, ...box(n) })) };
      out.visitCheckInFirstScreen = seen(out.visitCheck); out.rowsInFirstScreen = seen(out.rows); out.introInFirstScreen = seen(out.intro);
      out.smallestText = Math.min(...[...document.querySelectorAll('[data-mock] *, [data-mock]')].filter(n => n.children.length === 0 && n.textContent.trim()).map(n => parseFloat(getComputedStyle(n).fontSize)));
      return out;
    },
  };
})();
