# 🥕 드림 당근셀러 (`dream-karrot-only`)

위탁 판매자 전용 당근 앱 — **사진 분할 → 상품 다운 → 당근 출고지시서·매출**.
기존 매장용 `dream-karrot`(v29)의 **분할·AI 분석·다운/공유 엔진을 그대로 복사**해 타사 거래처(매장 외 거래처) 기능은 전부 덜어낸
**3탭 앱**입니다. 저장소·Firestore 경로·로컬 저장 키가 매장 앱과 100% 분리돼 있습니다.

- 배포 주소: https://jiwoncap1516-creator.github.io/dream-karrot-only/
- 저장소: https://github.com/jiwoncap1516-creator/dream-karrot-only (public · GitHub Pages `main` / 루트)
- 테마: 딥 에메랄드/포레스트 그린(`#146C43` → `#0F5132`) 헤더 + 웜 화이트/크림(`#FBF7F0`) 배경 + 당근 오렌지(`#FF6F0F`) 포인트
- PWA: `manifest.webmanifest`, `sw.js`, `icon-180.png` · `icon-192.png` · `icon-512.png`, 아이폰 홈 화면 추가 안내 배너
- 3개 언어: 한국어 · ไทย · EN (`tr()`/`T()` 사전 방식 — 매장 앱과 같은 구조)

---

## 3탭 흐름

| 탭 | 이름 | 하는 일 |
|---|---|---|
| 1 | 📸 **촬영·분할** | **3단계로 축소** — ① 사진 촬영/앨범(최대 6장) → ② `가단 · 총장 · 사이즈 · 품번` 입력 → ③ **`📥 상품 다운으로 올리기`**. 사진을 올리면 **백그라운드에서 조용히 자동 분할**(1~4장 7컷 · 5장 8컷 · 6장 9컷, 마지막 컷 품번 스탬프)되고, 화면에는 분할컷 미리보기만 깔끔히 보입니다. 화질 셀렉트·누끼 스위치·`⚡ 1초 자동분할` 버튼은 화면에서 없앴습니다(720·품번 스탬프 ON·누끼 OFF 고정) |
| 2 | 📥 **상품 다운** | **콤팩트 카드** — 작은 썸네일 스트립 + `품번 · 가단·총장·사이즈` 한 줄(긴 AI 상세설명 덩어리 없음) → 카드마다 **`📋 복사`(품번·상품명·가단/총장/사이즈 짧게) · `⬇️ 다운` · `📤 카톡 공유`** / 상단 **`📥 전체 한 번에 다운` · `💬 카톡 공유`** · 전체 선택 · 검색 · 사진 크게 보기(◀ ▶) |
| 3 | 🚚 **당근 출고** | **v2 (확정 시안 그대로)** — 사진 2장(**① 상품 사진 · ② 수거 정보**)을 올리면 AI가 **품번(`A013`) · 출고 날짜(`MM/DD` + 달력 SVG/투명 `input[type=date]`) · 수거번호 · 상품명 · 판매금액** 5칸을 읽어 채움 → 고칠 곳만 고치고 **`📋 출고지시서 만들기`** → 지시서 카드(**1번 상품 사진 썸네일 · 품번 · 상품명 · 판매금액 · 크게 강조한 수거번호("박스에 써주세요") · 출고 날짜 · `✅ 출고 완료` · `📤 카톡으로 보내기`**) → 수거일별 묶음 → **`✅ 출고 완료`** 시 매출 합산 + 연결된 2번 상품 비움(매칭될 때) → `🧹 완료 내역 비우기` · `🗑️ 매출 초기화` |

