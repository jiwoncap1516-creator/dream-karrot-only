# 🥕 드림 당근셀러 (`dream-karrot-only`)

위탁 판매자 전용 당근 앱 — **사진 분할 → 상품 다운 → 당근 출고지시서·매출**.
기존 매장용 `dream-karrot`(v29)의 **분할·AI 분석·다운/공유 엔진을 그대로 복사**해 타사 거래처(매장 외 거래처) 기능은 전부 덜어낸
**3탭 앱**입니다. 저장소·Firestore 경로·로컬 저장 키가 매장 앱과 100% 분리돼 있습니다.

- 배포 주소: https://jiwoncap1516-creator.github.io/dream-karrot-only/
- 저장소: https://github.com/jiwoncap1516-creator/dream-karrot-only (public · GitHub Pages `main` / 루트)
- 테마: 딥 에메랄드/포레스트 그린(`#146C43` → `#0F5132`) 헤더 + 웜 화이트/크림(`#FBF7F0`) 배경 + 당근 오렌지(`#FF6F0F`) 포인트
- PWA: `manifest.webmanifest`, `sw.js`, `icon-180.png` · `icon-192.png` · `icon-512.png`, 아이폰 홈 화면 추가 안내 배너
- 3개 언어: 한국어 · ไทย · EN (`tr()`/`T()` 사전 방식 — 매장 앱과 같은 구조)

## v15 — 🔒 전앱 화면·입력·사진 유지 (출고지시서 사진 2장 초안 IndexedDB · 화면·스크롤 복원)

- **3번 탭 출고지시서 만들기**: 올리던 사진 2장 초안을 `IndexedDB(dkonly_capture_draft · kv 'ks_photos')`에, 품번·날짜·수거번호·상품명·금액을 `localStorage(dkonly_ks_v1 · photos:[])`에 저장(5MB 한계 우회) → 새로고침·앱 전환 뒤 **만들기 화면·사진·입력 그대로** · 지시서 저장/취소 때만 비움
- **보던 탭**(기존) + **필터·검색어·탭별 스크롤**(`dkonly_ui_v1`, 150ms 디바운스 + pagehide/visibilitychange 즉시) 복원
- 1번 탭 글자+사진 초안(v24)·2번 탭 카드 입력 초안(v24)·셀러 로그인 세션(`dkonly_session_v1`) 유지 · 한·태·영 새 문구 없음

검사: `_test/v15/test_v15.py` **10/10** (로컬 목 Firestore · 390×844 · 사진 2장 첨부 → `page.reload()` → 로그인 안 튕김 · 같은 탭 · 사진 2장·입력 그대로)



---

## v14 (2026-12-20) — 👥 다중 셀러 · 개인별 전용 비번(4~8자리) · 셀러별 데이터 완전 분리 · 사장님 셀러 관리

승인 시안(`work/_seller_multi_preview/preview_seller_login.png` · `preview_owner_seller_mgr.png`) 그대로 `드림 당근셀러`에 **다중 셀러(개인별 ID + 4~8자리 전용 비밀번호 · 셀러별 데이터 완전 분리 · 사장님 셀러 추가/관리)** 기능을 붙였습니다.

- **셀러 로그인 화면** — ① `셀러 이름 또는 ID`(예: `허중무`) + ② `전용 비밀번호`(숫자 **4~8자리** · `maxlength="8"` · `inputmode="numeric"` · 👁 보기) → `[ 열기 ]`. 로그인 화면에는 사장님 PIN·다른 셀러·기본 비번을 전혀 보여 주지 않습니다(화면 문구에 `3535`·`4545`·`김민태` 없음).
  - 마지막 로그인은 이 폰에 기억(`localStorage dkonly_session_v1` — 비번·타 셀러 정보는 저장하지 않음)되고 새로고침·재진입 시 그 셀러 화면으로 바로 열립니다. `⋯ 더보기 · 설정 → 🚪 나가기 · 다른 셀러 로그인`으로 세션을 지우고 로그인 화면으로 돌아갑니다.
  - **기존 사용자 호환** — 이름 없이 `4545`만 넣거나 `김민태`+`4545`로 들어오면 기존 `shops/dream-karrot-only` 장부(품번 접두사 `B` · 기존 상품·`meta.nextNo` 그대로)가 열립니다. 사장님 PIN `3535`는 이름 없이/이름과 함께 넣어도 사장님 **셀러 관리** 화면으로 들어갑니다.
  - 잘못된 이름/비번은 `이름 또는 비밀번호가 맞지 않아요` 하나로만 안내합니다. 4자리 미만은 입력 단계에서 안내합니다.
