/* 🥕 드림 당근셀러 — 서비스 워커
   앱 껍데기(index.html · manifest · 아이콘)를 캐시해 오프라인에서도 열린다.
   · 화면 이동(navigation): 네트워크 우선 → 실패하면 캐시(index.html)
   · 그 밖의 정적 파일: 캐시 우선 → 없으면 네트워크(받으면 캐시에 저장)
   사진·상품 데이터는 폰(localStorage)과 새 저장소 경로(shops/dream-karrot-only)에 있다.
   바깥 오리진(Firebase·OpenAI) 요청은 이 워커가 건드리지 않는다. */
const CACHE = 'dream-karrot-only-v14';   /* v14: 다중 셀러 — 로그인(이름/ID + 4~8자리 전용 비번) · 셀러별 shopId(shops/seller_*)·로컬 키 완전 분리 · 사장님(👑) 셀러 추가/비번 수정/이 셀러 화면 보기 · 기존 김민태(4545·B) 저장소 유지
   v13: 새 기기 첫 입장 때 원격 meta.nextNo 덮어쓰기 방지 — 첫 원격 meta 스냅샷 전 pushMeta 차단 · 기본값/더 작은 번호로 덮어쓰기 금지
   v12: 분할 엔진 — 정중앙 분할 대신 '디테일 2컷 / 상하 2컷' 라운드 카드 콜라주(흰 여백·간격 42px · 라운드 42px · 은은한 그림자·1px 테두리 · 카드 우측 하단 부위 라벨 알약) · v37 9컷 구성(메인 → 주요마크 확대 → 상하 2컷 → 디테일 2컷 → 확대 → 뒷면 → 원단 확대 → 소매 확대 → 마지막 컷, 1~4장 7컷 · 5장 8컷 · 6장 9컷) · 한·태·영 라벨
   v11: 1번 탭 '연속 카메라' — 풀스크린 getUserMedia 카메라로 여러 장 연속 촬영(최대 6장 · 썸네일 ✕ 삭제 · 🔄 전/후면 · ⚡ 토치) → 완료 시 addFiles() 일괄 추가 · 📷 기본 카메라 1장 보조 버튼 유지
   v10: 🔍 렌즈 403 해결 — 구글 렌즈 업로드를 Origin: null 인 sandbox iframe 안에서 새 탭으로 보낸다(구글 303 → google.com/search?…&udm=26)
   v9: 2번 탭(업로드·공유) 최신 카드 — 한 줄 고정 툴바(전체선택·상품명 검색·삭제) · 오늘 올린 것 모두 선택 · 8/9컷 격자(드래그 순서 변경·눌러서 삭제) · +사진 추가 · 🤖 AI 재분석 · ✨ AI 모델샷(자동·남·여·키즈) · 상품명 옆 🔍 렌즈(1·메인 사진으로 구글 렌즈 검색) · 가단·총장·사이즈·가격 4칸 한 줄(가격 크게) · ⬇️ 전체 저장 · 📤 카톡 공유 (한·태·영)
   v8: 3번 탭 [오늘만 체크] — 출고 날짜가 오늘인 지시서만 체크/해제 */
const ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icon-180.png',
  './icon-192.png',
  './icon-512.png',
  './NotoSansThai.ttf'
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(ASSETS))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;

  let url;
  try { url = new URL(req.url); } catch (err) { return; }
  if (url.origin !== self.location.origin) return;   // 바깥 요청은 건드리지 않음

  if (req.mode === 'navigate') {
    e.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put('./index.html', copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match('./index.html').then((hit) => hit || caches.match('./')))
    );
    return;
  }

  e.respondWith(
    caches.match(req).then((hit) => {
      if (hit) return hit;
      return fetch(req).then((res) => {
        if (res && res.ok && res.type === 'basic') {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      }).catch(() => hit);
    })
  );
});

/* 앱에서 '새로고침'을 요청하면 즉시 새 버전으로 */
self.addEventListener('message', (e) => {
  if (e.data === 'skip-waiting') self.skipWaiting();
});