- 1번 탭은 **`가단·총장·사이즈·품번` 입력·저장 위주로 정리**했습니다(상품명·가격·멘트·판매글 칸 없음).
- 상품명·상세설명은 1번에서 **`📥 상품 다운으로 올리기`**를 누를 때 AI가 대표 3컷(전체 1 + 라벨·디테일 2, **1024px · `detail:'high'`**)으로 읽어 씁니다. 가격은 AI가 정하지 않습니다.
- **3번 탭 v2** — 지시서 카드에서 `✅ 출고 완료`(초록 큰 버튼)와 `📤 카톡으로 보내기`(지시서 글 + 1번 상품 사진을 공유 시트로, 막히면 글 복사)가 주 동작이고, `↩️ 전단계`·`🗑 삭제`는 카드 아래 작은 칩으로 남겨 뒀습니다. `📋 출고지시서`/`✅ 매출` 전환은 폼 아래 얇은 칩 한 줄(매출 화면은 이 칩이 머리 역할).
- **📅 달력 버그 수정** — 숨은 `input type=date`에 `showPicker()`를 걸던 방식(iOS Safari·안드로이드 크롬에서 안 열림)을 버리고, `.dks-cal`(`position:relative`) 버튼 **바로 위에 `<input type="date" id="ksDatePick">`를 `position:absolute; inset:-2px; opacity:0`으로 덮어** 탭하면 브라우저 기본 달력이 100% 열리게 했습니다. 고른 날짜는 `change`로 `#ksKdate`(`MM/DD`)에 바로 들어갑니다.
- 요일 표시는 `12/17 (목)` 형식, 수거 날짜는 `1218`·`12-18`·`12월 18일`처럼 쳐도 `12/18`로 정리됩니다.

---

## 저장 · 동기화 (매장 앱과 100% 분리)

- Firestore 프로젝트: `dream-karrot-shop` (익명 로그인) — **경로만 분리, 같은 프로젝트**
- **새 데이터 경로**: `shops/dream-karrot-only/{items, share, share/{id}/photos, dispatches, done}`, `shops/dream-karrot-only/sales/main`, `shops/dream-karrot-only/meta/main`
  — 기존 매장 데이터 `shops/dream/**` 는 절대 건드리지 않습니다(코드에서 `SHOP = 'dream-karrot-only'` 한 곳으로 모아둠).
- 공용 OpenAI 키: `shops/common/config/openai` (읽기만) — 없으면 `⋯ → OpenAI API 키`에 넣은 이 폰 키 사용
- 로컬 저장: 접두사 **`dkonly_`** (같은 `github.io` 오리진에서 매장 앱의 `dkpw_*` 와 겹치지 않게 전부 분리)
  - `localStorage`: `dkonly_items_v1` · `dkonly_meta_v1` · `dkonly_ks_v1`(3번 탭) · `dkonly_tab_v1` · `dkonly_lang` · `dkonly_nukki_v1` · `dkonly_capture_draft_v1` 등
  - `IndexedDB`: `dkonly_photos`(상품 사진) · `dkonly_capture_draft`(1번 탭 사진·컷 초안)
- 오프라인이면 `이 폰에만 저장 중`으로 두고 온라인/재연결 시 밀린 기록을 올립니다.
- 매장 비밀번호(PIN gate)는 위탁 판매자 단독 사용이라 빼고, 익명 로그인으로 바로 연결합니다.

---

## 🔁 공통 엔진 / 분리 지점 (dream-karrot 업데이트 이식용)

`work/dream-karrot-pwa/index.html`(v29)을 원본으로 **`tools/build_from_v29.py`** 가 아래 규칙으로 `index.html`을 만듭니다.
원본은 읽기만 하며, 아래 **공통 엔진 구간·함수명은 원본 그대로** 유지합니다.

### 공통 엔진 (원본 dream-karrot 과 같은 코드 · 함수명 그대로)