- **셀러별 데이터 완전 분리 (Firestore + 로컬)**
  - 사장님 레지스트리: `shops/dream-karrot-only/config/sellers` — 문서 1개에 `sellers: [{ id, name, pin, pinHash, prefix, shopId, createdAt, active }]` (`pinHash`는 `v14_…` 해시로 로그인 확인, `pin`은 사장님 화면 표시용). 문서가 없어도 **김민태**(기본 `4545` · 품번 `B` · `shopId dream-karrot-only`)가 기본으로 있으며, 셀러 로그인만으로는 레지스트리 문서를 쓰지 않습니다.
  - 새 셀러를 추가하면 그 셀러 전용 `shopId = seller_{접두사 소문자}_{id}` (예: `shops/seller_c_s…`)가 생기고 `items · meta/main · share · share/{id}/photos · dispatches · done · sales/main` 등 모든 Firestore 경로가 그 `shopId`로만 읽고 씁니다.
  - 로컬도 분리 — 김민태는 기존 `dkonly_*` 키/`dkonly_photos` IndexedDB 그대로, 새 셀러는 `dkonly_items_v1__<sellerId>` · `dkonly_meta_v1__<sellerId>` · `dkonly_ks_v1__<sellerId>` · `dkonly_tab_v1__<sellerId>` · IndexedDB `dkonly_photos__<sellerId>` · `dkonly_capture_draft__<sellerId>` 전용 키를 씁니다. 다른 셀러 장부는 화면·로컬·Firestore 요청 어디에도 나타나지 않습니다.
  - 새 셀러의 기본 품번은 `{접두사}001` (허중무 → `C001`). v13의 새 기기 `meta.nextNo` 덮어쓰기 방지(첫 원격 meta 스냅샷 전 `pushMeta` 차단 · 기본값/더 작은 번호 차단)가 모든 셀러 `shopId`에 그대로 적용됩니다.
- **사장님 셀러 관리 (PIN `3535` → 👑 사장님)** — `셀러 관리` 화면: 등록된 셀러 카드(이름 · 품번 접두사 · 상품 건수 · 🔑 비번 · `[ 이 셀러 화면 보기 ]` · `[ 비번 수정 ]`) · `＋ 새 셀러 추가`(셀러 이름 · 전용 비번 4~8자리 · 품번 접두사 → `[ ✅ 셀러 추가하기 ]` 즉시 등록·그 비번으로 로그인 가능) · `[ 비번 수정 ]`(4~8자리 입력 · 저장/취소).
  - `이 셀러 화면 보기` → 그 셀러의 `shopId` 장부로 전환(헤더에 `← 셀러 관리` 바 + `허중무 미리보기 · 품번 C`), `← 셀러 관리`로 사장님 화면 복귀. `⋯ 더보기`에도 `셀러 관리로 돌아가기` · `나가기`가 있습니다.
  - 검증: 이름 중복 · 품번 접두사 중복 · 사장님 PIN(`3535`)을 셀러 비번으로 쓰기 · 접두사 형식(영문/숫자 1~2자)은 거부합니다.
  - 사장님 화면에서도 `3535`는 표시하지 않으며, 셀러 모드에서는 사장님 관리 데이터·타 셀러 목록을 렌더링하지 않습니다(로그인 확인 때만 `config/sellers`를 읽고 성공한 셀러의 정보만 세션에 남김).
- `sw.js` 캐시 `dream-karrot-only-v14`.
- 검증:
```bash
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_v14_multi_seller.py   # 로컬 모사 Firestore — 106/106
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_v14_readonly.py         # 라이브 읽기 전용
```
  - `test_v14_multi_seller.py`는 v13의 새 폰 `meta.nextNo` 회귀(D1~D6: 원격 `C005`/`B008` 유지 · 더 작은 번호 차단 · 스냅샷 지연 중 큰 번호 저장 · 다른 폰 번호 따라오기)와 390px/320px 넘침 0 · 콘솔 오류 0을 포함합니다. 로그인 화면이 생기기 전 기준인 `test_v13_meta_new_device.py`는 v14 테스트로 대체됩니다.
  - 스크린샷: `_test/shots/v14_login_390.png` · `v14_login_320.png` · `v14_owner_mgr_390.png` · `v14_owner_mgr_edit_390.png` · `v14_owner_view_heo_390.png` · `v14_seller_heo_390.png` · `v14_owner_mgr_3_390.png`

---

## v13 (2026-12-20) — 새 폰 첫 입장 때 원격 meta.nextNo 덮어쓰기 수정

새 기기(빈 localStorage)에서 처음 입장하면 첫 원격 `meta` 스냅샷을 받기 전에 `pushMeta()`가 실행돼 공용 저장소의 `meta.nextNo`(예: `B008`)를 이 폰의 기본값으로 덮어쓰던 버그를 고쳤습니다. 첫 원격 meta 스냅샷이 확인되기 전에는 `pushMeta()`가 쓰지 않고, 시작 기본값이나 원격보다 작은 번호로는 덮어쓰지 않습니다. 원격 번호를 받으면 자동으로 채워져 있던 1번 탭 품번 칸도 새 번호로 맞춥니다.

- `sw.js` 캐시 `dream-karrot-only-v13`.
- 검사: `python _test/test_v13_meta_new_device.py` (로컬 모사 Firestore, 운영 요청 0건, 21/21 통과. 수정 전 v12 소스에서는 `B008`→`A001`로 덮어쓰는 것을 재현).

---

## v12 (2026-12-19) — ✂️ 분할 엔진 '디테일 2컷 / 상하 2컷' 라운드 카드 콜라주

