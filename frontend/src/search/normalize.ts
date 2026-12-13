// T27 검색 정규화(DEC-159 (2)): 유니코드 NFC, 연속 공백 1칸, 대소문자 무시. 검색어는 2자 이상(코드 포인트 기준).

/** 검색어 최소 길이(정규화 뒤 코드 포인트 수). */
export const MIN_QUERY = 2;

/** 보이는 글자 형태: NFC + 연속 공백을 한 칸으로 + 앞뒤 공백 제거(대소문자 유지, 문맥 표시용). */
export function display(s: string): string {
  return s.normalize("NFC").replace(/\s+/g, " ").trim();
}

/** 비교 키: display + 소문자. */
export function normalize(s: string): string {
  return display(s).toLowerCase();
}

/** 정규화한 검색어가 너무 짧은가(2자 미만). */
export function tooShort(query: string): boolean {
  return [...normalize(query)].length < MIN_QUERY;
}

/** 텍스트층 미리보기용 키: 공백을 모두 뺀 비교 키(텍스트층 줄바꿈 위치가 원문 띄어쓰기와 다를 수 있어서, DEC-238). */
export function compact(s: string): string {
  return normalize(s).replace(/ /g, "");
}
