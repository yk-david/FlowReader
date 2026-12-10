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

/** 원본 쪽: 두 단 지면(하단 도구막대, DEC-110). */
export function ColumnsIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <rect x="4" y="3" width="16" height="18" rx="2" />
      <path d="M12 3v18M7 8h2M7 12h2M15 8h2M15 12h2" />
    </svg>
  );
}

/** 읽기 설정: 글자 크기(가). */
export function TextSizeIcon({ className = "icon" }: { className?: string }) {
  return (
    <svg className={className} {...deco}>
      <path d="M4 19l5-14 5 14M6 14h6M15 19l3-8 3 8M16 17h4" />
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