지원님이 승인한 시안(`work/_karrot_split_preview/preview_1_collage_modal.png` · `preview_2_before_after_grid.png` · `README.md`)대로 1번 탭 분할 엔진을 **서로 다른 부위 2컷 라운드 카드 콜라주**로 개편했습니다. `드림 당근·번장 v43`과 같은 v37 9컷 구성·같은 시안 수치를 씁니다(번장/피클 요소 없음).

- **v37 9컷 구성** — 메인(fit) → 주요마크 확대 → **상하 2컷** → **디테일 2컷** → 확대 → 뒷면 → 원단 확대 → 소매 확대 → 마지막 컷(fit 아님, 전폭 확대 crop). 컷 수는 기존과 같습니다: 1~4장 7컷 · 5장 8컷 · 6장 이상 9컷 (7·8컷은 뒤쪽 확대 컷을 빼고 마지막 컷은 그대로). 마지막 컷 우측 하단 품번 스탬프(`stampCut`)는 **기존대로 마지막 컷에만**.
- **상하 2컷(3번, `splitH`)** — 위 카드: 넥라인·후드(어깨) 줌인 `{x0:.51,y0:.08,x1:.90,y1:.27}` · 아래 카드: 주머니·밑단 줌인 `{x0:.51,y0:.65,x1:.98,y1:.88}` · 카드 라벨 `넥라인 · 후드` / `주머니 · 밑단`
- **디테일 2컷(4번, `splitV`)** — 왼쪽 카드: 넥라인·후드끈(상단·가슴) 줌인 `{x0:.21,y0:.025,x1:.50,y1:.63}` · 오른쪽 카드: 로고·주머니·밑단·소매 줌인 `{x0:.57,y0:.23,x1:.94,y1:.99}` · 카드 라벨 `넥라인 · 후드끈` / `로고 · 주머니 · 밑단`
- **카드 스타일(`drawSplit` · `V43_COLLAGE`)** — 흰 바탕(`#ffffff`) · 바깥 여백 42px · 카드 간격 42px · 라운드 모서리 42px (1080×1440 기준, 720×960이면 28px로 비례) · 은은한 그림자(`rgba(24,18,12,.24)` blur 14 · y 8) · 1px 반투명 테두리(`rgba(20,16,12,.13)`) · 각 카드 우측 하단 반투명 라벨 알약(`rgba(22,18,15,.70)` · 1080에서 30px Bold · 현재 앱 언어 `T(label)`로 구워 넣음). 정중앙을 그대로 가르는 흰 선 분할이 아니라, 같은 원본의 **서로 다른 영역 두 곳**을 cover로 꽉 채워 줌인합니다.
- **라벨 · 번역** — `좌우 분할` → `디테일 2컷`, `상하 분할` → `상하 2컷`. `V37_LABELS` · `V37_MID` · `AI_DETAIL_LB` · `V37_LABEL_ALIAS`(저장된 옛 라벨 변환) · `DICT_V12`(th/en 6키: `디테일 2컷`=ดีเทล 2 ภาพ/Detail 2-up · `상하 2컷`=บน-ล่าง 2 ภาพ/Top/bottom 2-up · 카드 알약 4개) 반영. 2번 탭 격자 라벨 `.v37-cutlb`는 긴 번역에서 줄바꿈(keep-all), 크게 보기 모달 캡션 `.v38-zcap`은 힌트 줄이 다음 줄로 내려가며 EN·320px에서도 글자 잘림 0.
- 1번 탭 분할 미리보기 라벨도 새 순서(`메인 · 주요마크 확대 · 상하 2컷 · 디테일 2컷 · 확대 · 뒷면 · 마지막 컷`)로 표시되고, 2번 탭 카드 격자·크게 보기 모달 캡션(`4번 · 디테일 2컷` / `3번 · 상하 2컷`)도 같은 이름을 씁니다. 1·3번 탭의 다른 기능(연속 카메라 · 달력 · 출고지시서)은 그대로입니다.
- `sw.js` 캐시 `dream-karrot-only-v12`.
- 검증:
```bash
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_v12_detail_collage.py  # 로컬 126/126
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_v12_readonly.py        # 라이브 읽기 전용
```

---

## v11 (2026-12-19) — 📸 1번 탭 '연속 카메라'

승인 시안(`work/_karrot_cam_preview/preview_1_tab1_cam_btn.png` · `preview_2_continuous_cam_modal.png`) 대로 **1번 탭 '① 사진'**에 연속 카메라를 붙였습니다(음성 입력은 이 앱에 없으므로 제외).

