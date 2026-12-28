/* '방문 전 확인' 시안. 실제 둘러보기 상세 화면(웹 체험)에 넣어 배치만 바꿔 보는 스크립트. 앱 코드가 아니다.
 * window.visitMock.apply('A' | 'B' | 'C') → 배치 변경, .undo() → 원래대로, .sourceLine() → 혼잡도 줄 아래 출처 한 줄(예정) 추가.
 * 색·글꼴·모서리는 app/src/theme.ts, 줄 모양은 ui.tsx 의 SectionRow + section-card.tsx 의 SectionCard 값 그대로다. */
(() => {
  const C = { card: '#FFFFFF', line: '#E4DAD2', lineStrong: '#8D8178', ink: '#24211F', muted: '#665D56' };
  const F = w => `${w}, system-ui, sans-serif`;
  const PHOTO_MAX = 232;                    // 안 C: 사진 칸 최대 높이. 4:3·3:2 가로 사진이 거의 그대로 들어가는 값
  const css = (el, style) => { Object.assign(el.style, style); return el; };
  const el = (tag, style, text) => { const e = css(document.createElement(tag), { boxSizing: 'border-box', ...style }); if (text) e.textContent = text; return e; };

  const find = () => {
    const h1 = document.querySelector('h1,[role=heading][aria-level="1"]');
    const visit = document.querySelector('[aria-label="상세 방문 안내"]').parentElement;
    const credit = document.querySelector('[data-testid=photo-credit]');
    return { title: h1.parentElement, photo: credit ? credit.parentElement : null, img: document.querySelector('[data-testid=place-photo-image]'),
      info: document.querySelector('[data-testid=public-visit-info]'), visit, body: visit.parentElement, crowd: document.querySelector('[data-testid=place-crowding]') };
  };

  // '방문 전 확인' 카드(93px)를 운영시간·혼잡도와 같은 접힌 한 줄(54px)로
  const row = () => {
    const card = el('div', { background: C.card, border: `1px solid ${C.line}`, borderRadius: '16px', overflow: 'hidden', flexShrink: 0 });
    card.dataset.testid = 'visit-check';
    const head = el('div', {}); head.setAttribute('role', 'heading'); head.setAttribute('aria-level', '2');
    const button = el('button', { display: 'flex', width: '100%', minHeight: '52px', padding: '8px 16px', alignItems: 'center', justifyContent: 'space-between', gap: '12px', background: 'transparent', border: 0, textAlign: 'left', cursor: 'pointer' });
    button.dataset.testid = 'visit-check-toggle'; button.type = 'button';
    button.setAttribute('aria-label', '방문 전 확인, 시간표·휴관일·예약'); button.setAttribute('aria-expanded', 'false');
    button.append(el('span', { fontFamily: F('IBMPlexSansKR_600SemiBold'), fontSize: '15px', lineHeight: '21px', color: C.ink, flexShrink: 0 }, '방문 전 확인'));
    const side = el('span', { display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 1, minWidth: 0 });
    side.append(el('span', { fontFamily: F('IBMPlexSansKR_400Regular'), fontSize: '13px', lineHeight: '18.2px', color: C.muted, textAlign: 'right', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flexShrink: 1, minWidth: 0 }, '시간표·휴관일·예약'));
    const chevron = el('span', { fontFamily: 'system-ui, sans-serif', fontSize: '20px', lineHeight: '22px', color: C.lineStrong }, '›'); chevron.setAttribute('aria-hidden', 'true');
    side.append(chevron); button.append(side); head.append(button); card.append(head);
    return card;
  };

  let saved = null;
  const apply = option => {
    if (saved) undo();
    const n = find();
    saved = { n, order: [...n.body.children], visit: n.visit.style.cssText, img: n.img ? n.img.style.cssText : null };
    const r = saved.row = row();
    n.visit.style.display = 'none';
    if (option === 'A') n.title.after(r);                                   // 이름·주소 바로 아래, 사진 위
    if (option === 'B') { n.title.after(n.info); n.info.after(r); }         // 방문 정보 카드 + 줄을 사진 위로
    if (option === 'C') {                                                   // 순서는 그대로, 사진 칸 높이만 제한(자르지 않고 전체를 담음)
      n.info.after(r);
      if (n.img && n.img.getBoundingClientRect().height > PHOTO_MAX) css(n.img, { height: `${PHOTO_MAX}px`, objectFit: 'contain' });
    }
  };
  const undo = () => {
    if (!saved) return;
    saved.row.remove(); saved.order.forEach(c => saved.n.body.append(c));
    saved.n.visit.style.cssText = saved.visit; if (saved.n.img) saved.n.img.style.cssText = saved.img;
    saved = null;
  };
  // 혼잡도 스위치를 켤 때 함께 들어갈 "늘 보이는 출처 한 줄"(+19px 예정)을 흉내 낸다
  const sourceLine = () => {
    const { crowd } = find(); if (!crowd || crowd.querySelector('[data-mock-source]')) return;
    const p = el('div', { fontFamily: F('IBMPlexSansKR_400Regular'), fontSize: '12px', lineHeight: '19px', color: C.muted, padding: '0 16px', marginTop: '-6px', paddingBottom: '6px' }, '서울시 실시간 인구 기준'); p.dataset.mockSource = '1';
    crowd.append(p);
  };

  const measure = () => {
    const R = e => { if (!e) return null; const r = e.getBoundingClientRect(); return { top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height), w: Math.round(r.width) }; };
    const n = find(), rowEl = document.querySelector('[data-testid=visit-check]'), bar = document.querySelector('[data-testid=public-place-actions]');
    const barR = R(bar), limit = barR && innerWidth < 680 ? barR.top : innerHeight, visit = R(rowEl || n.visit);
    const hours = R(n.info.children[2]), photo = R(n.img), detail = rowEl && rowEl.querySelector('button span span');
    const lines = [...n.info.children], fee = R(lines[lines.length - 2].firstElementChild);          // 관람료 첫 줄
    const bg = [...n.body.children].find(c => c.textContent.startsWith('어디에서 찍을까요?'));
    return { name: R(n.title.firstElementChild), photo, credit: R(document.querySelector('[data-testid=photo-credit]')), info: R(n.info), hours, background: R(bg), crowd: R(n.crowd), visit, bar: barR, limit,
      visitInFirstScreen: visit.bottom <= limit, visitCutPx: Math.max(0, Math.min(visit.h, visit.bottom - limit)), hoursInFirstScreen: hours.bottom <= limit, fee, feeInFirstScreen: fee.bottom <= limit,
      photoShare: photo ? Math.round(Math.max(0, Math.min(photo.bottom, limit) - photo.top) / photo.h * 100) : null,
      rowButton: R(rowEl && rowEl.querySelector('button')), rowDetailTruncated: detail ? detail.scrollWidth > detail.clientWidth + 1 : null,
      pageOverflowX: document.documentElement.scrollWidth > innerWidth, photoRatioKept: n.img && n.img.naturalWidth ? getComputedStyle(n.img).objectFit === 'contain' : null };
  };
  window.visitMock = { apply, undo, sourceLine, measure };
})();
