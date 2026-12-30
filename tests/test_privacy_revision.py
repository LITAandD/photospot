"""처리방침 1.1 개정(2027-01-11 시행): 요청자가 정한 문단이 그 문장 그대로, 맞는 항에 들어가 있고 공지가 있다."""
import re
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = (ROOT / 'app/public/policies/privacy.html').read_text(encoding='utf-8')
DRAFT = (ROOT / 'deploy/photo-owner/privacy-addendum-draft.md').read_text(encoding='utf-8')
MARK = '(2027-01-11 시행)'
OWNER_PAGE = 'href="/policies/owner-photos.html">우리 공간을 소개합니다</a>'


def words(html):
    """태그와 마크다운 굵은 글씨를 걷어 낸 문장"""
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>|\*\*', '', html))).strip()


def section(number):
    return re.search(rf'<h2[^>]*>{number}\. .*?(?=<h2|<footer>)', POLICY, re.S).group()


def draft(number):
    return re.search(rf'### {number}항에 추가.*?(?=\n##)', DRAFT, re.S).group()


def test_paragraphs_are_word_for_word_in_their_own_sections():
    for number in (1, 2, 6, 7):
        quote = words(re.search(r'^> (.+)$', draft(number), re.M).group(1))
        assert len(quote) > 60 and f'{quote} {MARK}' in words(section(number)), number
    assert OWNER_PAGE in section(7)


def test_retention_rows_are_one_marked_group_so_they_do_not_read_as_rules_for_everyone():
    rows = re.findall(r'^\| (.+?) \| (.+?) \|$', draft(3), re.M)[1:]
    assert len(rows) == 5
    table = section(3)
    group = table.index('<tr><th colspan="2">지점 운영자 제출 사진 ')
    assert words(table[group:].split('</tr>')[0]) == f'지점 운영자 제출 사진 {MARK}'
    assert ''.join(f'<tr><td>{a}</td><td>{b}</td></tr>' for a, b in rows) in table[group:].replace('\n', '')
    assert table[group:].count('<tr>') == 6, '일반 이용자의 보유 기간이 이 묶음 아래에 섞이지 않는다'


def test_processor_rows_match_the_decision():
    neon, mail = [[cell.strip() for cell in line.strip('| ').split(' | ')] for line in re.findall(r'^\|---.*\n(\|.+\|)$', draft(5), re.M)]
    rows = [re.findall(r'<td>(.*?)</td>', row) for row in re.findall(r'<tr>(.*?)</tr>', section(5))]
    ours = next(row for row in rows if row and row[0].startswith('Neon Inc.'))
    for added, cell in zip(neon, ours[2:5], strict=True):
        assert words(cell.split('<div>', 1)[1]) == f'{added} {MARK}'
    assert [mail[0] + ' ' + MARK, *mail[1:]] in [[words(cell) for cell in row] for row in rows]


def test_contact_references_point_to_the_section_with_the_contact():
    assert '12항' not in POLICY and POLICY.count('11항의 연락처') == 2
    assert 'info@litaandd.com' in section(11)


def test_notice_history_and_links():
    top = POLICY[POLICY.index('<h1>'):POLICY.index('<nav>')]
    for text in ('개정 공지', '2027년 1월 11일', '지점 운영자 제출 사진의 수집 항목·목적·보유 기간·위탁·국외 이전·파기·권리 행사 방법을 추가합니다(1·2·3·5·6·7항).', '일반 이용자의 개인정보 처리는 달라지지 않습니다'):
        assert text in words(top)
    assert '웹 사용자 촬영 예시 안내 보완: 2026-11-24 · 기존 제출 동의 버전과 허락 범위 유지 · 버전 1.1 시행일: 2027-01-11' in words(top)
    history = section(13)
    assert '버전 1.0' in history and '버전 1.1 — 시행일 2027-01-11: 지점 운영자 제출 사진 추가' in history
    for start, end in (('<nav>', '</nav>'), ('<footer>', '</footer>')):
        assert OWNER_PAGE in POLICY.split(start, 1)[1].split(end, 1)[0]
    assert (ROOT / 'app/public/policies/owner-photos.html').is_file()
    # 시행일이 지나도 고칠 일이 없도록 '예정'·'다음 개정' 같은 표현을 쓰지 않는다
    assert not re.search('예정|다음 개정', words(POLICY))


def test_owner_intake_starts_with_revision_and_existing_requests_stay_open():
    build = (ROOT / 'scripts/build-web-preview.cjs').read_text(encoding='utf-8')
    assert "'visitor-photos', 'owner-photos'" in build
    raw = (ROOT / 'app/public/policies/owner-photos.html').read_text(encoding='utf-8')
    notice = raw.split('<section class="notice"', 1)[1].split('</section>', 1)[0]
    assert raw.index('<section class="notice"') < raw.index('mailto:')
    assert '지점 사진 신규 접수는 2027년 1월 11일부터' in words(notice)
    assert '<time datetime="2027-01-11">' in notice and '한국시간' in notice
    assert '기존 사진 문의와 삭제 요청은 언제든지' in notice
    assert 'mailto:info@litaandd.com' in notice
    for path in ('PHOTO_OWNER_SUBMISSION_FORM.md', 'photo-owner/README.md'):
        doc = (ROOT / 'deploy' / path).read_text(encoding='utf-8')
        assert '2027년 1월 11일' in doc and '접수 가능' not in doc
    visitor = (ROOT / 'app/public/policies/visitor-photos.html').read_text(encoding='utf-8')
    assert '2027년 1월 11일' not in visitor and '2027-01-11' not in visitor


def test_web_policies_have_no_editor_notes_or_unassigned_hosting_rows():
    for file in (ROOT / 'app/public/policies').glob('*.html'):
        raw = file.read_text(encoding='utf-8')
        assert '[TODO' not in raw, file.name
    assert '회원 서비스 호스팅' not in section(5)
    for page in ('terms', 'location-terms', 'privacy'):
        doc = (ROOT / f'app/public/policies/{page}.html').read_text(encoding='utf-8')
        assert 'LIT A&amp;D' in doc and 'mailto:info@litaandd.com' in doc
        assert 'tel:+82269531620' in doc
    assert 'Google Asia Pacific Pte. Ltd.' in section(5)