| 영역 | 함수 / 상수 | 비고 |
|---|---|---|
| 1번 분할 엔진 | `cutTarget`, `planCuts`, `ZOOMS`, `cutSize`, `drawCrop`, `drawFit`, `bgCleanCanvas`, `roundRect`, `stampCut`, `buildCuts`, `t0Split`, `renderPhotos`, `renderCuts`, `renderSaveLabels`, `addFiles`, `MAX_PHOTOS`, `scheduleSplit`, `saveCaptureMediaDraft`/`restoreCaptureMediaDraft` | 사진 장수→컷 수(4→7·5→8·6→9)와 확대 분할 구성·품번 스탬프·누끼·화질 그대로 |
| 1번 AI 분석 | `AI_URL`, `AI_MODEL`, `AI_SYS`, `AI_ASK`, `AI_MAX_IMGS`, `AI_IMG_SIDE=1024`, `aiBestSource`, `aiSmallURL`, `aiPickList`, `aiDetailOf`, `aiPickSources`, `readAIKey`/`writeAIKey`/`paintAIKey`/`saveAIKey`/`deleteAIKey` | 라벨·브랜드·표기 사이즈 판독(대표 3컷·`detail:'high'`) — `aiWrite()`만 저장 흐름에 맞춘 `aiAnalyze()`로 감쌈 |
| 품번 자동 채번 | `noParts`, `noPad`, `maxNoWithPrefix`, `noForPrefix`, `nextNoOf`, `usedPrefixes`, `assembleNoPrefixes`, `renderPfxChips`, `noLabel`, `bumpNo` | `A001 → A002` · `V001` · 숫자만 |
| 측정·유틸 | `fmtCm`, `toInch`, `numOk`, `parsePrice`, `fmtPrice`, `stampName`, `todayISO`, `tomorrowISO`, `h`, `toast`, `legacyCopy`, `copyText`, `loadImage`, `dataUrlToBlob`, `blobToDataURL`, `shrinkToBlob`, `shrinkFile`, `fileToDataURL` | |
| 2번 다운·공유 엔진 | `shareWrite`, `sharePrepOne`, `shareShrinkBlob`, `shareRows`, `sharePhotosOf`, `sharePreloadList`/`sharePreloadOne`/`sharePreNext`, `shareScopeRows`, `shareTimeStamp`/`shareStampFileName`/`sharePhotoName`/`shareNamesFor`, `shareDownloadOne`, `shareDownloadAll`, `shareFileList`, `shareCanSend`, `shareFilesFrom`, `shareSendFiles`, `shareOneByOne`, `shareSavePaint`/`shareSaveStep`/`shareSaveBegin`/`shareSaveAll`, `shareSend`, `shareZoom*`, `shareBuildStrip`/`sharePaintStrip`/`shareShowRows`, `shareText`, `shareMeas`/`shareMeasText`, `shareCody*`(제목·상세), `shareEditSave`, `shareDelete`, `triggerDownload` | 확인·복사·전체 저장(650ms 간격·삼성/아이폰은 한 장씩)·카톡 공유(제스처 안 10장)·크게 보기 |
| i18n | `LS_LANG`, `DICT`, `DICT_HTML`, `REV`, `keyOf`, `tr`, `T`, `trAttrs`, `applyLang`, `paintI18nHtml`, `initI18nHtml`, `scheduleApply`, `paintLangBar`, `setLang` | 한국어 원문을 키로 쓰는 v29 사전 방식 그대로 (`T('문구')`) |
| 공용 저장소 골격 | `FB_VER`, `FB_CONF`, `sync`, `startSync`, `listenAll`, `applyRemoteItems`, `schedulePush`, `pushChanges`, `pushMeta`, `pickSync`, `fromRemote`, `mergeRemote`, `thumbFromImg`, `thumbFromBlob`, `backfillThumbs`, `paintSync`, `syncLock` | `SHOP` 경로만 분리, 동기화 로직 동일 |
| 백업·기타 | `openDB`/`idb*`, `photoURL`, `backup`, `restoreFile`, `usageInfo`, `wipeAll`, `openSheet`/`closeSheet`, `isStandalone`, `initI18nHtml` 설치 안내, A2HS 꼬리 스크립트 | |
| 1번 초안 | `openDraftDB`/`draftIdb*`, `captureTextSnapshot`, `saveCaptureTextDraft`, `clearCaptureDraft`, `restoreCaptureTextDraft` | 칸은 `품번·가단·총장·사이즈`만 |

