import { useCallback, useEffect, useLayoutEffect, useState } from "react";
import type { Api } from "../api/client";
import { ApiError, defaultApi, errorKey } from "../api/client";
import type { Block } from "../api/types";
import { BookmarkList } from "../bookmarks/BookmarkList";
import { SelectionBar } from "../bookmarks/SelectionBar";
import { useSelectionTarget } from "../bookmarks/useSelectionTarget";
import type { Bookmark } from "../bookmarks/bookmarks";
import { useBookmarks } from "../bookmarks/useBookmarks";
import { useT, type DictKey } from "../i18n";
import type { PdfEngine } from "../original/engine";
import { OriginalView } from "../original/OriginalView";
import { pdfjsEngine } from "../original/pdfjsEngine";
import { findReturnTarget, makeTrip, topBlock, type Entry, type Trip } from "../original/roundtrip";
import { ReaderView } from "../reader/ReaderView";
import { rangeLabel } from "../reader/labels";
import { SegmentPanel } from "../reader/SegmentPanel";
import { mergeSegments, slots } from "../reader/session";
import { useOpenDocument } from "../reader/useOpenDocument";
import { ReadingSettings } from "../settings/ReadingSettings";
import { SettingsControls } from "../settings/SettingsControls";
import { BookIcon } from "../ui/icons";
import { AuthScreen } from "./AuthScreen";
import { OpenScreen } from "./OpenScreen";

export type Screen = "open" | "reader" | "original";
const SCREENS: Screen[] = ["open", "reader", "original"];

