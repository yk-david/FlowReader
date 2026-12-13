// 장식용 인라인 SVG(DEC-089). 글자·title이 없고 보조기기와 포커스에서 제외한다.
const deco = { "aria-hidden": true, focusable: false, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;

export function BookIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M12 6c-2-1.5-5-2-8-1.5v13c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5v-13C17 4 14 4.5 12 6z" />
      <path d="M12 6v13" />
    </svg>
  );
}

export function FileIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
      <path d="M14 3v5h5M9 13h6M9 17h6" />
    </svg>
  );
}

export function ArrowIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M5 12h14M13 6l6 6-6 6" />
    </svg>
  );
}

/** 북마크 리본(DEC-094): 추가 전은 외곽선, 추가 후는 채움. 글자·title 없는 장식. */
export function RibbonIcon({ filled = false, className = "icon" }: { filled?: boolean; className?: string }) {
  return (
    <svg className={className} {...deco} fill={filled ? "currentColor" : "none"} data-filled={filled ? "true" : "false"}>
      <path d="M7 3h10a1 1 0 0 1 1 1v17l-6-4-6 4V4a1 1 0 0 1 1-1z" />
    </svg>
  );
}

/** 열기 화면 삽화: 펼친 책(장식). */
export function BookArt() {
  return (
    <svg className="art" aria-hidden="true" focusable="false" viewBox="0 0 160 90" fill="none">
      <path d="M80 22c-14-9-34-11-56-8v50c22-3 42-1 56 8 14-9 34-11 56-8V14c-22-3-42-1-56 8z" fill="var(--art-page)" stroke="var(--art-line)" strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M80 22v50" stroke="var(--art-line)" strokeWidth="2.5" />
      <path d="M34 30c12-1 24 0 38 5M34 40c12-1 24 0 38 5M34 50c12-1 24 0 38 5M126 30c-12-1-24 0-38 5M126 40c-12-1-24 0-38 5" stroke="var(--art-line)" strokeWidth="2" strokeLinecap="round" />
      <path d="M96 52c8-6 18-8 30-6v8c-12-2-22 0-30 6z" fill="var(--art-accent)" />
    </svg>
  );
}

/** 팝오버 트리거 셰브론(장식, DR-03 §8). */
export function ChevronIcon({ className = "icon icon-sm" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M6 9l6 6 6-6" />
    </svg>
  );
}

/** 팝오버 선택 항목 체크(장식, DR-03 §5·§10). 선택 상태는 aria-pressed가 전달한다. */
export function CheckIcon({ className = "icon icon-sm" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M5 12.5l4.5 4.5L19 7.5" />
    </svg>
  );
}

/** 열기 화면 삽화: 2단 지면이 한 열로 다시 흐른다(장식, DR-03 §2 범위 2). */
export function ReflowArt() {
  return (
    <svg className="art" aria-hidden="true" focusable="false" viewBox="0 0 200 96" fill="none">
      <rect x="8" y="8" width="72" height="80" rx="6" fill="var(--art-page)" stroke="var(--art-line)" strokeWidth="2.5" />
      <path d="M18 24h22M18 34h22M18 44h22M18 54h22M18 64h16M48 24h22M48 34h22M48 44h22M48 54h22M48 64h16" stroke="var(--art-line)" strokeWidth="2" strokeLinecap="round" />
      <path d="M92 48h18M104 40l8 8-8 8" stroke="var(--art-accent)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="124" y="8" width="68" height="80" rx="6" fill="var(--art-page)" stroke="var(--art-line)" strokeWidth="2.5" />
      <path d="M134 24h48M134 34h48M134 44h48M134 54h48M134 64h34" stroke="var(--art-line)" strokeWidth="2" strokeLinecap="round" />
      <path d="M134 74h24" stroke="var(--art-accent)" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

/** 읽기 바의 뒤로(←) 화살표(장식, DR-03 §4 한 열 읽기 상단 바). */
export function BackIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M19 12H5M11 6l-6 6 6 6" />
    </svg>
  );
}

/** 쪽 구분선 헤더의 "원본 N쪽 ↗" 화살표(장식, DR-03 §2 범위 3). 버튼 글자는 기존 키 그대로. */
export function ExternalIcon({ className = "icon icon-sm" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M8 16L16 8M9 8h7v7" />
    </svg>
  );
}

/** 바텀시트 닫기(×, 장식). 이름은 버튼의 aria-label(`sheet.close`). */
export function CloseIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

/** 본문 그림 확대 배지의 ⤢(장식, DR-05 §4). 이름은 트리거 버튼의 aria-label(`lightbox.openAria`). */
export function ExpandIcon({ className = "icon icon-sm" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7" />
    </svg>
  );
}

/** 본문 검색 돋보기(장식, T27). 접근성 이름은 버튼의 aria-label(`search.open`). */
export function SearchIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <circle cx="11" cy="11" r="6.5" />
      <path d="M16 16l4.5 4.5" />
    </svg>
  );
}