### 분리 지점 (only 전용 — 이 앱만 다름 · 부품 파일)

| 무엇을 | 어디서 (부품 파일) | dream-karrot 은 |
|---|---|---|
| 브랜드 색·헤더·3번 탭 CSS | `tools/parts/style.css` (base `<style>` 끝에 덧붙임) | `:root` 가 brown 계열 |
| body 마크업(헤더·3탭·뷰 3개·시트·A2HS div) | `tools/parts/body.html` | 4탭(`capture/share`·타사 거래처 탭·`kship/karrot`)·게이트·매뉴얼·상세·주소시트·음성패널 |
| Firestore 경로·필드·게이트 제거 | `tools/parts/sync.js` — `SHOP='dream-karrot-only'`, `SYNC_FIELDS` 최소 필드 | `shops/dream/**`, PIN gate, 매장 필드 |
| 화면 상태·2번 탭 카드 UI | `state`, `render`, `tools/parts/share_ui.js` — `shareQuery`, `shareRowsVisible`, `shareSelPaint`, `shareSelToggle`, `shareSelAll`, `sharePicked`, `shareBulk*`, `shareSigCalc`, `renderShare`, `shareCard`, `shareCopyItem`, `shareBuildStrip`, `sharePaintStrip`, `shareShowRows` | v29 `shareCard`(업로드 완료·타사 거래처 버튼·수거번호·AI모델컷 등)와 같은 함수명이지만 구조는 상품 다운 전용으로 단순화 |
| 1번 저장 흐름 | `measLineOf`, `saveStudio` (원본 `saveStudio` 자리) — `aiAnalyze()`로 상품명·상세설명을 받아 `shareWrite()`로 올림 | 상품관리(items)+공유함에 저장 |
| 3번 탭 🚚 당근 출고 | `tools/parts/kship.js` — `ks` 상태, `ksLoad`/`ksSave`, `ksListen`/`ksApply`/`ksPushDoc`/`ksPushSales`, `ksAddPhotos`, `ksAiExtract`, `ksExtract`, `ksCreateDispatch`, `ksPrev`, `ksComplete`, `ksDeleteRow`, `ksClearDone`, `ksResetSales`, `ksDropShare`, `renderKs`, `ksBind`, `EXTRACT_SYS`, `EXTRACT_ASK` | v29 `kship`는 2번 탭에서 ✅ 완료한 상품을 끌어오는 v28 흐름 — only 는 판매 캡처→지시서→매출 전용 |
| 이벤트 연결 | `tools/parts/bind.js` (`bind()`) | 원본 `bind()` |
| 탭 전환 | `VIEWS = {capture, share, kship}` · `TAB_ALIAS = {download:share, dispatch:kship, karrot:kship}` · `setTab` | 4탭 |
| 시작(init) | `window.__dk`(테스트 핸들), `wantTab` 허용 목록, `document.title` | — |

### 삭제한 원본 블록 (only 에 없는 것)

- ⚡ 타사 거래처 관리 탭(3번) — 카드·상태·송장·엑셀·필터·선택 (`bj*`, `BJF`, v26 시안)
- 🤖 타사 거래처 업로드/내리기 요청 함수(`karrot…`, `share…` 요청), `bjq`, `bship`, `k`/`b` 채널 플래그
- 📮 타사 거래처 주소·송장 시트 (`asItem`, `openAddr`, `addrField`, `renderAddr`, `ocrInvoice`, `fillAddr`, `makeCjInvoice`, `makeInvExcel`)
- 상품관리(3번 탭) 카드·일괄선택·검색·정렬 (`card`, `statusOf`, `sortedItems`, `selAll`, `selDone`, `selDelete`, `pickupDone`, `ocrCollect`, `saveInvNo`, `toggleChannel`, `markSold`, `removeItem`, `render`)
- 📖 당근 올리는 법 매뉴얼 · 큰 상세 화면 · 🎤 음성 입력(Whisper) · v28 당근 출고(2번→4번 끌어오기) · 공유함 v24 임시저장(draft)·오픈마켓 필수값 차단 · AI 모델 첫 장면(카드 버튼 제거, 함수는 엔진에 남김)
- 매장 비밀번호 gate (`gateShow`, `gateHide`, `unlockWithPin`, `checkPin`, `changePin`, `confDoc`) — `bootSync()`는 `startSync()`만 호출

