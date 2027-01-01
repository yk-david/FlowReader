import { useEffect, useMemo } from "react";
import { ApiError, isOffline, type Api } from "../api/client";

// DEC-431. Railway는 나가는 통신이 없으면 5~10분 뒤 서버를 재운다
export const PING_AFTER_MS = 4 * 60_000; // 마지막 서버 응답 뒤 이만큼 지나면 한 번 조회한다
export const PING_LIMIT_MS = 5 * 60_000; // 이보다 지났으면 이미 잠들었을 수 있어 보내지 않는다(깨우지 않는다, DEC-390)
export const READ_IDLE_MS = 10 * 60_000; // 마지막 읽기 조작 뒤 이만큼까지만

/** 이 페이지가 서버에서 받은 성공 응답 기록. */
export interface ServerContact {
  lastAt: number | null;
  /** 깨워 두기 조회가 실패함: 다음 사용자 요청이 성공할 때까지 멈춘다 */
  paused: boolean;
  /** 깨워 두기 조회의 응답을 기다리는 중. 화면을 오가도 이어지도록 effect가 아니라 여기에 둔다 */
  pinging: boolean;
  /** 이 페이지에서 업로드·구간 요청이 성공해 서버에 있는 것으로 아는 문서 */
  docs: Set<string>;
  listener: (() => void) | null;
  /** 인증이 필요한 문서 요청에 서버가 성공으로 답함: 시작 때 확인하지 못한 접근 권한이 확인된 것(T42, DEC-279) */
  onServed?: (() => void) | null;
}
const newContact = (): ServerContact => ({ lastAt: null, paused: false, pinging: false, docs: new Set(), listener: null });

/** 모든 api 호출의 성공 응답 시각을 남긴다. 요청·응답·오류는 그대로 지나간다. 없는 함수는 없는 채로 둔다. */
export function trackApi(api: Api, c: ServerContact): Api {
  const ok = (user: boolean, documentId?: string) => {
    c.lastAt = Date.now();
    if (user) c.paused = false;
    if (documentId) {
      c.docs.add(documentId);
      c.onServed?.();
    }
    c.listener?.();
  };
  const forgotten = (documentId: string, e: unknown): never => {
    if (e instanceof ApiError && e.code === "document_not_found") c.docs.delete(documentId);
    throw e;
  };
  const plain = <T,>(p: Promise<T>): Promise<T> =>
    p.then((r) => {
      ok(false);
      return r;
    });
  const out: Api = {
    uploadDocument: (file) =>
      api.uploadDocument(file).then((d) => {
        ok(true, d.documentId);
        return d;
      }),
    requestSegment: (id, start, end, cachedOnly) =>
      api.requestSegment(id, start, end, cachedOnly).then(
        (s) => {
          ok(true, id);
          return s;
        },
        (e: unknown) => forgotten(id, e),
      ),
  };
  if (api.prefetchSegment)
    out.prefetchSegment = (id, start, end, signal) =>
      api.prefetchSegment!(id, start, end, signal).then(
        (r) => {
          ok(false, r.status === "done" ? id : undefined);
          return r;
        },
        (e: unknown) => forgotten(id, e),
      );
  if (api.getSession) out.getSession = () => plain(api.getSession!());
  if (api.login) out.login = (password) => plain(api.login!(password));
  if (api.startWarmup) out.startWarmup = () => plain(api.startWarmup!());
  if (api.getWarmup) out.getWarmup = () => plain(api.getWarmup!());
  return out;
}

export function useTrackedApi(api: Api): { client: Api; contact: ServerContact } {
  return useMemo(() => {
    const contact = newContact();
    return { client: trackApi(api, contact), contact };
  }, [api]);
}

/**
 * T54(DEC-431): 읽는 동안만 서버를 깨워 둔다. 마지막 서버 응답 뒤 4분에 `GET /api/warmup`(상태 조회)을 한 번 보낸다.
 * `active` = 읽기 화면이고 문서가 준비됐으며 화면에 아직 없는 창이 남아 있음. 결과는 화면에 알리지 않는다.
 */
export function useKeepAwake({ client, contact, documentId, active }: { client: Pick<Api, "getWarmup">; contact: ServerContact; documentId: string | null; active: boolean }): void {
  useEffect(() => {
    if (!active || !documentId || !client.getWarmup) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let ended = false;
    let touchedAt = Date.now(); // 읽기 화면을 연 것도 사용자의 조작이다
    const plan = () => {
      clearTimeout(timer);
      if (ended || contact.pinging || contact.paused || contact.lastAt === null || !contact.docs.has(documentId)) return;
      if (document.visibilityState !== "visible" || isOffline()) return;
      const now = Date.now();
      const age = now - contact.lastAt;
      if (age > PING_LIMIT_MS) return;
      if (age < PING_AFTER_MS) {
        timer = setTimeout(plan, PING_AFTER_MS - age);
        return;
      }
      if (now - touchedAt > READ_IDLE_MS) return;
      contact.pinging = true;
      client.getWarmup!().then(
        () => {
          contact.pinging = false;
          contact.listener?.(); // 기다리는 동안 화면이 바뀌었으면 지금 화면의 plan이 이어받는다
        },
        () => {
          contact.pinging = false;
          contact.paused = true;
        },
      );
    };
    const onTouch = () => {
      const wasIdle = Date.now() - touchedAt > READ_IDLE_MS;
      touchedAt = Date.now();
      if (wasIdle) plan();
    };
    const onChange = () => plan();
    contact.listener = plan;
    plan();
    document.addEventListener("visibilitychange", onChange);
    window.addEventListener("online", onChange);
    window.addEventListener("scroll", onTouch, { passive: true });
    window.addEventListener("pointerdown", onTouch, { passive: true });
    window.addEventListener("keydown", onTouch);
    return () => {
      ended = true;
      clearTimeout(timer);
      contact.listener = null;
      document.removeEventListener("visibilitychange", onChange);
      window.removeEventListener("online", onChange);
      window.removeEventListener("scroll", onTouch);
      window.removeEventListener("pointerdown", onTouch);
      window.removeEventListener("keydown", onTouch);
    };
  }, [active, client, contact, documentId]);
}