- **📸 연속 카메라 / 여러 장 바로 찍기** 버튼(기존 `카메라로 찍기` 자리 · 주황 강조 · 높이 98px) + 옆에 `🖼️ 앨범에서 여러 장` 유지
- 그 아래 점선 보조 버튼 **`📷 기본 카메라로 한 장만 찍기`** — 기존 `#stCam`(`capture="environment"`) 연결 그대로
- **풀스크린 연속 촬영 카메라 모달** (`#camModal`, `getUserMedia` · `facingMode: { ideal: activeFacing }` · 1920×1920 · `audio:false`)
  · 상단 `✕ 닫기` · `● 연속 촬영 · N장` 배지 · `⚡ 자동`(지원 기기 `torch` 토글 · 켜면 `⚡ 켬`)
  · 중앙 `<video>` 실시간 미리보기 + 은은한 가이드 프레임(모서리 브래킷 · 3분할 · `옷 전체가 프레임 안에 들어오게 맞춰 주세요`)
  · 하단 `찍은 사진 N장` · `최대 N장`(남은 자리 = `MAX_PHOTOS` 6 − 이미 올린 사진 수) · 찍은 사진 썸네일(각 `✕` 삭제 · 1 정면 / 2 뒷면 / 3+ 디테일) · `🔄 전환`(전/후면 · 후면은 좌우 반전) · 큰 원형 셔터(깜빡임 피드백 + `<canvas>` JPEG 0.92 캡처) · 오른쪽 초록 `✅ 완료 (N장)`
  · `✅ 완료` → 모달 닫고 스트림 트랙 전부 `stop()` → 찍은 사진을 `File[]` 로 묶어 기존 `addFiles(files)` 에 넘겨 1번 탭에 일괄 추가(자동 분할까지 그대로) · `✕ 닫기`·뒤로가기·탭 이동·`pagehide` 시 트랙 정리
  · 카메라 권한 거부·미지원 브라우저는 안내 토스트 후 기존 기본 카메라(`#stCam.click()`)로 안전 폴백
- 한·태·영 번역 키 27개 추가(DICT 1113/1113) · 390×844·320px 가로 넘침/글자 잘림/겹침 0건 · 번장/피클 금지 문구 0건
- `sw.js` 캐시 `dream-karrot-only-v11`.
- 검증:
```bash
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_v11_continuous_cam.py  # 로컬 135/135 (getUserMedia 모사)
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_v11_readonly.py        # 라이브 읽기 전용
```

---

## v10 (2026-12-19) — 🔍 렌즈 403 해결 (sandbox iframe · Origin: null)

v9의 2번 탭 `🔍 렌즈` 버튼이 실제 브라우저에서 `https://lens.google.com/v3/upload` **HTTP 403 (Forbidden)** 으로 막히던 문제를 고쳤습니다.

- 원인: 페이지(`https://jiwoncap1516-creator.github.io`)에서 form 을 바로 POST 하면 브라우저가 `Origin: https://jiwoncap1516-creator.github.io` 를 붙이고, 구글 렌즈 업로드가 그 Origin 을 403 으로 거절합니다. Origin 이 없거나 `null` 이면 303 → `https://www.google.com/search?vsrid=…&udm=26` 으로 넘어갑니다.
- 해결: `allow-same-origin` 없이 sandbox 된 `srcdoc` iframe(`sandbox="allow-forms allow-scripts allow-popups allow-popups-to-escape-sandbox"`, `referrerpolicy="no-referrer"`) 안에서 form 을 POST 합니다. opaque origin 이라 브라우저가 `Origin: null` 로 보내고 Referer 도 없습니다 → 구글 303 → 새 탭(sandbox 밖)이 렌즈 결과 URL(`google.com/search?...&udm=26`)을 엽니다. 사진 data URL 은 `postMessage` 로만 iframe 에 넘기고, 업로드가 끝나면 iframe 을 치웁니다. 공개 https 주소 사진은 그대로 `lens.google.com/uploadbyurl?url=…`.
- sw.js 캐시 `dream-karrot-only-v10`.
- 검증:
```bash
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_v10_lens_origin_null.py  # 로컬 91/91
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/lens_e2e_real_v10.py         # 실제 구글 8/8
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_v10_readonly.py     # 라이브 읽기 전용
```

---

## v9 (2026-12-19) — 2번 탭(업로드·공유) 최신화 + 🔍 렌즈 + 4칸 가격

승인 시안 `work/_karrot_lens_preview/preview_seller_tab2_lens_4col.png` 대로 **2번 탭만** `work/dream-karrot-pwa` v37~v40 카드 구조로 최신화했습니다(1·3번 탭과 `meta.nextNo` 셀러 품번 `B` 체계는 그대로).

- 하단 탭 이름: `찍기·분할` · `업로드·공유` · `당근 출고` (3개 유지 · 매장 `shops/dream`·번개장터·피클 요소 없음)
- **상단 고정 1줄 툴바**(헤더 바로 아래 sticky): `☑️ 전체선택` · `🔍 상품명 검색` · `🗑 삭제` · `☑️ 오늘 올린 것 모두 선택` · 필터 `미업로드 / 업로드 완료 / 전체` · 선택 시 일괄 바(`✅ 업로드 완료` · `🗑 삭제`)
- **8컷/9컷 격자**: `1 · 메인`(2×2 · 품번 스탬프) + 2~7컷 + `마지막 컷`(전폭) · 핸들 **드래그로 순서 변경** · 컷을 누르면 크게 보기 → **`🗑️ 이 사진 삭제`** · `+ 사진 추가`
- **상품명 줄 오른쪽 `🔍 렌즈` 버튼** — 그 카드의 `1 · 메인` 정면 사진으로 구글 렌즈 검색을 새 탭에 연다
  · 사진이 공개 `https://` 주소면 `https://lens.google.com/uploadbyurl?url=...` 를 열고,
    이 앱 사진은 Firestore에 `data:image/...` 로만 있어서(공개 URL 없음) 구글 렌즈 업로드(`https://lens.google.com/v3/upload`, POST multipart `encoded_image`)로 사진 파일을 새 탭에 그대로 보낸다(제3의 이미지 호스팅을 거치지 않음)