### dream-karrot 이 새 버전으로 올라가면 (업데이트 연동 절차)

1. **자동 재빌드(권장)**
   ```bash
   python3 work/dream-karrot-only-pwa/tools/build_from_v29.py
   # 원본(dream-karrot-pwa/index.html)이 v30(4번 탭 당근 출고 v2 개편)으로 바뀌면 이 스크립트의 v29 마커 assert가 먼저 맞지 않는다.
   # 이 앱(v5)은 v29 원본 스냅샷으로 빌드했다 — 원본 저장소의 v29 커밋에서 파일을 꺼내 쓰려면:
   git -C work/dream-karrot-pwa show <v29커밋>:index.html > /workspace/tmp/dream-karrot-v29-src.html
   DK_BUILD_SRC=/workspace/tmp/dream-karrot-v29-src.html python3 work/dream-karrot-only-pwa/tools/build_from_v29.py
   ```
   - `tools/build_from_v29.py` 의 `SRC` 가 `work/dream-karrot-pwa/index.html` 을 읽어 `index.html` 을 새로 씁니다.
   - 원본 쪽 마커(주석 줄·함수명)가 바뀌어 assert 가 나면, 그 마커/교체 조각만 새 원본에 맞춰 고칩니다.
   - 공통 엔진 구간(분할·AI·다운/공유·sync·i18n)은 원본 변경분이 그대로 따라 들어오고,
     분리 지점은 `tools/parts/*`(style.css · body.html · sync.js · share_ui.js · kship.js · bind.js)만 유지하면 됩니다.
2. **수동 이식 시** — 위 "공통 엔진" 표의 함수·상수 블록을 원본에서 통째로 복사하고, 이 파일의 `SHOP`·`dkonly_` 저장 키·`VIEWS`·3번 탭은 건드리지 않습니다.
3. 빌드 뒤 **금지 문구 0건**이 출력되는지 확인하고, 아래 검증을 다시 돌립니다.

---

## 파일

| 파일 | 역할 |
|---|---|
| `index.html` | 앱 본체 (v29 엔진 복사본 + only 분리 지점 · 외부 CDN 없음 · Firebase SDK만 동적 import) |
| `manifest.webmanifest`, `sw.js`, `icon-180/192/512.png`, `icon-source.png`, `NotoSansThai.ttf` | PWA |
| `tools/build_from_v29.py` + `tools/parts/*` | dream-karrot(v29) → dream-karrot-only 재빌드 스크립트와 부품 |
| `tools/make_icons.py` | 아이콘 생성 스크립트 |
| `_test/test_app.py` | 로컬 Playwright 검증(390×844, OpenAI만 목 · Firestore 새 경로 실제 연결 후 정리) |
| `_test/live_check.py` | 라이브 URL 읽기 전용 검증 |
| `_test/make_fixtures.py` | 테스트용 사진 픽스처(옷 사진 6장 · 판매 캡처 2장 · 3번 탭 v2 사진 2장 `ks_product.jpg`·`ks_pickup.jpg`) |

## 검증 실행

```bash
# 로컬 (실제 Firestore shops/dream-karrot-only + OpenAI 목)
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_app.py
# 라이브 읽기 전용
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_check.py
```

