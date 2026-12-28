/** Authenticated web sessions end on reload; preview profiles remain browser-local. */
import { PhotoSpotClient } from "@photospot/client";
import { createWebTokenStore } from "./web-token-store";
import { observableTokens } from './state/auth-session';

export const DEMO = process.env.EXPO_PUBLIC_DEMO === "1";
/** 일반 이용자에게 배포한 웹. 운영 사이트도 체험 빌드(DEMO)라서 DEMO 만으로는 구분되지 않는다: 배포 빌드(scripts/build-web-preview.cjs)는
 *  EXPO_PUBLIC_DEV_LOGIN=0, PC의 `npm run demo`(scripts/start-demo.cjs)는 1. 값이 없으면 배포한 웹으로 본다 */
export const PUBLIC_WEB = DEMO && process.env.EXPO_PUBLIC_DEV_LOGIN !== "1";
export const DEV_LOGIN = DEMO || (__DEV__ && process.env.EXPO_PUBLIC_DEV_LOGIN === "1");

export const tokenStore = observableTokens(createWebTokenStore(DEMO));

/** 체험 모드 코드·데이터는 DEMO일 때만 불러온다 (운영 번들에서는 분리된 청크로 남고 실행되지 않음).
 *  DEMO면 첫 요청이 청크 내려받기를 기다리지 않도록 모듈 로드 때 미리 받기 시작한다. 실패하면 다음 요청이 다시 시도한다 */
let demoModule: Promise<typeof import("./demo/fetch")> | null = null;
const loadDemo = () => {
  if (!demoModule) demoModule = import("./demo/fetch").catch((e: unknown) => { demoModule = null; throw e; });
  return demoModule;
};
if (DEMO) loadDemo().catch(() => undefined);
const demoFetch: typeof fetch = (input, init) => loadDemo().then((m) => m.demoFetch(input, init));

const signedOutListeners = new Set<() => void>();
export const onSignedOut = (fn: () => void) => { signedOutListeners.add(fn); return () => { signedOutListeners.delete(fn); }; };

export const apiBaseUrl = DEMO && typeof window !== "undefined" ? window.location.origin
    : process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export const api = new PhotoSpotClient({
  baseUrl: apiBaseUrl,
  tokens: tokenStore,
  onSignedOut: () => signedOutListeners.forEach((fn) => fn()),
  fetch: DEMO ? demoFetch : undefined,
});

export const today = () => new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