// 화면 전환은 라우터 없이 메모리 상태로 한다(DEC-060). 원본 왕복 상태(trip)도 메모리에만 둔다(DEC-065).
export function AppShell({ api, pdf = pdfjsEngine }: { api?: Api; pdf?: PdfEngine } = {}) {
  const t = useT();
  const [screen, setScreen] = useState<Screen>("open");
  // 알림 문구는 상태에서 매번 계산한다: 언어를 바꾸면 알림도 선택 언어로 바뀐다
  const [source, setSource] = useState<"none" | "screen" | "session" | "bookmark" | "auth">("none");
  const client = api ?? defaultApi;
  const { session, open, requestMore } = useOpenDocument(client);
  // T25(DEC-155): 비밀번호 화면. 확인 전("unknown")과 인증 불필요("ok")는 지금 화면 그대로 보인다(비밀번호 미설정 = 1차와 같음).
  const [auth, setAuth] = useState<"unknown" | "required" | "ok">(client.getSession ? "unknown" : "ok");
  const [authError, setAuthError] = useState<string | null>(null); // 비밀번호 화면의 글자 안내(auth_failed·auth_required·network 등)
  const [readPage, setReadPage] = useState(1); // 읽은 위치: 뷰포트 상단 블록의 쪽
  const [scrollTo, setScrollTo] = useState<number | null>(null); // 구간 이동 뒤 스크롤할 쪽
  const documentId = session.document?.documentId ?? null;
  const bookmarks = useBookmarks(documentId);
  const [bmNote, setBmNote] = useState<{ kind: "added" | "removed" | "moved"; page: number } | null>(null);
  const [moved, setMoved] = useState<{ page: number } | null>(null); // 북마크 이동이 끝남(알림용)
  const [jump, setJump] = useState<{ blockId: string; page: number } | null>(null); // 북마크 이동 뒤 스크롤할 블록
  const [bmWaiting, setBmWaiting] = useState(false); // 북마크 선택으로 미준비 구간을 요청 중(목록 안 대기 표시, DEC-080)
  const [panelOpen, setPanelOpen] = useState(false); // 읽기 설정 패널이 열리면 선택 막대를 숨긴다(DEC-098)
  const { target: selTarget, clear: clearSelection } = useSelectionTarget(screen === "reader");
  const [trip, setTrip] = useState<Trip | null>(null); // 원본으로 나가기 전 읽던 블록·원본 쪽

  const go = (s: Screen) => {
    setScreen(s);
    setSource("screen");
  };
  // 한 열 읽기에서 원본으로: 읽던 블록과 진입 쪽을 기억한다. 구간·세션 상태는 그대로 둔다(서버 요청 없음).
  const openOriginal = (entry: Entry) => {
    setTrip(makeTrip(entry, document));
    go("original");
  };
  const navTo = (s: Screen) => {
    if (s === "original" && !trip) {
      const top = screen === "reader" ? topBlock(document) : null; // 메뉴로 들어가면 뷰포트 상단 블록의 쪽을 연다
      openOriginal(top ? { page: top.page, blockId: top.blockId } : { page: 1, blockId: null });
    } else go(s);
  };

  // 시작 때 한 번 `GET /api/session`. 실패(네트워크·구버전 서버)는 제한 없음으로 보고, 이후 401이 오면 그때 비밀번호 화면으로 간다.
  useEffect(() => {
    if (!client.getSession) return;
    let alive = true;
    client.getSession().then(
      (s) => {
        if (!alive) return;
        if (s.authRequired && !s.authenticated) {
          setAuth("required");
          setSource("auth");
        } else setAuth("ok");
      },
      () => alive && setAuth("ok"),
    );
    return () => {
      alive = false;
    };
  }, [client]);

  // 어떤 요청이든 auth_required(쿠키 만료·삭제)면 비밀번호 화면으로 돌아간다. 읽던 세션 상태는 메모리에 그대로 둔다.
  const authLost = session.errorCode === "auth_required" || (session.more?.state === "failed" && session.more.errorCode === "auth_required");
  const authLostKey = authLost ? `${session.phase}-${session.more?.start ?? 0}-${session.more?.state ?? ""}` : "";
  useEffect(() => {
    if (!authLostKey) return;
    setAuth("required");
    setAuthError("auth_required");
    setSource("auth");
  }, [authLostKey]);

  const login = async (password: string) => {
    if (!client.login) return;
    try {
      await client.login(password);
      setAuth("ok");
      setAuthError(null);
      setSource("screen"); // 돌아간 화면 이름을 알린다
    } catch (e) {
      setAuthError(e instanceof ApiError ? e.code : "network");
      setSource("auth");
    }
  };

  useEffect(() => {
    if (session.phase === "idle") return;
    setSource("session");
    if (session.phase === "ready") setScreen("reader"); // 읽기 화면은 첫 구간이 준비된 뒤에만 연다
  }, [session.phase]);

  const moreKey = session.more ? `${session.more.start}-${session.more.state}` : "";
  useEffect(() => {
    if (moreKey) setSource("session"); // 구간 요청의 준비 중·완료·실패도 알린다
  }, [moreKey]);

  // 이동 완료 알림은 구간 요청 알림(위 effect)보다 뒤에 선언해 같은 커밋에서 나중에 실행되게 한다
  useEffect(() => {
    if (!moved) return;
    setBmNote({ kind: "moved", page: moved.page });
    setSource("bookmark");
  }, [moved]);

  useEffect(() => {
    setReadPage(1);
    setScrollTo(null);
    setJump(null);
  }, [session.file]);

  // 읽은 위치 갱신: 읽기 화면이 보일 때 스크롤마다(프레임당 한 번) 상단 블록의 쪽을 읽는다
  const segCount = session.segments.length;
  useEffect(() => {
    if (screen !== "reader" || segCount === 0) return;
    let raf = 0;
    const update = () => {
      raf = 0;
      const top = topBlock(document);
      if (top) setReadPage(top.page);
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [screen, segCount]);

  // 구간 이동 뒤: 해당 구간 첫 쪽으로 스크롤
  useLayoutEffect(() => {
    if (scrollTo == null || screen !== "reader") return;
    const el = document.querySelector<HTMLElement>(`[data-testid="reader-body"] section.page[data-page="${scrollTo}"]`);
    if (!el) return;
    el.scrollIntoView({ block: "start" });
    setScrollTo(null);
  }, [scrollTo, segCount, screen]);

  // 구간 이동 뒤 같은 방식으로: 북마크 블록(없으면 그 쪽 구분)으로 스크롤한다(DEC-074)
  useLayoutEffect(() => {
    if (!jump || screen !== "reader") return;
    const body = document.querySelector('[data-testid="reader-body"]');
    const el =
      Array.from(body?.querySelectorAll<HTMLElement>("[data-block-id]") ?? []).find((e) => e.dataset.blockId === jump.blockId) ??
      body?.querySelector<HTMLElement>(`section.page[data-page="${jump.page}"]`);
    if (!el) return;
    el.scrollIntoView({ block: "start" });
    setMoved({ page: jump.page });
    setJump(null);
  }, [jump, segCount, screen]);

  const onRequest = useCallback(
    async (start: number, end: number, scroll: boolean): Promise<boolean> => {
      if (!session.document) return false;
      const ok = await requestMore(session.document.documentId, start, end);
      if (ok && scroll) setScrollTo(start);
      return ok;
    },
    [requestMore, session.document],
  );

  const note = (kind: "added" | "removed" | "moved", page: number) => {
    setBmNote({ kind, page });
    setSource("bookmark");
  };
  const onToggleBookmark = (b: Pick<Block, "blockId" | "page" | "text">) => {
    if (bookmarks.items.some((x) => x.blockId === b.blockId)) {
      bookmarks.remove(b.blockId);
      note("removed", b.page);
    } else {
      bookmarks.add({ page: b.page, blockId: b.blockId, text: b.text });
      note("added", b.page);
    }
  };
  // 북마크 선택: 준비된 구간이면 요청 없이 이동, 아니면 그 쪽의 5쪽 구간 칸 하나만 요청한 뒤 이동(DEC-074)
  const onSelectBookmark = async (b: Bookmark) => {
    if (!session.document) return;
    const ready = session.segments.some((g) => g.startPage <= b.page && b.page <= g.endPage);
    if (!ready) {
      const slot = slots(session.document.totalPages).find((r) => r.start <= b.page && b.page <= r.end);
      if (!slot) return;
      setBmWaiting(true); // 목록 안 대기 표시용 출처 구분(DEC-080)
      let ok = false;
      try {
        ok = await onRequest(slot.start, slot.end, false);
      } finally {
        setBmWaiting(false);
      }
      if (!ok) return;
    }
    setJump({ blockId: b.blockId, page: b.page });
  };

  useEffect(() => setTrip(null), [session.file]); // 새 문서를 열면 이전 문서의 복귀 지점은 버린다
  useLayoutEffect(() => {
    if (screen === "original") window.scrollTo(0, 0);
  }, [screen]);
  // 읽기 화면으로 돌아오면(버튼·메뉴 모두) 기억한 블록으로 스크롤하고 복귀 지점을 비운다
  useLayoutEffect(() => {
    if (screen !== "reader" || !trip) return;
    const el = findReturnTarget(document, trip);
    if (!el) return;
    el.scrollIntoView({ block: "start" });
    setTrip(null);
  }, [screen, trip]);

  const seg = session.segment;
  const total = session.document?.totalPages;
  const preparingEnd = total ? Math.min(5, total) : 5;
  const locked = auth === "required";
  let announce = "";
  if (locked) announce = authError ? t(errorKey(authError)) : t("auth.required");
  else if (source === "bookmark" && bmNote) announce = t(`bookmark.${bmNote.kind}` as DictKey, { page: String(bmNote.page) });
  else if (source === "screen") announce = t("announce.screen", { name: t(`screen.${screen}` as DictKey) });
  else if (source === "session") {
    if (session.phase === "uploading") announce = t("open.uploading");
    else if (session.phase === "preparing") announce = t("segment.preparing", { range: rangeLabel(t, 1, preparingEnd) });
    else if (session.phase === "ready" && seg) {
      const m = session.more;
      const mr = m ? rangeLabel(t, m.start, m.end) : "";
      if (m?.state === "loading") announce = t("segment.preparing", { range: mr });
      else if (m?.state === "failed") announce = t("segment.failedMore", { range: mr });
      else if (m?.state === "done") announce = t("segment.done", { range: mr });
      else announce = t("segment.done", { range: rangeLabel(t, seg.startPage, seg.endPage) });
    }
    else if (session.phase === "failed" && session.errorCode)
      announce = `${t("segment.failed", { range: rangeLabel(t, 1, preparingEnd) })} ${t(errorKey(session.errorCode))}`;
  }

  return (
    <div className="app" data-testid="app-root">
      <header className="app-header">
        <div className="app-top">
          <h1>
            <BookIcon />
            {t("app.name")}
          </h1>
          <SettingsControls />
        </div>
        {!locked && (
          <nav aria-label={t("nav.aria")} className="nav">
            {SCREENS.map((s) => (
              // 세그먼트 칸 전용 짧은 라벨(영어 한 줄 표시). 접근성 이름 = 보이는 라벨(WCAG 2.5.3). 화면 제목·알림은 screen.* 그대로.
              <button key={s} type="button" data-screen={s} aria-current={screen === s ? "page" : undefined} onClick={() => navTo(s)}>
                {t(`nav.label.${s}` as DictKey)}
              </button>
            ))}
          </nav>
        )}
      </header>
      {locked && (
        <main data-testid="screen-auth">
          <h2>{t("auth.title")}</h2>
          <AuthScreen onSubmit={login} errorCode={authError} />
        </main>
      )}
      <main data-testid={`screen-${screen}`} hidden={locked}>
        <h2>{t(`screen.${screen}`)}</h2>
        {screen === "open" && <OpenScreen session={session} onPick={open} />}
        {(screen === "reader" || (screen === "original" && trip && session.phase === "ready")) && (
          <div hidden={screen !== "reader"} data-testid="reader-pane">
            {session.phase === "ready" && seg && session.document ? (
              <>
                <p data-testid="doc-info" className="doc-head">
                  <BookIcon />
                  <span data-testid="doc-name">{session.document.fileName}</span> · <span data-testid="total-pages">{t("open.total", { n: String(session.document.totalPages) })}</span>
                </p>
                <ReaderView
                  segment={mergeSegments(session.segments)}
                  onOpenOriginal={openOriginal}
                  bookmarked={new Set(bookmarks.items.map((x) => x.blockId))}
                  onToggleBookmark={onToggleBookmark}
                />
                <SegmentPanel session={session} readPage={readPage} onRequest={onRequest} />
                <BookmarkList
                  items={bookmarks.items}
                  saveFailed={bookmarks.saveFailed}
                  busy={session.more?.state === "loading"}
                  waiting={bmWaiting && session.more?.state === "loading"}
                  waitRange={session.more ? rangeLabel(t, session.more.start, session.more.end) : ""}
                  onSelect={onSelectBookmark}
                  onRemove={(b) => {
                    bookmarks.remove(b.blockId);
                    note("removed", b.page);
                  }}
                />
                <ReadingSettings onOpenChange={setPanelOpen} />
              </>
            ) : (
              <p data-testid="reader-empty">{t("reader.empty")}</p>
            )}
          </div>
        )}
        {screen === "original" && (
          <OriginalView file={session.document ? session.file : null} page={trip?.page ?? 1} total={session.document?.totalPages ?? 0} engine={pdf} onBack={() => go("reader")} />
        )}
      </main>
      {screen === "reader" && !locked && (
        <SelectionBar
          target={selTarget}
          marked={!!selTarget?.blockId && bookmarks.items.some((x) => x.blockId === selTarget.blockId)}
          hidden={panelOpen}
          onToggle={() => {
            if (!selTarget?.blockId) return;
            onToggleBookmark({ blockId: selTarget.blockId, page: selTarget.page, text: selTarget.text }); // selectionchange 시점에 저장한 대상(다시 읽지 않음)
            clearSelection();
          }}
        />
      )}
      {/* 상태 문구는 색이 아니라 글자로, 선택 언어로 보조기기에 알린다 */}
      <div role="status" aria-live="polite" aria-label={t("status.aria")} data-testid="live-region" className="live">
        {announce}
      </div>
    </div>
  );
}