로컬 검증 항목(114개 통과): 1번 탭 단계 축소(① 사진·② 가단·총장·사이즈·품번·③ 상품 다운으로 올리기, 1초 자동분할·화질·누끼 스위치 화면에 없음), 사진 4장→7컷 · 5장→8컷 · 6장→9컷 조용한 자동 분할, 마지막 컷 품번 스탬프, AI 대표 3컷(1024px·`detail:'high'`) 라벨·사이즈 판독,
2번 콤팩트 카드(품번·상품명 한 줄·가단/총장/사이즈 한 줄·작은 썸네일 8장·카드 높이 190px 이하·긴 상세설명 없음), `📋 복사`(품번·상품명·가단·총장·사이즈), `⬇️ 다운`(8장) · 상단 `📥 전체 한 번에 다운` · `💬 카톡 공유`(8장 파일),
3번 탭 v2(사진 2칸 ①상품 사진·②수거 정보 + 번호 배지, 수정칸 5개, AI 배지 4개, 안내 한 줄, 달력 SVG 아이콘 + 투명 date 칸이 달력 버튼 100% 덮음·`fill('2026-12-20')`→`12/20`, 사진 2장 → AI 5칸 `A013`·`12/18`·`당근 604D`·상품명·`45,000`, 지시서 카드(사진·품번·상품명·금액·수거번호 16.5px·출고 날짜·✅ 출고 완료·📤 카톡으로 보내기), `📤 카톡으로 보내기`=사진 1장+지시서 글, 수거일 `12/18 (금)` 묶음 2건·175,000원, `↩️ 전단계` 값 유지, `✅ 출고 완료` 매출 합산·연결된 2번 상품(A002) 비움, `🧹 완료 내역 비우기`, `🗑️ 매출 초기화`, `🗑 삭제`, 태국어·영어 3탭 폼 번역),
3개 언어, 가로 넘침 0, 콘솔/페이지 에러 0, 금지 문구 0건, Firestore 새 경로 저장·기존 `shops/dream` 무변경.

---

## 변경 이력

- **v5 (2026-12-17)** — 3번 탭 **🚚 당근 출고 v2** (확정 시안 `work/_karrot_kship_v2_preview` 그대로): 사진 2장(① 상품 사진 / ② 수거 정보) → AI가 **품번까지 5칸**(품번 `A013` · 출고 날짜 `MM/DD` + SVG 달력 · 수거번호 · 상품명 · 판매금액) 자동 추출 → 고칠 곳만 고치고 `📋 출고지시서 만들기` → 지시서 카드(1번 상품 사진 썸네일 · 품번 · 상품명 · 판매금액 · 크게 강조한 수거번호 · 출고 날짜 · `✅ 출고 완료` · `📤 카톡으로 보내기`) + 수거일별 묶음 → 완료 시 매출 합산·연결된 2번 상품 비움 그대로. 한·태·영 번역 추가, 달력은 이모지 대신 SVG, 390×844 가로 넘침 0. 로컬 검증 114개 통과. `sw` 캐시 **v4**.
- **v4 (2026-12-17)** — 요청 3건 반영: ① 1번 탭 **단계 축소**(화질·누끼·품번 스위치·`⚡ 1초 자동분할` 버튼 제거, 사진만 올리면 조용히 자동 분할, ① 사진 → ② 가단·총장·사이즈·품번 → ③ 상품 다운으로 올리기), ② 2번 탭 **콤팩트 카드**(작은 썸네일 + 품번·가단·총장·사이즈 한 줄, 긴 AI 상세설명 제거, `📋 복사`·`⬇️ 다운`·`📤 카톡 공유`), ③ 3번 탭 **📅 달력 오류 수정**(📅 버튼 위에 투명 `input type=date`를 덮어 탭하면 네이티브 달력이 바로 열림). `sw` 캐시 v3.
- **v3 (2026-12-17)** — 기존 `dream-karrot`(v29) 엔진 복사 기반으로 재구축. 타사 거래처 기능 100% 제거, 3탭(📸 촬영·분할 / 📥 상품 다운 / 🚚 당근 출고), `tools/build_from_v29.py` 재빌드 체계 도입, `sw` 캐시 v2.
- v1 (2026-12-17) — 독립 구현 1차 배포(이후 v3로 교체).