- **`가단 · 총장 · 사이즈 · 가격` 4칸 한 줄** — 가격 칸은 넓고 크게(약 1.68배·높이 46px·숫자 17px·주황 테두리), 기존 하단 가격 줄 삭제 · 입력 즉시 자동 저장(300ms · 알트탭/숨김 시 즉시 전송 · 이 폰 임시저장 `dkonly_share_draft_v1`)
- `내용 AI` · `🤖 AI 재분석` · `✨ AI 모델샷`(자동(옷분위기)·남·여·키즈 → `+ 메인에 추가`) · 카드 맨 아래 `⬇️ 전체 저장` · `📤 카톡 공유`
- 한·영·태 번역(DICT) 미번역 0건 · 390×844·320px 가로 넘침/글자 잘림/겹침 0건 · 번장/피클 금지 문구 0건
- ⚠️ v9 는 `index.html` 을 직접 고쳤습니다 — `tools/build_from_v29.py` 는 v29 스냅샷 기준이라 다시 돌리면 v9 2번 탭이 되돌아갑니다.

검증:
```bash
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_v9_tab2_lens.py   # 로컬 목 — 89개
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_v9_tab2_readonly.py # 라이브 읽기 전용
```

---

## 3탭 흐름

| 탭 | 이름 | 하는 일 |
|---|---|---|
| 1 | 📸 **촬영·분할** | **3단계로 축소** — ① 사진 촬영/앨범(최대 6장) → ② `가단 · 총장 · 사이즈 · 품번` 입력 → ③ **`📥 상품 다운으로 올리기`**. 사진을 올리면 **백그라운드에서 조용히 자동 분할**(1~4장 7컷 · 5장 8컷 · 6장 9컷, 마지막 컷 품번 스탬프)되고, 화면에는 분할컷 미리보기만 깔끔히 보입니다. 화질 셀렉트·누끼 스위치·`⚡ 1초 자동분할` 버튼은 화면에서 없앴습니다(720·품번 스탬프 ON·누끼 OFF 고정) |
| 2 | 📥 **상품 다운** | **콤팩트 카드** — 작은 썸네일 스트립 + `품번 · 가단·총장·사이즈` 한 줄(긴 AI 상세설명 덩어리 없음) → 카드마다 **`📋 복사`(품번·상품명·가단/총장/사이즈 짧게) · `⬇️ 다운` · `📤 카톡 공유`** / 상단 **`📥 전체 한 번에 다운` · `💬 카톡 공유`** · 전체 선택 · 검색 · 사진 크게 보기(◀ ▶) |
| 3 | 🚚 **당근 출고** | **v7 — 탭에 들어가면 `[📋 출고지시서]`를 누르지 않아도 전체 출고지시서 목록(`list`)이 바로 보입니다**(기본값 `sub:'list'` · 예전 폰에 `sub:'make'`로 저장돼 있어도 새로고침하면 목록으로 시작 · 폼에 넣던 내용은 그대로) / **v4 (날짜별 분류 · 자체 매출 집계 · 📊 매출확인 · ✏️ 수정/🗑️ 삭제/↩️ 복구)** — 상단에 **큼직한 2칸 전환 바 `[📝 출고지시서 만들기]` | `[📋 출고지시서 (N건)]`** + **상단 집계 카드**(`오늘 출고 N건 · OOO원` / `전체 지시서 N건 · OOO원` — 이 앱 자기 지시서만, 오늘 = KST 오늘 `MM/DD` 와 `kdate` 정규화 매칭) + 작은 **`📊 매출확인`** 버튼. 만들기: **사진 2장(사진 1 · 사진 2 · 순서 상관없음)** 을 올리면 AI가 두 장을 모두 보고 **품번(`A013`) · 출고 날짜(`MM/DD` + 달력) · 수거번호 · 상품명 · 판매금액** 5칸을 채움 → `📋 출고지시서 만들기` → 지시서 목록은 **날짜(`MM/DD`)별로 묶어**(`12/18`, `12-18`, `12월 18일`, `2026-12-18`, `1218` 모두 한 키로 — 같은 날짜 그룹 중복 0) 날짜 헤더에 그 날 건수·소계 → 카드(**사진 2장 나란히** · **수거번호 크게** · **출고 날짜** · **품번 · 상품명 · 판매금액** + **`✏️ 수정` · `🗑️ 삭제`**) + **개별 체크 + 상단 일괄 바(`전체 선택` · `오늘만 체크` · `✅ 출고완료 (N건)` · `↩️ 복구`)** → 출고완료하면 목록에서 빠지고 **출고완료 매출 이력(`done`)으로 저장**, `↩️ 복구`로 되돌림. **📊 매출확인**을 누르면 모달에서 **날마다 매출**(날짜별 건수·금액·사진·품명·금액)과 **기간조회 매출**(시작일~종료일 선택 즉시 총 건수·금액 총합·사진)을 봅니다 |

