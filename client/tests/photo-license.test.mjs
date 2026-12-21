import test from 'node:test';
import assert from 'node:assert/strict';
import { photoAllowsModifications } from '../dist/index.js';

test('ND photos cannot be cropped or overlaid even when the caller requests a square cover', () => {
  for (const photo of [
    {license: 'CC BY-ND 2.0 KR'},
    {license_url: 'https://creativecommons.org/licenses/by-nd/2.0/kr/'},
    {license: '공공누리 3유형'},
    {license: '내용 변경 불가'},
  ]) assert.equal(photoAllowsModifications(photo), false);
});

test('BY/SA images retain the existing composition guide; missing photos remain supported', () => {
  assert.equal(photoAllowsModifications({license: 'CC BY-SA 2.0 KR'}), true);
  assert.equal(photoAllowsModifications({license: 'CC BY 4.0'}), true);
  assert.equal(photoAllowsModifications(), true);
});


test('unknown versions and mixed-case ND never enable edits', () => {
  for (const photo of [
    {license_url: 'https://creativecommons.org/licenses/BY-ND/4.0/'},
    {license_url: 'https://creativecommons.org/licenses/by/9.9/'},
    {license: 'CC BY 9.9'},
    {license_url: 'https://creativecommons.org.evil.test/licenses/by/4.0/'},
  ]) assert.equal(photoAllowsModifications(photo), false);
});

test('owner submissions follow the recorded grant: edits only when the label does not say 변경 금지', () => {
  const url = 'https://photospot.litaandd.com/policies/owner-photos.html';
  assert.equal(photoAllowsModifications({license: '운영자 제공', license_url: url}), true);
  assert.equal(photoAllowsModifications({license: '운영자 제공 · 변경 금지', license_url: url}), false);
  assert.equal(photoAllowsModifications({license: '운영자 제공', license_url: 'https://photospot.litaandd.com.evil.test/policies/owner-photos.html'}), false);
});
