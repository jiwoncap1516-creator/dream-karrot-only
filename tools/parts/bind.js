  /* ══════════════════ 이벤트 ══════════════════ */
  function bind() {
    /* 언어 전환 */
    Array.prototype.forEach.call(document.querySelectorAll('.langbar button'), function (b) {
      b.addEventListener('click', function () { setLang(b.getAttribute('data-lang')); });
    });
    /* 하단 탭 */
    Array.prototype.forEach.call(document.querySelectorAll('.tabs button'), function (b) {
      b.addEventListener('click', function () { setTab(b.getAttribute('data-tab')); });
    });

    /* 더보기 · 설정 */
    $('btnMore').addEventListener('click', function () { usageInfo(); paintAIKey(); openSheet('moreSheet'); });
    $('aiKeySave').addEventListener('click', saveAIKey);
    $('aiKeyDel').addEventListener('click', deleteAIKey);
    $('aiKeyInput').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); saveAIKey(); }
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-close]'), function (b) {
      b.addEventListener('click', function () { closeSheet(b.getAttribute('data-close')); });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.sheet'), function (s) {
      s.addEventListener('click', function (e) { if (e.target === s) closeSheet(s.id); });
    });
    $('zoomBox').addEventListener('click', function (e) {
      if (e.target === $('zoomBox')) { $('zoomBox').classList.remove('on'); zoomState.x = null; syncLock(); }
    });

    /* 사진 크게 보기 — ◀ 이전 / ▶ 다음 · 좌우로 밀어 넘기기 */
    $('zoomPrev').addEventListener('click', function () { shareZoomStep(-1); });
    $('zoomNext').addEventListener('click', function () { shareZoomStep(1); });
    (function () {
      var zimg = $('zoomImg'), sx = 0, sy = 0;
      zimg.addEventListener('touchstart', function (e) {
        if (!zoomState.x || !e.touches || !e.touches[0]) return;
        sx = e.touches[0].clientX; sy = e.touches[0].clientY;
      }, { passive: true });
      zimg.addEventListener('touchend', function (e) {
        if (!zoomState.x || !e.changedTouches || !e.changedTouches[0]) return;
        var dx = e.changedTouches[0].clientX - sx;
        var dy = e.changedTouches[0].clientY - sy;
        if (Math.abs(dx) > 44 && Math.abs(dx) > Math.abs(dy) * 1.4) shareZoomStep(dx < 0 ? 1 : -1);
      }, { passive: true });
    })();
    $('btnBackup').addEventListener('click', backup);
    $('btnRestore').addEventListener('click', function () { $('restoreFile').click(); });
    $('restoreFile').addEventListener('change', function () {
      var f = this.files && this.files[0];
      this.value = '';
      if (f) restoreFile(f);
    });
    $('btnWipe').addEventListener('click', wipeAll);
    $('btnInstall').addEventListener('click', function () {
      if (!deferredPrompt) { toast('크롬 ⋮ → 앱 설치를 눌러 주세요'); return; }
      deferredPrompt.prompt();
      var p = deferredPrompt;
      deferredPrompt = null;
      $('btnInstall').hidden = true;
      $('installHow').hidden = false;
      (p.userChoice || Promise.resolve({})).then(function (r) {
        toast(r && r.outcome === 'accepted' ? '설치 중… 홈 화면을 확인해 주세요' : '설치를 취소했어요');
      }, function () {});
    });

    /* 2번 탭 — 전체 선택 · 검색 · 전체 한 번에 다운 · 카톡 공유 */
    if ($('shSelAll')) $('shSelAll').addEventListener('click', shareSelAll);
    if ($('shDlAll')) $('shDlAll').addEventListener('click', function () { shareBulkDownload(this); });
    if ($('shShareAll')) $('shShareAll').addEventListener('click', shareBulkShare);
    var shQ = $('shQ');
    if (shQ) {
      var shQTimer = null;
      var paintShQClear = function () { var c = $('shQClear'); if (c) c.hidden = !shQ.value; };
      shQ.addEventListener('input', function () {
        state.shQ = shQ.value;
        paintShQClear();
        clearTimeout(shQTimer);
        shQTimer = setTimeout(function () { shQTimer = null; renderShare(true); }, 120);
      });
      paintShQClear();
      if ($('shQClear')) $('shQClear').addEventListener('click', function () {
        shQ.value = ''; state.shQ = ''; paintShQClear(); renderShare(true);
        try { shQ.focus(); } catch (e) {}
      });
    }

    /* 2번 탭 — ↩️ 복구 · ✏️ 수정 저장 */
    if ($('shUndo')) $('shUndo').addEventListener('click', function () { shareUndoDo(); });
    if ($('shEditSave')) $('shEditSave').addEventListener('click', function () { shareEditSubmit(); });

    /* 1번 탭 — 방금 지운·비운 사진 되돌리기(↩️ 복구) */
    var capUndo = null;
    function paintCapUndo() {
      var u = $('stUndo');
      if (!u) return;
      u.hidden = !capUndo;
      if (capUndo) u.textContent = T('↩️ 방금 지운 사진 복구 ({n}장)', { n: (capUndo.photos || []).length });
    }
    function snapCap() {
      return {
        photos: photos.slice(), cuts: cuts.slice(),
        no: $('stNoInput').value, chest: $('stChest').value, len: $('stLen').value, size: $('stSize').value
      };
    }
    function restoreCap(sn) {
      photos = sn.photos.slice();
      cuts = sn.cuts.slice();
      $('stNoInput').value = sn.no; $('stChest').value = sn.chest;
      $('stLen').value = sn.len; $('stSize').value = sn.size;
      try {
        paintHeadNo(); syncInch(); renderPhotos(); renderCuts(); renderSaveLabels(); renderPfxChips();
        saveCaptureTextDraft(); saveCaptureMediaDraft();
      } catch (e) {}
    }

    /* 1번 탭 — 촬영 · 분할 */
    $('stBack2').addEventListener('click', function () {
      if (photos.length || cuts.length) { capUndo = snapCap(); paintCapUndo(); }
      clearCapture(true);
      toast('비웠어요 · 다음 품번 {no}', { no: noLabel(getNo()) || '' });
    });
    $('stSave').addEventListener('click', function () { capUndo = null; paintCapUndo(); saveStudio(); });
    $('stCam').addEventListener('change', function () { capUndo = null; paintCapUndo(); addFiles(this.files); this.value = ''; });
    $('stAlbum').addEventListener('change', function () { capUndo = null; paintCapUndo(); addFiles(this.files); this.value = ''; });
    $('stClear').addEventListener('click', function () {
      if (photos.length || cuts.length) { capUndo = snapCap(); paintCapUndo(); }
      photos = []; cuts = [];
      renderPhotos(); renderCuts(); status('사진을 모두 지웠어요.');
      saveCaptureMediaDraft();
    });
    if ($('stUndo')) $('stUndo').addEventListener('click', function () {
      if (!capUndo) return;
      var sn = capUndo;
      capUndo = null;
      paintCapUndo();
      restoreCap(sn);
      toast('↩️ 되돌렸어요');
    });
    $('stNoInput').addEventListener('input', function () {
      var v = this.value.replace(/[^0-9A-Za-z_-]/g, '').slice(0, 12).toUpperCase();
      if (v !== this.value) this.value = v;
      paintHeadNo();
      renderPfxChips();
      saveCaptureTextDraft();
      if (photos.length) {
        renderCuts();
        if (stampNo) scheduleSplit();
      }
    });
    $('stNext').addEventListener('click', function () {
      $('stNoInput').value = nextNoOf(getNo());
      paintHeadNo();
      renderPfxChips();
      saveCaptureTextDraft();
      toast('다음 품번 {no}', { no: noLabel(getNo()) || '' });
      if (photos.length) t0Split('auto');
    });
    ['stChest', 'stLen'].forEach(function (id) {
      $(id).addEventListener('input', function () {
        this.value = this.value.replace(/[^0-9.]/g, '').replace(/(\..*)\./g, '$1');
        syncInch();
        saveCaptureTextDraft();
      });
    });
    $('stSize').addEventListener('input', function () {
      this.value = this.value.slice(0, 12);
      saveCaptureTextDraft();
    });
    $('stStampNo').addEventListener('click', function () {
      stampNo = !stampNo;
      paintStamps();
      if (photos.length) t0Split('auto');
    });
    $('stNukki').addEventListener('click', function () {
      nukkiOn = !nukkiOn;
      try { localStorage.setItem(LS_NUKKI, nukkiOn ? '1' : '0'); } catch (e) {}
      paintStamps();
      if (photos.length) {
        status(nukkiOn ? '누끼를 켰어요 — 다시 분할할게요.' : '누끼를 껐어요 — 다시 분할할게요.');
        t0Split('auto');
      }
    });
    $('stSplit').addEventListener('click', function () { t0Split('shop'); });
    $('stQuality').addEventListener('change', function () {
      meta.quality = this.value;
      saveMeta();
      if (photos.length) { status('화질을 바꿨어요 — 다시 분할할게요.'); t0Split('auto'); }
    });
    $('copyAgain').addEventListener('click', function () {
      if (legacyCopy($('copyText').value)) { closeSheet('copySheet'); toast('복사됨 ✓'); }
      else toast('길게 눌러 직접 복사해 주세요');
    });

    /* 사진 붙여넣기 (촬영·분할 탭) */
    document.addEventListener('paste', function (e) {
      if (state.tab !== 'capture') return;
      var files = e.clipboardData && e.clipboardData.files;
      if (files && files.length) { addFiles(files); e.preventDefault(); }
    });

    /* 뒤로가기: 열린 시트만 닫기 */
    window.addEventListener('popstate', function () {
      if (document.querySelector('.sheet.on')) { closeSheet(document.querySelector('.sheet.on').id); history.pushState({ s: 1 }, ''); }
    });
    history.pushState({ s: 1 }, '');

    /* 3번 탭 · 당근 출고 이벤트 + 온라인 재연결 */
    if (typeof ksBind === 'function') ksBind();
    window.addEventListener('online', function () { if (sync.mode !== 'live') startSync(); });
  }