- 1번 탭은 **`가단·총장·사이즈·품번` 입력·저장 위주로 정리**했습니다(상품명·가격·멘트·판매글 칸 없음). 사진을 모두 지우거나 `🧹 비우고 다음 상품`을 누르면 **`↩️ 방금 지운 사진 복구`** 로 되돌릴 수 있습니다.
- **2번 탭(상품 다운)** 카드에는 **`✏️ 수정`**(품번·상품명·가단·총장·사이즈) · **`🗑` 삭제** 가 있고, 삭제하면 상단 **`↩️ 복구`** 버튼이 나타나 같은 id로 상품 문서·사진 문서를 그대로 되살립니다.
- **3번 탭 📊 매출확인** 은 상단 집계 줄 오른쪽의 작은 버튼입니다. `ks.done`(출고완료 매출 이력, Firestore `shops/dream-karrot-only/done`)만 사용해 **날마다 매출**(날짜별 건수·금액 총합 + 사진·품명·금액 개별 건)과 **기간조회 매출**(시작일~종료일 → 즉시 총 건수·금액 총합·사진 금액)을 보여 줍니다. 다른 앱 매장 매출과 섞이지 않습니다.
- **날짜 표준화** — `ksNormDate()` 가 `12/18` · `12-18` · `12.18` · `12월 18일` · `2026-12-18` · `2026년 12월 18일` · `20261218` · `1218` 을 모두 `MM/DD` 로 바꾸고, `ksDateGroups()` 가 그 키 하나로 묶습니다(같은 날짜 그룹 중복 없음). 날짜가 비면 `날짜 없음` 그룹으로 모읍니다.
- 상품명·상세설명은 1번에서 **`📥 상품 다운으로 올리기`**를 누를 때 AI가 대표 3컷(전체 1 + 라벨·디테일 2, **1024px · `detail:'high'`**)으로 읽어 씁니다. 가격은 AI가 정하지 않습니다.
- **3번 탭 v4** — 카드는 **사진 2장 + 수거번호(크게) + 출고 날짜 + 품번·상품명·판매금액** 만 남긴 심플 카드에 **`✏️ 수정` · `🗑️ 삭제`** 버튼이 붙습니다. 카톡 보내기·수거일별 묶음·전단계·택배 크기/무게는 뺐습니다. 지운 것도 상단 `↩️ 복구`로 되돌아옵니다. 매출은 상단 **`📊 매출확인`** 모달(날마다·기간조회)이고, 지시서 목록 **아래 `✅ 매출 보기` 링크**의 완료 매출 화면도 그대로 있습니다(2칸 바는 그대로 유지).
- **사진은 순서를 정하지 않습니다** — 칸 이름이 `사진 1`·`사진 2`이고, 두 장을 한 번에 골라도 1·2번 칸에 자동으로 나뉘어 들어갑니다. AI 프롬프트가 "1번 칸이 상품 사진, 2번 칸이 수거 정보라는 보장이 없다"고 알려 주고 두 장을 모두 보고 품번·상품명·판매금액(상품 정보)과 수거번호·출고 날짜(수거 정보)를 가려냅니다.
- **📅 달력 버그 수정** — 숨은 `input type=date`에 `showPicker()`를 걸던 방식(iOS Safari·안드로이드 크롬에서 안 열림)을 버리고, `.dks-cal`(`position:relative`) 버튼 **바로 위에 `<input type="date" id="ksDatePick">`를 `position:absolute; inset:-2px; opacity:0`으로 덮어** 탭하면 브라우저 기본 달력이 100% 열리게 했습니다. 고른 날짜는 `change`로 `#ksKdate`(`MM/DD`)에 바로 들어갑니다.
- 요일 표시는 `12/17 (목)` 형식, 수거 날짜는 `1218`·`12-18`·`12월 18일`처럼 쳐도 `12/18`로 정리됩니다.

---

## 저장 · 동기화 (매장 앱과 100% 분리)

- Firestore 프로젝트: `dream-karrot-shop` (익명 로그인) — **경로만 분리, 같은 프로젝트**
- **새 데이터 경로**: `shops/dream-karrot-only/{items, share, share/{id}/photos, dispatches, done}`, `shops/dream-karrot-only/sales/main`, `shops/dream-karrot-only/meta/main`
  — 기존 매장 데이터 `shops/dream/**` 는 절대 건드리지 않습니다(코드에서 `SHOP = 'dream-karrot-only'` 한 곳으로 모아둠).
