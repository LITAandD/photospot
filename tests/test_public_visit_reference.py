"""Only fictitious reviewed guidance. No KTO request or catalog import."""
from datetime import date, timedelta
import json

import pytest

from api.public_visit_reference import supplement
from api.schemas import PublicPlaceDetail

DAY = date(2026, 12, 30)
PID = 'bd715b76-d3aa-4803-9049-49271427b219'
ROW = dict(place_id=PID, name='예시 시설', content_id='1234', reviewed=True, checked_at=DAY.isoformat(),
           address='예시역 1번 출구', opening='평일 10시<br/>주말 11시', closure='수요일', admission='전시별 확인',
           description='검사용 소개입니다.\n◎ 광고')


@pytest.fixture
def detail():
    return PublicPlaceDetail(place_id=PID, name=ROW['name'], place_group='travel', address=None,
                             distance_m=20, cover_photo=None, hours=None, facts=[],
                             browse_origin=dict(city='seoul', label='테스트', lat=37, lng=127))


@pytest.fixture
def save(tmp_path, monkeypatch):
    path = tmp_path / 'test.json'
    monkeypatch.setenv('PHOTOSPOT_APPROVED_VISIT_FILE', str(path))

    def write(*entries, approved=True):
        path.write_text(json.dumps(dict(approved=approved, places=entries)), encoding='utf-8')
    return write


def test_load_only_when_configured_and_approved(monkeypatch, detail, save):
    assert supplement(detail, on=DAY) is detail
    save(ROW, approved=False)
    assert supplement(detail, on=DAY) is detail
    monkeypatch.delenv('PHOTOSPOT_APPROVED_VISIT_FILE')
    assert supplement(detail, on=DAY) is detail


@pytest.mark.parametrize('change', [
    {'name': '다른 지점'}, {'reviewed': False}, {'reviewed': 'true'}, {'content_id': 'invalid'},
    {'checked_at': (DAY - timedelta(days=31)).isoformat()}, {'checked_at': (DAY + timedelta(days=1)).isoformat()},
    {'description': '<i>markup</i>'}, {'source_url': 'https://example.test/'}, {'place_id': 'not-an-id'},
])
def test_skip_unverified_or_stale_rows(detail, save, change):
    save({**ROW, **change})
    assert supplement(detail, on=DAY) is detail


@pytest.mark.parametrize('change', [{'content_id': '300'}, {'place_id': 'cea89c49-5f50-4efd-85ef-8534e0d41343'}])
def test_ambiguous_pairing(detail, save, change):
    save(ROW, {**ROW, **change})
    assert supplement(detail, on=DAY) is detail


def test_reference_preserves_conditions_without_inventing_a_date(detail, save):
    save(ROW)
    result = supplement(detail, on=DAY + timedelta(days=30))
    assert detail.address is None and detail.intro is None
    assert result.address == ROW['address'] and result.visit_reference.address_supplied
    assert result.intro.excerpt == '검사용 소개입니다.'
    assert result.visit_reference.checked_at == result.intro.checked_at == DAY
    assert result.visit_reference.opening == '평일 10시\n주말 11시'
    assert result.visit_reference.admission == '전시별 확인'
    assert result.visit_reference.closure == '수요일'
    assert result.hours is None and not result.facts


@pytest.mark.parametrize('provider, stale, fallback', [
    ('official', False, False), ('official', True, False),
    ('openstreetmap', False, False), ('openstreetmap', True, True),
])
def test_protect_existing_info(detail, save, provider, stale, fallback):
    save(ROW)
    source = dict(source_label='기존 기관', source_url='https://example.test', checked_at=DAY)
    base = PublicPlaceDetail.model_validate({
        **detail.model_dump(), 'address': '기존 주소', 'intro': dict(excerpt='기존 소개', **source),
        'hours': dict(provider=provider, closed=True, summary='휴무', notes=[], weekly_hours=[], stale=stale,
                      address='', branch_name='', **source),
        'facts': [dict(kind='admission', label='요금', value='기존 요금', **source)],
    })
    result = supplement(base, on=DAY)
    assert result.address == '기존 주소' and result.intro == base.intro
    assert result.hours == base.hours and result.facts == base.facts
    if fallback:
        assert result.visit_reference.opening and not result.visit_reference.admission
    else:
        assert result.visit_reference is None
