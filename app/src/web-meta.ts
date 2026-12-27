import { PUBLIC_WEB_URL } from './share';
import { browseContext, browseDate } from './browse-context';

/** Search engines get city-specific canonical URLs; shares retain the chosen area and visit date. */
export function buildPublicUrls(pathname: string, params: { city?: unknown; date?: unknown; area?: unknown }) {
  const url = new URL(pathname, PUBLIC_WEB_URL);
  const context = pathname === '/browse' || pathname.startsWith('/browse/') ? browseContext({ city: params.city, area: params.area }, '') : null;
  if (context) url.searchParams.set('city', context.city);
  const canonical = url.href;
  if (context?.area) url.searchParams.set('area', context.area);
  const date = browseDate(params.date, '');
  if (context && date) url.searchParams.set('date', date);
  return { canonical, share: url.href };
}