- 지시서 문서 필드: `no · img(사진 1) · img2(사진 2) · src(예전 한 장 기록) · name · price · kno · kdate · itemId · doneAt · createdAt · updatedAt`
  — **예전에 한 장만 저장된 기록(`src`)도 그대로 읽어 표시**합니다(새 기록은 `img`·`img2`).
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
   # 이 앱(v6)은 v29 원본 스냅샷으로 빌드했다 — 원본 저장소의 v29 커밋에서 파일을 꺼내 쓰려면:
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
| `_test/test_app.py` | 로컬 Playwright 검증(390×844·320px · ko/th/en · OpenAI만 목 · **Firestore는 읽기만 — 쓰기 채널 차단**) |
| `_test/live_check.py` | 라이브 URL **읽기 전용** 검증 (Firestore `/Write/channel` 차단 · 앞뒤 데이터 대조) |
| `_test/make_fixtures.py` | 테스트용 사진 픽스처(옷 사진 6장 · 판매 캡처 2장 · 3번 탭 v2 사진 2장 `ks_product.jpg`·`ks_pickup.jpg`) |

## 검증 실행

```bash
# v8 오늘만 체크 (로컬 · Firestore 읽기만 + 쓰기 채널 차단 · 42개 통과)
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_today_only_v8.py
# 라이브 읽기 전용 (v8)
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_today_only_v8.py
# 예전 전체 회귀 스크립트 (v7 이전 라이브 B006 지시서를 전제로 만든 것 — 지금은 B006이 출고완료(done)로 옮겨져 그 전제가 깨져 있음)
# LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/test_app.py
# LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 work/dream-karrot-only-pwa/_test/live_check.py
```

로컬 검증 항목(v8 · `_test/test_today_only_v8.py` 42개 통과 · 2026-12-18):
- **`오늘만 체크`** — `전체 선택` 바로 옆 같은 줄·같은 모양 체크박스. 누르면 **출고 날짜가 KST 오늘(`MM/DD`)인 지시서만** 체크(내일·모레·날짜 없음 건은 그대로), 다시 누르면 오늘 건만 해제, 내일 건을 개별 체크해 둬도 보존. 개별 체크·전체 선택과 상태 동기화(`aria-checked` true/mixed), 오늘 건이 없으면 잠금(disabled). `✅ 출고완료`·`↩️ 복구`도 그대로 동작. 한·태·영 · 390·320px 넘침 0 · 콘솔 에러 0

로컬 검증 항목(129개 통과 · 2026-12-18 v7):
- **3번 탭 첫 화면 = 📋 출고지시서 목록** — 탭에 들어가면 `[📋 출고지시서]`를 누르지 않아도 전체 지시서가 바로 보이고, 목록 칸이 켜져 있음. 예전 폰 저장(`sub:'make'`)으로 새로고침해도 목록으로 시작하며 폼에 넣던 내용은 남아 있음
- **상단 집계** — `오늘 출고 N건 · OOO원`(KST 오늘 `MM/DD` 정규화 매칭) / `전체 지시서 N건 · OOO원` — 이 앱 자기 지시서만, 만들기·지시서 화면 상단에 큼직하게
- **날짜별 묶음** — `12/18`·`12-18`·`12월 18일`·`2026-12-18`·`12.18`·`1218`·`2026년 12월 18일`·`20261218`·`2026/12/18` 9가지 표기가 한 그룹(중복 0건), 날짜 헤더 `N건 · OOO원` = 카드 금액 합, 오늘 배지, 오름차순 정렬
- **📊 매출확인** — 출고완료 후 전체 건수·금액, 날마다 매출(12/19·12/18 건수·금액·사진·품명), 기간조회(기본 이번 달 1일~오늘, 12/19 하루, 12/18~12/19, 시작일>종료일 안내)가 즉시 갱신
- **✏️ 수정** — 카드의 `✏️ 수정` → 기존 5칸·사진 2장 → 고쳐서 저장(새 건 안 늘고 같은 지시서 고침, 집계·소계 갱신), 취소
- **🗑️ 삭제 / ↩️ 복구** — 출고완료 일괄 → 완료 이력 저장(사진 2장) → 복구, 삭제 → 복구, 빈 목록의 `↩️ 방금 N건 복구`
- **2번 탭** — `✏️ 수정`(품번·상품명·가단·총장·사이즈 → `shops/dream-karrot-only/share/{id}` merge 저장) · `🗑` 삭제(상품·사진 문서) → **`↩️ 복구`**(같은 id 되살림)
- **1번 탭** — 사진 모두 지우기 → **`↩️ 방금 지운 사진 복구`**
- 한·태·영 번역, 390px·320px 가로 넘침 0, 콘솔·페이지 에러 0, **Firestore 쓰기 0건(차단)**·운영 데이터 앞뒤 동일, localStorage 전부 `dkonly_*` · Firestore 경로 `shops/dream-karrot-only` 만

---

## 변경 이력

- **v8 (2026-12-18)** — 3번 탭 🚚 당근 출고 일괄 바의 **`전체 선택` 바로 옆에 `오늘만 체크`** 체크박스를 붙였습니다("전체선택 옆에 오늘만체크 표시도 해놔줘 — 내일꺼 출고지시서가 사라짐"). 출고 날짜가 **KST 오늘인 지시서만** 체크/해제하고 다른 날짜(내일 등) 건은 건드리지 않아, 오늘 출고분만 골라 `✅ 출고완료`로 넘길 수 있습니다. 기존 화면·버튼·집계·날짜 묶음은 그대로. 로컬 검증 42개 통과 · `sw` 캐시 **v8**.

