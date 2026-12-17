# 🥕 드림 당근셀러 (`dream-karrot-only`)

위탁 판매자 전용 당근 앱 — 사진 분할 → 상품 다운 → 당근 출고지시서·매출.
기존 매장용 `dream-karrot` 앱과는 **별도 저장소·별도 Firestore 경로**로 완전히 분리돼 있다.

- 배포 주소: https://jiwoncap1516-creator.github.io/dream-karrot-only/
- 테마: 딥 에메랄드/포레스트 그린(`#0F5132` ~ `#146C43`) 헤더 + 웜 화이트/크림(`#FBF7F0`) 배경 + 당근 오렌지(`#FF6F0F`) 포인트
- PWA: `manifest.webmanifest`, `sw.js`, `icon-180.png` · `icon-192.png` · `icon-512.png`, 아이폰 홈 화면 추가 안내
- 3개 언어: 한국어 · ไทย · EN

## 3탭 흐름

| 탭 | 이름 | 하는 일 |
|---|---|---|
| 1 | 📸 촬영·분할 | 사진 촬영/앨범 → AI 자동 분할(여러 벌이면 컷 분리, 실패 시 원본 그대로 1컷) → 컷마다 `가단·총장(cm)` 저장 / `사이즈·품번(A001 자동 채번)` 저장 (컷 탭 → 확대 모달) → `📥 2번(상품 다운)으로 올리기` |
| 2 | 📥 상품 다운 | AI가 쓴 상품이름 + 상세설명(가단·총장·사이즈 포함) 확인 → `📋 복사` / `📥 다운` / 전체 선택 / 전체 한 번에 다운 / 카톡 공유 |
| 3 | 🚚 당근 출고 | `＋ 판매완료 등록`: 캡처 1~2장 → AI가 `수거번호 · 수거 날짜(MM/DD) · 상품 품명 · 판매 금액(원)` 4칸 자동 추출 → `📋 출고지시서 만들기` → 수거일별 묶음 카드(`↩️ 전단계` · `✅ 출고 완료` · `🗑 삭제`) → 완료 시 개별·총 판매 금액 합산, 지시서·연결된 2번 상품 비움 → `🧹 완료 내역 비우기` · `🗑️ 매출 초기화` |

## 저장 · 동기화

- Firestore 프로젝트: `dream-karrot-shop` (익명 로그인)
- **새 데이터 경로**: `shops/dream-karrot-only/{items, dispatches, done, trash}`, `shops/dream-karrot-only/sales/main`, `shops/dream-karrot-only/meta/main`
  — 기존 매장 데이터(`shops/dream/**`)와 섞이지 않는다.
- 공용 OpenAI 키: `shops/common/config/openai` (읽기만)
- 이 폰 저장: IndexedDB(`dkonly_v1`) + localStorage 폴백, 오프라인이면 `📱 이 폰에만 저장 중`으로 두고 재연결 시 밀린 기록을 올린다.

## 파일

- `index.html` — 앱 본체 (CSS·JS 포함, 외부 CDN 없음 · Firebase SDK만 동적 import)
- `manifest.webmanifest`, `sw.js`, `icon-180.png` · `icon-192.png` · `icon-512.png` · `icon-source.png`
- `NotoSansThai.ttf` — 태국어 표시용
- `tools/make_icons.py` — 아이콘 생성 스크립트
- `_test/test_app.py` — 로컬 Playwright 검증(390×844, OpenAI만 목 · Firestore 새 경로 실제 연결 후 정리)
- `_test/make_fixtures.py` — 테스트용 사진 픽스처

## 검증 실행

```bash
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_app.py
```

검증 항목: 3탭 전환, 1번 입력·저장·2번 이동, 2번 복사·다운, 3번 수거번호+날짜(12/17) 등록·지시서 생성·출고 완료 시 매출 합산 및 지시서 비움, 3개 언어 전환, 가로 넘침(`scrollWidth <= 390`) 0건, 콘솔 에러 0건, 금지 문구(0건), Firestore 새 경로 저장·기존 데이터 무변경.
