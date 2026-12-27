import { useState } from 'react';
import type { BrowseContext } from '@/browse-context';
import { errorMessage } from '@/hooks';
import { BROWSE_PAGE, fetchBrowse, type PublicBrowseCard, type PublicBrowseList } from '@/public-browse';

type More = { first: PublicBrowseList | null; items: PublicBrowseCard[]; pages: number; loading: boolean; error: string | null };
const none = (first: PublicBrowseList | null): More => ({ first, items: [], pages: 0, loading: false, error: null });

/**
 * 둘러보기 '더 보기': 첫 쪽(first) 뒤에 같은 순서의 다음 쪽을 이어 붙인다. 사진이 준비된 곳(photo_total)까지만.
 * 도시·구역·날짜가 바뀌면 first 가 새로 오므로 이어 받은 것은 저절로 비고, 늦게 온 이전 조건의 응답은 버린다.
 */
export function useBrowsePages(context: BrowseContext | null, first: PublicBrowseList | null) {
  const [state, setState] = useState<More>(() => none(first));
  const more = state.first === first ? state : none(first);
  const items = first ? [...first.items, ...more.items] : [];
  const photoTotal = first?.photo_total ?? 0, offset = (more.pages + 1) * BROWSE_PAGE;
  const next = Math.max(0, Math.min(BROWSE_PAGE, photoTotal - offset));
  /** 이어 받은 새 장소가 있으면 true. 실패하면 error 를 채우고 목록은 그대로 둔다 */
  const load = async (): Promise<boolean> => {
    if (!context || !first || more.loading || !next) return false;
    setState({ ...more, loading: true, error: null });
    try {
      const page = await fetchBrowse<PublicBrowseList>(context, false, offset);
      const known = new Set(items.map(item => item.place_id)), added = page.items.filter(item => !known.has(item.place_id));
      setState(now => now.first === first ? { ...more, items: [...more.items, ...added], pages: more.pages + 1, loading: false, error: null } : now);
      return added.length > 0;
    } catch (e) {
      setState(now => now.first === first ? { ...more, loading: false, error: errorMessage(e) } : now);
      return false;
    }
  };
  return { items, photoTotal, photoShown: items.filter(item => item.cover_photo).length, next, loading: more.loading, error: more.error, load };
}
