import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Api } from "../api/client";
import { ApiError, defaultApi, errorKey, isOffline, retryTransient, sleep } from "../api/client";
import type { Block } from "../api/types";
import { BookmarkList } from "../bookmarks/BookmarkList";
import { SelectionBar } from "../bookmarks/SelectionBar";
import { useSelectionTarget } from "../bookmarks/useSelectionTarget";
import type { Bookmark } from "../bookmarks/bookmarks";
import { useBookmarks } from "../bookmarks/useBookmarks";
import { useT, type DictKey } from "../i18n";
import { defaultLibrary, type Library, type LibraryEntry } from "../library/store";
import type { PdfEngine } from "../original/engine";
import { OriginalView } from "../original/OriginalView";
import { pdfjsEngine } from "../original/pdfjsEngine";
import { findReturnTarget, makeTrip, topBlock, type Entry, type Trip } from "../original/roundtrip";
import { ReaderDock, type SheetKind } from "../reader/ReaderDock";
import { ReaderView } from "../reader/ReaderView";
import { rangeLabel } from "../reader/labels";
import { SegmentChips, SegmentPanel } from "../reader/SegmentPanel";
import { gapRanges, mergeSegments, pendingSlots, slots, windowOf, windowState } from "../reader/session";
import { normalize, tooShort } from "../search/normalize";
import { findTarget, runSearch, type SearchHit } from "../search/search";
import { hitKey, SearchSheet, searchStatusText, type SearchState } from "../search/SearchSheet";
import { createTextLayerCache, pdfjsTextLayer, type TextLayerSource } from "../search/textLayer";
import { useKeepAwake, useTrackedApi } from "../reader/useKeepAwake";
import { useOpenDocument } from "../reader/useOpenDocument";
import { usePrefetch } from "../reader/usePrefetch";
import { ReadingSettings } from "../settings/ReadingSettings";
import { SettingsControls } from "../settings/SettingsControls";
import { BottomSheet } from "../ui/BottomSheet";
import { BackIcon, BookIcon, SearchIcon } from "../ui/icons";
import { KeepPlace, OfflineBanner, readinessKey } from "../ui/OfflineNotices";
import { useImmersiveChrome } from "../ui/useImmersiveChrome";
import { AuthScreen } from "./AuthScreen";
import { defaultServiceWorker, useOfflineSetup, useOnline } from "./offline";
import { OpenScreen } from "./OpenScreen";
import { useWarmup } from "./useWarmup";

export type Screen = "open" | "reader" | "original";
const SCREENS: Screen[] = ["open", "reader", "original"];
/** 시트를 연 독 칸(닫힌 뒤 초점 복귀, DR-03 §5). */
/** 독 시트 3종 + 상단 읽기 바의 검색 시트(T27). */
type AnySheet = SheetKind | "search";
const SHEET_OPENER: Record<AnySheet, string> = { segments: "dock-segments", bookmarks: "bookmark-toggle", settings: "reading-settings-toggle", search: "search-open" };
const SHEET_TESTID: Record<AnySheet, string> = { segments: "sheet-segments", bookmarks: "sheet-bookmarks", settings: "sheet-settings", search: "sheet-search" };
export const TOAST_MS = 2400; // 시각 토스트 표시 시간(DR-03 §5)
const TOAST_FADE_MS = 200; // 사라짐 전환 뒤 DOM에서 뺀다(T23)
/** 서버 파서 버전을 이만큼 기다린 뒤에는 저장 목록을 먼저 보인다(T42: 서버가 답하지 않아도 저장 문서를 막지 않음). */
export const LIBRARY_WAIT_MS = 3000;

/**
 * 접근 확인 상태. `offline`·`unverified`는 인증 성공이 아니다(DEC-279): 저장된 문서만 읽을 수 있고, 서버는 요청마다 따로 401을 준다.
 * `offline` = 확인이 네트워크 오류로 끝남, `unverified` = 그 밖의 이유로 확인하지 못함(구버전 서버 등) 또는 연결만 돌아옴.
 */
type Auth = "unknown" | "required" | "ok" | "offline" | "unverified";

/** 오프라인이라 보내지 않은 조작의 자리(DEC-416 (가): 화면에 하나). */
type Blocked = "file" | "panel" | "segments" | `library:${string}` | `gap:${number}` | `search:${string}` | `bookmarks:${string}`;

