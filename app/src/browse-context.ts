import type { Href } from 'expo-router';
import { ALL_AREAS } from './recommendation-regions';
import { clearIntendedRoute, peekIntendedRoute, rememberIntendedRoute } from './state/auth-session';

const AREA_IDS = { seoul: 'seoul-jongno', busan: 'busan-haeundae', gangneung: 'gangneung-gyeongpo', jeju: 'jeju-city' } as const;
export type BrowseCity = keyof typeof AREA_IDS;
/** area 는 도시의 기본 구역이 아닌 구역을 골랐을 때만 있다. 그래서 기본 구역의 주소는 전과 같다(?city=&date=) */
export type BrowseContext = { city: BrowseCity; date: string; area?: string; place?: string };
export const browseArea = (city: BrowseCity) => ALL_AREAS.find(area => area.id === AREA_IDS[city])!;
/** 사진이 준비된 곳이 10곳이 안 되는 구역은 고르는 칩에서 뺀다 (2026-12-27 요청자 결정, 그날 자료로 주문진 0 · 애월 2 · 서귀포 0 · 성산 0).
 *  서버의 api/public_place_info.AREAS 와 같아야 한다: tests/test_browse_areas.py 가 맞춰 본다 */
const NOT_ENOUGH_PHOTOS = new Set(['gangneung-jumunjin', 'jeju-aewol', 'jeju-seogwipo', 'jeju-seongsan']);
/** 둘러보기에서 고를 수 있는 구역. 첫 구역이 도시의 기본 구역이다 */
export const browseAreas = (city: BrowseCity) => ALL_AREAS.filter(area => area.id.startsWith(`${city}-`) && !NOT_ENOUGH_PHOTOS.has(area.id));
/** 주소에 담을 구역 값: 이 도시에서 고를 수 있는 구역이면 그 id, 기본 구역이거나 모르는 값이면 없음 */
export const areaParam = (city: BrowseCity, id: unknown) =>
  id !== AREA_IDS[city] && browseAreas(city).some(area => area.id === id) ? id as string : undefined;
export function browseDate(value: unknown, fallback: string): string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return fallback;
  const parsed = new Date(value + 'T12:00:00Z');
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value ? value : fallback;
}
export function browseContext(params: Record<string, unknown>, fallback: string): BrowseContext | null {
  if (typeof params.city !== 'string' || !Object.hasOwn(AREA_IDS, params.city)) return null;
  const place = typeof params.place === 'string' && /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(params.place) ? params.place : undefined;
  const city = params.city as BrowseCity, area = areaParam(city, params.area);
  return { city, date: browseDate(params.date, fallback), ...(area ? { area } : {}), ...(place ? { place } : {}) };
}
export function browseHref(context: BrowseContext, detail = true): Href {
  return { pathname: detail && context.place ? '/browse/[id]' : '/browse',
    params: { city: context.city, date: context.date, ...(context.area ? { area: context.area } : {}), ...(detail && context.place ? { id: context.place } : {}) } } as Href;
}
export const browseHomeHref = (c: BrowseContext) => `/home?city=${c.city}&date=${c.date}${c.area ? `&area=${c.area}` : ''}${c.place ? `&place=${encodeURIComponent(c.place)}` : ''}`;

// Only public navigation choices; no profile or consent. Tab-local, expires after two hours.
const KEY = 'photospot.browse.customization';
let pending: { context: BrowseContext; at: number } | null = null;
export function beginBrowseCustomization(context: BrowseContext) {
  pending = { context, at: Date.now() };
  try { sessionStorage.setItem(KEY, JSON.stringify(pending)); } catch { /* memory only */ }
  rememberIntendedRoute(browseHomeHref(context));
}
export function pendingBrowse(): BrowseContext | null {
  let value = pending;
  try { if (!value) value = JSON.parse(sessionStorage.getItem(KEY) ?? 'null'); } catch { /* memory only */ }
  if (!value || !Number.isFinite(value.at) || Date.now() - value.at > 2 * 60 * 60 * 1000 || value.at > Date.now()) return null;
  if (!value.context || typeof value.context !== 'object') return null;
  const context = browseContext(value.context, '');
  return context?.date ? context : null;
}
export function clearBrowseCustomization(cancel = false) {
  const context = pendingBrowse();
  if (cancel && context && peekIntendedRoute() === browseHomeHref(context)) clearIntendedRoute();
  pending = null;
  try { sessionStorage.removeItem(KEY); } catch { /* memory only */ }
}