- **v7 (2026-12-18)** — 3번 탭 🚚 당근 출고에 들어가면 `[📋 출고지시서]`를 누르지 않아도 **전체 출고지시서 목록이 기본으로 보입니다**(`ks.sub` 기본값 `'make'` → `'list'`). 이전 버전이 `sub:'make'`로 저장해 둔 폰도 새로고침하면 바로 목록으로 시작하고, 만들기 폼에 넣던 내용은 그대로 남습니다. 그 밖의 v6 기능(2칸 바·집계 카드·날짜별 묶음·수정/삭제/복구·📊 매출확인·다국어·저장 경로 분리)은 그대로. 로컬 검증 129개 통과 · `sw` 캐시 **v7**.

- **v6 (2026-12-18 · 3번 탭 v4)** — ① 상단 집계 카드(오늘 출고 N건·OOO원 / 전체 지시서 N건·OOO원, KST 오늘 `MM/DD`) ② 출고지시서 **날짜(`MM/DD`)별 묶음**(표준 키 하나로 합쳐 중복 0, 헤더에 건수·소계) ③ 카드마다 **`✏️ 수정` · `🗑️ 삭제`** + `↩️ 복구` ④ 상단 작은 **`📊 매출확인`** 모달 — 출고완료 매출 이력(`done`) **날마다 매출**·**기간조회 매출**(시작일~종료일 즉시 합계·사진) ⑤ 2번 탭 **✏️ 수정·🗑 삭제→↩️ 복구**, 1번 탭 **↩️ 사진 복구** ⑥ 카드·숫자·버튼 큼직하게. 로컬 검증 124개 통과 · `sw` 캐시 **v6**.

- **v5 (2026-12-17 · 3번 탭 v3)** — 3번 탭 개편: ① 상단 **큼직한 2칸 전환 바** `[📝 출고지시서 만들기]` | `[📋 출고지시서 (N건)]` 항상 유지 ② **사진 2장 모두 저장·표시**(`img`·`img2`, 예전 `src` 한 장 기록 호환) · 카드에서 나란히 + 탭하면 크게 보기 ③ **카드 심플화**(사진 2장 · 수거번호 크게 · 출고 날짜 · 품번·상품명·판매금액만 — 카톡·수거일별 묶음·전단계 제거) ④ **개별 체크 + 전체 선택 + ✅ 출고완료 (N건) 일괄 + ↩️ 복구**(여러 번 되돌리기 가능) · 기존 Firestore 기록 그대로 동작 ⑤ **사진 순서 무관**(사진 1·사진 2, 두 장 한 번에 골라도 자동 배치, AI가 두 장을 모두 보고 5칸 추출) ⑥ 한·태·영 번역. 로컬 검증 88개 통과 · `sw` 캐시 **v5**.
- **v5 이전 (2026-12-17)** — 3번 탭 **🚚 당근 출고 v2** (확정 시안 `work/_karrot_kship_v2_preview` 그대로): 사진 2장(① 상품 사진 / ② 수거 정보) → AI가 **품번까지 5칸**(품번 `A013` · 출고 날짜 `MM/DD` + SVG 달력 · 수거번호 · 상품명 · 판매금액) 자동 추출 → 고칠 곳만 고치고 `📋 출고지시서 만들기` → 지시서 카드(1번 상품 사진 썸네일 · 품번 · 상품명 · 판매금액 · 크게 강조한 수거번호 · 출고 날짜 · `✅ 출고 완료` · `📤 카톡으로 보내기`) + 수거일별 묶음 → 완료 시 매출 합산·연결된 2번 상품 비움 그대로. 한·태·영 번역 추가, 달력은 이모지 대신 SVG, 390×844 가로 넘침 0. 로컬 검증 114개 통과. `sw` 캐시 **v4**.
- **v4 (2026-12-17)** — 요청 3건 반영: ① 1번 탭 **단계 축소**(화질·누끼·품번 스위치·`⚡ 1초 자동분할` 버튼 제거, 사진만 올리면 조용히 자동 분할, ① 사진 → ② 가단·총장·사이즈·품번 → ③ 상품 다운으로 올리기), ② 2번 탭 **콤팩트 카드**(작은 썸네일 + 품번·가단·총장·사이즈 한 줄, 긴 AI 상세설명 제거, `📋 복사`·`⬇️ 다운`·`📤 카톡 공유`), ③ 3번 탭 **📅 달력 오류 수정**(📅 버튼 위에 투명 `input type=date`를 덮어 탭하면 네이티브 달력이 바로 열림). `sw` 캐시 v3.
- **v3 (2026-12-17)** — 기존 `dream-karrot`(v29) 엔진 복사 기반으로 재구축. 타사 거래처 기능 100% 제거, 3탭(📸 촬영·분할 / 📥 상품 다운 / 🚚 당근 출고), `tools/build_from_v29.py` 재빌드 체계 도입, `sw` 캐시 v2.
- v1 (2026-12-17) — 독립 구현 1차 배포(이후 v3로 교체).