// 화면 전환은 라우터 없이 메모리 상태로 한다(DEC-060). 원본 왕복 상태(trip)도 메모리에만 둔다(DEC-065).
export function AppShell({ api, pdf = pdfjsEngine, library = defaultLibrary, textLayer = pdfjsTextLayer, serviceWorker = defaultServiceWorker }: { api?: Api; pdf?: PdfEngine; library?: Library; textLayer?: TextLayerSource; serviceWorker?: ServiceWorkerContainer } = {}) {
  const t = useT();
  const [screen, setScreen] = useState<Screen>("open");
  // 알림 문구는 상태에서 매번 계산한다: 언어를 바꾸면 알림도 선택 언어로 바뀐다
  const [source, setSource] = useState<"none" | "screen" | "session" | "bookmark" | "auth" | "library" | "search" | "offline" | "blocked" | "readiness">("none");
  const { client, contact } = useTrackedApi(api ?? defaultApi); // 성공 응답 시각을 남긴다(읽는 동안 깨워 두기, DEC-431)
  const { session, open, requestMore, openSaved, forgetSaved, saveFailed, assetSrcs } = useOpenDocument(client, library);
  // T26(DEC-158): 이 기기에 저장된 PDF 목록. null = 아직 읽지 않음(시작 때 파서 버전 무효화가 끝난 뒤 읽는다)
  const [libItems, setLibItems] = useState<LibraryEntry[] | null>(null);
  const [libReady, setLibReady] = useState(false);
  const [libChecked, setLibChecked] = useState(false);
  const serverParser = useRef<string | null>(null); // 시작 때 `/api/health`에서 받은 parserVersion
  // 목록이 비어 있으면 목록 카드를 그리지 않는다(문서 열기 첫 화면 높이 유지). 마지막 항목을 지운 직후에만 같은 자리에 "없음" 글자를 둔다
  const [libEmptied, setLibEmptied] = useState(false);
  const [libNote, setLibNote] = useState<{ kind: "deleted"; name: string } | { kind: "saveFailed" } | { kind: "failed" } | null>(null);
  // T25(DEC-155): 비밀번호 화면. 확인 전("unknown")과 인증 불필요("ok")는 지금 화면 그대로 보인다(비밀번호 미설정 = 1차와 같음).
  const [auth, setAuth] = useState<Auth>(client.getSession ? "unknown" : "ok");
  const [authError, setAuthError] = useState<string | null>(null); // 비밀번호 화면의 글자 안내(auth_failed·auth_required·network 등)
  const sessionCheck = useRef(0); // 진행 중인 세션 확인의 번호. 로그인에 성공하면 올려서 남은 확인·재시도를 버린다(T53)
  // T53(DEC-384): 서버 준비. 401이면 비밀번호 화면으로(오류 문구 없이 auth.required 안내만)
  const { state: warmState, start: startWarmup } = useWarmup(client, () => {
    setAuth("required");
    setSource("auth");
  });
  // T42(DEC-279·389): 오프라인 = 기기가 끊겼거나, 시작 때 서버에 끝내 닿지 못함. 오프라인 읽기 준비는 인증이 확인된 뒤에만 등록한다
  const online = useOnline();
  const offline = !online || auth === "offline";
  const setup = useOfflineSetup(serviceWorker, auth === "ok" ? "register" : auth === "offline" || auth === "unverified" ? "attach" : "none");
  const [blocked, setBlocked] = useState<Blocked | null>(null);
  useEffect(() => {
    if (online) setAuth((cur) => (cur === "offline" ? "unverified" : cur)); // 연결이 돌아온 것은 인증이 아니다. 세션을 자동으로 다시 묻지 않는다(DEC-384)
  }, [online]);
  useEffect(() => {
    contact.onServed = () => setAuth((cur) => (cur === "offline" || cur === "unverified" ? "ok" : cur));
    return () => {
      contact.onServed = null;
    };
  }, [contact]);
  const [readPage, setReadPage] = useState(1); // 읽은 위치: 뷰포트 상단 블록의 쪽
  const [scrollTo, setScrollTo] = useState<number | null>(null); // 구간 이동 뒤 스크롤할 쪽
  const documentId = session.document?.documentId ?? null;
  const bookmarks = useBookmarks(documentId);
  const [bmNote, setBmNote] = useState<{ kind: "added" | "removed" | "moved"; page: number } | null>(null);
  const [moved, setMoved] = useState<{ page: number } | null>(null); // 북마크 이동이 끝남(알림용)
  const [jump, setJump] = useState<{ blockId: string; page: number } | null>(null); // 북마크 이동 뒤 스크롤할 블록
  const [bmWaiting, setBmWaiting] = useState(false); // 북마크 선택으로 미준비 구간을 요청 중(목록 안 대기 표시, DEC-080)
  // 바텀시트(한 번에 하나). 시트가 열리면 선택 막대를 숨긴다(DEC-098의 패널 규칙을 세 시트로, T23 D-7)
  const [sheet, setSheet] = useState<AnySheet | null>(null);
  const opener = useRef<AnySheet | null>(null);
  // T27 본문 검색(DEC-149·159): 검색어·결과는 메모리에만(서버·로그로 보내지 않는다). 새 문서를 열면 비운다
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState<SearchState>({ status: "idle" });
  const [searchNote, setSearchNote] = useState<{ kind: "moved" | "notFound"; page: number } | null>(null);
  // 검색 결과 이동: 블록(정확 결과) 또는 그 쪽에서 찾을 검색어(미리보기). 미준비 창이면 준비가 끝난 뒤 이동한다
  const [searchJump, setSearchJump] = useState<{ blockId: string | null; page: number; query: string } | null>(null);
  const textCache = useRef(createTextLayerCache(textLayer));
  const searchRun = useRef(0);
  const { target: selTarget, clear: clearSelection } = useSelectionTarget(screen === "reader");
  const [trip, setTrip] = useState<Trip | null>(null); // 원본으로 나가기 전 읽던 블록·원본 쪽
  // 안 C 몰입형 크롬(DR-03 §5): 문서가 준비된 읽기 화면에서만. 잠금 = 시트 열림·선택 막대 활성(+ 훅 안의 키보드 초점·프로그램 스크롤)
  const readerReady = screen === "reader" && auth !== "required" && session.phase === "ready" && !!session.segment && !!session.document;
  const selectionActive = selTarget !== null && sheet === null;
  // T54(DEC-377·386·431): 바로 다음 한 구간 서버 미리 준비와 읽는 동안 깨워 두기. 화면에는 아무것도 보이지 않고 app-root 속성에만 상태를 싣는다
  const total = session.document?.totalPages;
  const prefetch = usePrefetch({
    api: client,
    enabled: readerReady && auth !== "offline", // 서버에 닿지 못해 오프라인으로 본 동안에도 보내지 않는다(T42 C14)
    keep: session.phase === "ready" && screen !== "open",
    file: session.file,
    documentId,
    total: total ?? 0,
    segments: session.segments,
    userBusy: session.more?.state === "loading",
    readPage,
  });
  useKeepAwake({ client, contact, documentId, active: readerReady && pendingSlots(session.segments, total ?? 0).length > 0 });
  const chrome = useImmersiveChrome({ enabled: readerReady, sheet: sheet !== null, selection: selectionActive, tapRoot: 'main[data-testid="screen-reader"]' });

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
  const openSheet = (k: AnySheet) => {
    opener.current = k;
    setSheet((cur) => (cur === k ? null : k)); // 같은 칸을 다시 누르면 닫힘
  };
  const closeSheet = () => setSheet(null);
  // 시트가 닫히면 연 독 칸으로 초점을 돌린다(스크롤 없음)
  useEffect(() => {
    if (sheet !== null || !opener.current) return;
    const id = SHEET_OPENER[opener.current];
    opener.current = null;
    document.querySelector<HTMLElement>(`[data-testid="${id}"]`)?.focus({ preventScroll: true });
  }, [sheet]);
  useEffect(() => {
    if (screen !== "reader") setSheet(null);
  }, [screen]);
  // 변환 불가 안내는 화면·문서를 바꾸거나 그 시트를 닫으면 사라진다. 연결이 돌아온 것만으로는 지우지 않는다(DEC-416 (가))
  useEffect(() => setBlocked(null), [screen, session.file]);
  useEffect(() => {
    setBlocked((cur) => (cur && /^(segments|search|bookmarks)/.test(cur) && !cur.startsWith(sheet ?? "-") ? null : cur));
  }, [sheet]);
  // 오프라인이 되면 한 번 알린다. 읽는 중에는 토스트로도 보인다(DEC-416 (다))
  useEffect(() => {
    if (offline) setSource("offline");
  }, [offline]);
  // 준비 상태는 카드가 있는 문서 열기 화면에서 바뀔 때만 알린다. 처음 나타난 상태와 파일을 여는 중의 알림은 건드리지 않는다
  const readiness = setup.state;
  const lastReadiness = useRef(readiness);
  useEffect(() => {
    const before = lastReadiness.current;
    lastReadiness.current = readiness;
    if (before && readiness && before !== readiness && screen === "open" && session.phase !== "uploading" && session.phase !== "preparing") setSource("readiness");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readiness]);
  // 준비한 파일이 그 사이 지워졌는지: 문서 열기로 올 때, 연결이 바뀔 때 다시 본다
  const refreshSetup = setup.refresh;
  useEffect(() => {
    if (screen === "open") refreshSetup();
  }, [screen, offline, refreshSetup]);

  // 시작 때 한 번 `GET /api/session`(일시 오류는 조용히 다시 시도, T53 DEC-384). 끝내 실패하면 인증 성공으로 보지 않고 저장 문서 읽기만 연 채(네트워크 오류면 오프라인 표시, DEC-279), 이후 401이 오면 그때 비밀번호 화면으로 간다.
  // 인증됨·인증 불필요가 확인된 직후에만 서버 준비를 한 번 시작한다. 세션 확인이 실패하면 시작하지 않는다.
  useEffect(() => {
    if (!client.getSession) return;
    const id = ++sessionCheck.current;
    const stale = () => id !== sessionCheck.current;
    retryTransient(() => client.getSession!(), stale).then(
      (s) => {
        if (stale()) return;
        if (s.authRequired && !s.authenticated) {
          setAuth("required");
          setSource("auth");
        } else {
          setAuth("ok");
          startWarmup();
        }
      },
      (e: unknown) => {
        if (stale()) return;
        const unreachable = isOffline() || (e instanceof ApiError && e.code === "network");
        setAuth((cur) => (cur === "required" ? cur : unreachable ? "offline" : "unverified")); // 재시도하는 동안 다른 요청의 401로 뜬 비밀번호 화면은 닫지 않는다
        if (isOffline()) startWarmup(); // 요청 없이 상태만 offline으로 둔다
      },
    );
    return () => {
      sessionCheck.current++;
    };
  }, [client, startWarmup]);

  // T26(DEC-158 (5)): 시작 때 한 번 서버 parserVersion과 다른 저장 구간·그림을 지운다(PDF·북마크는 남김). 실패해도 목록은 보인다.
  useEffect(() => {
    if (!library.enabled) return;
    let alive = true;
    void (async () => {
      const checked = library.parserVersion().then(async (v) => {
        if (!v) return;
        serverParser.current = v;
        await library.store.invalidate(v);
      });
      await Promise.race([checked, sleep(LIBRARY_WAIT_MS)]);
      if (alive) setLibReady(true);
      await checked;
      if (alive) setLibChecked(true); // 늦게 끝났으면 목록을 다시 읽는다
    })();
    return () => {
      alive = false;
    };
  }, [library]);
  const reloadLibrary = useCallback(async () => {
    const r = await library.store.list();
    setLibItems(r.ok ? r.value : []);
  }, [library]);
  // 문서 열기 화면이 보일 때마다 목록을 다시 읽는다(읽는 동안 저장된 구간이 "준비" 글자에 반영된다)
  useEffect(() => {
    if (library.enabled && libReady && screen === "open") void reloadLibrary();
  }, [library, libReady, libChecked, screen, reloadLibrary, session.phase]);
  useEffect(() => {
    if (screen !== "open") setLibEmptied(false);
  }, [screen]);
  // 저장 실패 안내는 문서마다 1회(글자 + 상태 알림)
  useEffect(() => {
    if (!saveFailed) return;
    setLibNote({ kind: "saveFailed" });
    setSource("library");
  }, [saveFailed]);
  const block = (at: Blocked) => {
    setBlocked(at);
    setSource("blocked");
  };
  /** 오프라인이면 보내지 않고 누른 자리에 이유를 보인다(DEC-389). 보내도 되면 앞의 안내를 지운다. */
  const canSend = (at: Blocked): boolean => {
    if (isOffline()) {
      block(at);
      return false;
    }
    setBlocked(null);
    return true;
  };
  const isHeld = (page: number) => session.segments.some((g) => g.startPage <= page && page <= g.endPage);
  const onPickFile = (file: File) => {
    if (canSend("file")) void open(file); // 선택 창을 연 사이 끊겼으면 보내지 않는다(DEC-414)
  };
  const onOpenSaved = async (e: LibraryEntry) => {
    if (e.ready.length === 0 && !canSend(`library:${e.documentId}`)) return; // 저장된 구간이 없으면 다시 올려 변환해야 한다
    const r = await openSaved(e.documentId, serverParser.current);
    if (r === "restored") {
      setScreen("reader"); // 이미 읽기 상태(phase ready)였어도 화면을 바꾼다
      setSource("session");
    } else if (r === "missing") {
      setLibNote({ kind: "failed" });
      setSource("library");
      void reloadLibrary();
    }
  };
  const onDeleteSaved = async (e: LibraryEntry) => {
    const r = await library.store.remove(e.documentId);
    if (r.ok) {
      forgetSaved(e.documentId);
      setLibNote({ kind: "deleted", name: e.fileName });
      setLibEmptied(true);
    } else setLibNote({ kind: "failed" });
    setSource("library");
    void reloadLibrary();
  };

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
      sessionCheck.current++;
      startWarmup();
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
  // 검색 이동 알림도 구간 요청 알림보다 뒤(같은 커밋에서 나중에 실행)
  useEffect(() => {
    if (searchNote) setSource("search");
  }, [searchNote]);

  useEffect(() => {
    setReadPage(1);
    setScrollTo(null);
    setJump(null);
    searchRun.current++;
    setQuery("");
    setSearch({ status: "idle" });
    setSearchJump(null);
    setSearchNote(null);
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
    chrome.markProgramScroll(); // 구간 이동: 착지 뒤 300ms 숨김 잠금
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
    chrome.markProgramScroll(); // 북마크 이동
    el.scrollIntoView({ block: "start" });
    // 이동 알림을 스크롤과 같은 커밋에 넣는다(T23: 시트 닫힘·초점 복귀로 한 프레임 늦어지지 않게). 구간 요청 알림보다 뒤에 오도록 아래 moved effect도 그대로 둔다
    setBmNote({ kind: "moved", page: jump.page });
    setSource("bookmark");
    setMoved({ page: jump.page });
    setJump(null);
  }, [jump, segCount, screen]);

  // 검색 결과 이동(DEC-159 (5)): 블록이 있으면 그 블록, 미리보기면 그 쪽에서 같은 정규화로 처음 일치하는 블록,
  // 못 찾으면 그 쪽 구분(없으면 그 창의 첫 쪽 구분)으로 이동하고 안내한다. 창이 아직 준비 안 됐으면 기다린다(요청은 onPickHit가 한 번만)
  useLayoutEffect(() => {
    if (!searchJump || screen !== "reader" || !session.document) return;
    const { page } = searchJump;
    if (!session.segments.some((g) => g.startPage <= page && page <= g.endPage)) return;
    const body = document.querySelector('[data-testid="reader-body"]');
    const els = Array.from(body?.querySelectorAll<HTMLElement>('[data-block-id][data-kind="heading"], [data-block-id][data-kind="paragraph"], [data-block-id][data-kind="caption"]') ?? []);
    let el: HTMLElement | null = searchJump.blockId ? (els.find((e) => e.dataset.blockId === searchJump.blockId) ?? null) : null;
    if (!el) el = findTarget(els.map((e) => ({ el: e, page: Number(e.dataset.page), text: e.textContent ?? "" })), page, searchJump.query)?.el ?? null;
    const found = !!el;
    if (!el) {
      const w = windowOf(page, session.document.totalPages);
      const sections = Array.from(body?.querySelectorAll<HTMLElement>("section.page[data-page]") ?? []);
      el = sections.find((e) => Number(e.dataset.page) === page) ?? sections.find((e) => Number(e.dataset.page) >= page && Number(e.dataset.page) <= w.end) ?? sections.find((e) => Number(e.dataset.page) >= w.start && Number(e.dataset.page) <= w.end) ?? null;
    }
    setSearchJump(null);
    if (!el) return;
    chrome.markProgramScroll(); // 검색 이동
    el.scrollIntoView({ block: "start" });
    setSearchNote({ kind: found ? "moved" : "notFound", page });
    setSource("search");
  }, [searchJump, segCount, screen]);

  // 구간 요청이 실패하면 기다리던 검색 이동은 버린다(실패 문구는 구간 패널·상태 알림이 보인다)
  useEffect(() => {
    if (session.more?.state === "failed") setSearchJump(null);
  }, [session.more?.state]);

  const onRequest = useCallback(
    async (start: number, end: number, scroll: boolean): Promise<boolean> => {
      if (!session.document) return false;
      if (!isOffline()) setBlocked(null);
      const ok = await requestMore(session.document.documentId, start, end);
      if (ok && scroll) setScrollTo(start);
      return ok;
    },
    [requestMore, session.document],
  );

  // 검색 실행(DEC-149·159): 준비 블록 정확 검색(메모리) + 미준비 쪽 텍스트층 미리보기(로컬 File, 서버 요청 0). 검색어는 어디에도 보내지 않는다
  const runSearchNow = async (raw: string) => {
    const doc = session.document;
    if (!doc) return;
    const id = ++searchRun.current;
    setSearchNote(null);
    setSource("search");
    if (tooShort(raw)) {
      setSearch({ status: "short" });
      return;
    }
    const q = normalize(raw);
    setSearch({ status: "searching" });
    const covered = new Set<number>();
    for (const g of session.segments) for (let p = g.startPage; p <= g.endPage; p++) covered.add(p);
    const pending: number[] = [];
    for (let p = 1; p <= doc.totalPages; p++) if (!covered.has(p)) pending.push(p);
    let pages = new Map<number, string>();
    let previewFailed = false;
    if (pending.length && session.file) {
      try {
        pages = await textCache.current.get(doc.documentId, session.file, pending);
      } catch {
        previewFailed = true;
      }
    }
    if (id !== searchRun.current) return;
    const blocks = session.segments.flatMap((g) => g.blocks);
    setSearch({ status: "done", result: runSearch(blocks, pages, q), previewFailed });
    setSource("search");
  };
  // 결과 선택: 시트를 닫고 이동. 미준비 창이면 그 창 하나만 요청한 뒤 이동(DEC-159 (5))
  const onPickHit = async (h: SearchHit) => {
    const doc = session.document;
    if (!doc) return;
    if (!isHeld(h.page) && !canSend(`search:${hitKey(h)}`)) return; // 시트를 닫기 전에 막는다
    const q = normalize(query);
    closeSheet();
    setSearchJump({ blockId: h.blockId, page: h.page, query: q });
    if (!isHeld(h.page)) {
      const w = windowOf(h.page, doc.totalPages);
      const ok = await onRequest(w.start, w.end, false);
      if (!ok) setSearchJump(null);
    }
  };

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
    if (!isHeld(b.page)) {
      if (!canSend(`bookmarks:${b.blockId}`)) return;
      const slot = slots(session.document.totalPages).find((r) => r.start <= b.page && b.page <= r.end);
      if (!slot) return;
      setBmWaiting(true); // 목록 안 대기 표시용 출처 구분(DEC-080)
      let ok = false;
      try {
        ok = await onRequest(slot.start, slot.end, false);
      } finally {
        setBmWaiting(false);
      }
      if (!ok) return; // 실패: 시트(목록)는 열린 채 실패 문구를 본다
    }
    closeSheet(); // 이동하면 시트를 닫고 그 문단으로(미준비 구간은 준비가 끝난 뒤, 목록 안 대기 표시 DEC-080 유지)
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
    chrome.markProgramScroll(); // 원본 복귀
    el.scrollIntoView({ block: "start" });
    setTrip(null);
  }, [screen, trip]);

  const seg = session.segment;
  const preparingEnd = total ? Math.min(5, total) : 5;
  const locked = auth === "required";
  let announce = "";
  if (locked) announce = authError ? t(errorKey(authError)) : t("auth.required");
  else if (source === "bookmark" && bmNote) announce = t(`bookmark.${bmNote.kind}` as DictKey, { page: String(bmNote.page) });
  else if (source === "search") announce = searchNote ? t(searchNote.kind === "moved" ? "search.moved" : "search.notFoundOnPage", { page: String(searchNote.page) }) : searchStatusText(t, search);
  else if (source === "offline") announce = offline ? `${t("offline.banner.title")} · ${t("offline.banner.body")}` : "";
  else if (source === "blocked") announce = blocked ? t(blocked === "file" ? "offline.cannotConvertFile" : "offline.cannotConvertSegment") : "";
  else if (source === "readiness") announce = readiness ? `${t("offline.ready.title")} · ${t(readinessKey(readiness))}` : "";
  else if (source === "screen") announce = t("announce.screen", { name: t(`screen.${screen}` as DictKey) });
  else if (source === "library" && libNote)
    announce = libNote.kind === "deleted" ? t("library.deleted", { name: libNote.name }) : libNote.kind === "saveFailed" ? t("library.saveFailed") : t("error.generic");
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

  // 시각 토스트(DR-03 §5, T23 D-6): 읽기 화면에서 알림 문구가 비어 있지 않은 값으로 바뀔 때마다 하단 독 위에 2400ms 보인다.
  // 같은 문구가 다시 알림되면(북마크 알림 객체가 새로 생김) 시간만 다시 센다. role=status 글자는 live-region에 그대로 있고
  // 토스트는 aria-hidden 시각 미러다(알림 영역 1곳 원칙, Q-NF-A11Y-1).
  const [toast, setToast] = useState<{ text: string; n: number; out: boolean } | null>(null);
  const quiet = source === "blocked" || source === "readiness"; // 누른 자리·카드에 이미 보인다(DEC-416 (다))
  const toastOn = readerReady; // 독이 있는 읽기 화면에서만(토스트는 독 위 자리)
  useEffect(() => {
    if (!toastOn) {
      setToast(null);
      return;
    }
    if (announce && !quiet) setToast((cur) => ({ text: announce, n: (cur?.n ?? 0) + 1, out: false }));
  }, [announce, bmNote, toastOn]);
  const toastN = toast?.n ?? 0;
  const toastOut = toast?.out ?? false;
  useEffect(() => {
    if (!toastN || toastOut) return;
    const id = setTimeout(() => setToast((cur) => (cur && cur.n === toastN ? { ...cur, out: true } : cur)), TOAST_MS);
    return () => clearTimeout(id);
  }, [toastN, toastOut]);
  useEffect(() => {
    if (!toastOut) return;
    const id = setTimeout(() => setToast((cur) => (cur && cur.n === toastN && cur.out ? null : cur)), TOAST_FADE_MS);
    return () => clearTimeout(id);
  }, [toastN, toastOut]);

  const doc = session.document;
  const ready = readerReady && seg && doc;
  // 읽기 바·독은 문서가 준비된 읽기 화면에서만. 문서가 없는 읽기 화면(안내 글)은 독이 없으므로 기존 머리글·세그먼트 트랙을 둔다(T23)
  const readerBar = !!ready;
  // 원본 화면(T24, DR-03 §4): 로컬 파일이 있으면 공통 머리글·세그먼트 트랙 대신 OriginalView의 상단 1줄을 쓴다.
  // 파일이 없는 원본 화면은 이동 수단을 남기려고 기존 머리글·세그먼트 트랙을 둔다(T23의 문서 없는 읽기 화면과 같은 규칙)
  const origFile = session.document ? session.file : null;
  const origBar = screen === "original" && !locked && !!origFile;
  // 오프라인 배너는 화면마다 상단 바 바로 아래 한 곳(DR-07 §4.3). 비밀번호 화면에서는 저장 문서를 읽을 수 없으므로 그리지 않는다
  const banner = offline && !locked ? <OfflineBanner /> : null;

  return (
    <div className="app" data-testid="app-root" data-view={screen} data-chrome={ready ? (chrome.hidden ? "hidden" : "shown") : undefined} data-original-bar={origBar ? "" : undefined} data-warm-state={warmState} data-prefetch={prefetch.state} data-prefetch-range={prefetch.range ? `${prefetch.range.start}-${prefetch.range.end}` : undefined}>
      <header className="app-header">
        {origBar ? (
          <h1 className="sr-only">{t("app.name")}</h1>
        ) : (
        <div className="app-top" data-chrome-bar="top">
          {readerBar ? (
            <>
              {/* 한 열 읽기 상단 읽기 바(DR-03 §4): ← {파일 이름}(문서 열기로, T23 D-1) + 테마·언어 메뉴. 브랜드 h1은 화면에서 감추고 문서 구조에만 남긴다 */}
              <h1 className="sr-only">{t("app.name")}</h1>
              <button type="button" className="reader-back" data-testid="reader-back" aria-label={doc ? `${t("screen.open")} · ${doc.fileName}` : t("screen.open")} onClick={() => navTo("open")}>
                <BackIcon />
                <span className="reader-back-name">{doc ? doc.fileName : t("screen.open")}</span>
              </button>
              {/* T27 본문 검색 진입(DEC-159 (1)): 장식 아이콘 + 접근성 이름, 기존 메뉴 트리거 모양(44px) */}
              <button type="button" className="menu-trigger" data-testid="search-open" aria-label={t("search.open")} aria-expanded={sheet === "search"} onClick={() => openSheet("search")}>
                <SearchIcon />
              </button>
            </>
          ) : (
            <h1>
              <BookIcon />
              {t("app.name")}
            </h1>
          )}
          <SettingsControls />
        </div>
        )}
        {!readerBar && !origBar && banner}
        {!locked && !readerBar && !origBar && (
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
        <KeepPlace on={!!banner} onShift={chrome.rebase}>
          {readerBar && banner}
        </KeepPlace>
        {/* 읽기 화면의 화면 제목은 보조기기용으로만 남긴다(DR-03 §6) */}
        <h2 className={readerBar || origBar ? "sr-only" : undefined}>{t(`screen.${screen}`)}</h2>
        {screen === "open" && <OpenScreen session={session} onPick={onPickFile} canChoose={() => canSend("file")} fileBlocked={blocked === "file"} offline={readiness ? { state: readiness, onCancel: setup.cancel, onRetry: setup.retry, onApply: setup.applyNow } : undefined} library={library.enabled ? { items: libReady && libItems && (libItems.length > 0 || libEmptied) ? libItems : null, onOpen: onOpenSaved, onDelete: onDeleteSaved, blockedId: blocked?.startsWith("library:") ? blocked.slice(8) : undefined } : undefined} />}
        {(screen === "reader" || (screen === "original" && trip && session.phase === "ready")) && (
          <div hidden={screen !== "reader"} data-testid="reader-pane">
            {session.phase === "ready" && seg && session.document ? (
              <>
                <p data-testid="doc-info" className="doc-head">
                  <BookIcon />
                  <span data-testid="doc-name">{session.document.fileName}</span> · <span data-testid="total-pages">{t("open.total", { n: String(session.document.totalPages) })}</span>
                </p>
                {saveFailed && <p data-testid="library-save-error">{t("library.saveFailed")}</p>}
                <ReaderView
                  segment={mergeSegments(session.segments)}
                  onOpenOriginal={openOriginal}
                  bookmarked={new Set(bookmarks.items.map((x) => x.blockId))}
                  onToggleBookmark={onToggleBookmark}
                  assetSrcs={assetSrcs}
                  gaps={gapRanges(session.segments, session.document.totalPages).map((range) => ({ range, state: windowState(session, range), blocked: blocked === `gap:${range.start}` }))}
                  gapBusy={session.more?.state === "loading"}
                  onLoadGap={(start, end) => canSend(`gap:${start}`) && void onRequest(start, end, true)}
                />
                <SegmentPanel session={session} readPage={readPage} blocked={blocked === "panel"} onRequest={(start, end, scroll) => (isHeld(start) || canSend("panel")) && void onRequest(start, end, scroll)} />
              </>
            ) : (
              <p data-testid="reader-empty">{t("reader.empty")}</p>
            )}
          </div>
        )}
        {screen === "original" && (
          <OriginalView file={origFile} page={trip?.page ?? 1} total={session.document?.totalPages ?? 0} engine={pdf} onBack={() => go("reader")} banner={origBar && banner} />
        )}
      </main>
      {ready && (
        <ReaderDock
          page={readPage}
          total={doc.totalPages}
          bookmarks={bookmarks.items.length}
          hidden={chrome.hidden}
          replaced={selectionActive}
          sheet={sheet === "search" ? null : sheet}
          onSheet={openSheet}
          onOriginal={() => navTo("original")}
          onReveal={chrome.reveal}
        />
      )}
      {ready && sheet === "segments" && (
        <BottomSheet testId={SHEET_TESTID.segments} label={t("segment.move.aria")} onClose={closeSheet}>
          <SegmentChips
            session={session}
            readPage={readPage}
            blocked={blocked === "segments"}
            onMove={(start, end) => {
              if (!isHeld(start) && !canSend("segments")) return;
              closeSheet(); // 칩 = 기존 "구간 선택 → 이동"과 같은 요청·스크롤, 시트는 닫는다(T23 D-5)
              void onRequest(start, end, true);
            }}
            onNext={(start, end) => canSend("segments") && void onRequest(start, end, false)}
          />
        </BottomSheet>
      )}
      {ready && sheet === "bookmarks" && (
        <BottomSheet testId={SHEET_TESTID.bookmarks} label={t("bookmark.panel.aria")} onClose={closeSheet}>
          <BookmarkList
            items={bookmarks.items}
            saveFailed={bookmarks.saveFailed}
            busy={session.more?.state === "loading"}
            waiting={bmWaiting && session.more?.state === "loading"}
            waitRange={session.more ? rangeLabel(t, session.more.start, session.more.end) : ""}
            blockedId={blocked?.startsWith("bookmarks:") ? blocked.slice(10) : undefined}
            onSelect={onSelectBookmark}
            onRemove={(b) => {
              bookmarks.remove(b.blockId);
              note("removed", b.page);
            }}
          />
        </BottomSheet>
      )}
      {ready && sheet === "search" && (
        <BottomSheet testId={SHEET_TESTID.search} label={t("search.open")} onClose={closeSheet}>
          <SearchSheet query={query} state={search} busy={session.more?.state === "loading"} onQuery={setQuery} onSubmit={(q) => void runSearchNow(q)} onPick={(h) => void onPickHit(h)} blockedHit={blocked?.startsWith("search:") ? blocked.slice(7) : undefined} />
        </BottomSheet>
      )}
      {ready && sheet === "settings" && (
        <BottomSheet testId={SHEET_TESTID.settings} label={t("reading.panel.aria")} onClose={closeSheet}>
          <ReadingSettings onDone={closeSheet} />
        </BottomSheet>
      )}
      {screen === "reader" && !locked && (
        <SelectionBar
          target={selTarget}
          marked={!!selTarget?.blockId && bookmarks.items.some((x) => x.blockId === selTarget.blockId)}
          hidden={sheet !== null}
          onToggle={() => {
            if (!selTarget?.blockId) return;
            onToggleBookmark({ blockId: selTarget.blockId, page: selTarget.page, text: selTarget.text }); // selectionchange 시점에 저장한 대상(다시 읽지 않음)
            clearSelection();
          }}
        />
      )}
      {toast && (
        <div className="toast" data-testid="toast" data-state={toast.out ? "out" : "in"} aria-hidden="true">
          {toast.text}
        </div>
      )}
      {/* 상태 문구는 색이 아니라 글자로, 선택 언어로 보조기기에 알린다 */}
      <div role="status" aria-live="polite" aria-label={t("status.aria")} data-testid="live-region" className="live">
        {announce}
      </div>
    </div>
  );
}
