#!/usr/bin/env python3
"""🥕 드림 당근셀러(dream-karrot-only) — 기존 dream-karrot(v29) 엔진을 복사·기반으로 재구축하는 빌드 스크립트.

기존 `work/dream-karrot-pwa/index.html`(v29) 를 그대로 읽어
  · 공통 엔진(분할 cutTarget/planCuts/buildCuts/t0Split · AI 분석 aiAnalyze · 다운/공유 엔진 shareSaveAll/shareSend/... ·
    Firestore 동기화 동기 · i18n tr/T)은 코드 그대로 두고
  · 타사 거래처 관련 탭·버튼·상태·코드·문구 100% 제거
  · 3탭 (📸 촬영·분할 / 📥 상품 다운 / 🚚 당근 출고) · 브랜드 색상 · Firestore shops/dream-karrot-only 경로로 바꿔
`index.html` 을 새로 쓴다.

원본(dream-karrot-pwa)은 읽기만 한다. 다시 돌리면 언제든 같은 결과가 나온다.
실행: python3 work/dream-karrot-only-pwa/tools/build_from_v29.py
"""
import json
import os
import re
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
PARTS = HERE / "parts"
OUT = HERE.parent / "index.html"
SRC = pathlib.Path(os.environ["DK_BUILD_SRC"]) if os.environ.get("DK_BUILD_SRC") \
    else HERE.parent.parent / "dream-karrot-pwa" / "index.html"

W_BJ = "\ubc88\uc7a5"
W_BJG = "\ubc88\uac1c\uc7a5\ud130"
W_BJG2 = "\ubc88\uac1c"
W_BUNJANG = "bun" + "jang"
W_PKL = "\ud53c\ud074"
W_PICKLE = "pick" + "le"
BANNED = re.compile("|".join([W_BJ, W_BJG, W_BJG2, W_BUNJANG, W_PKL, W_PICKLE]), re.I)


def part(name):
    return (PARTS / name).read_text(encoding="utf-8")


def must_replace(text, old, new, count=1):
    n = text.count(old)
    assert n == count, f"replace count {n} != {count} for: {old[:70]!r}"
    return text.replace(old, new)


def find_line(text, needle):
    for ln in text.split("\n"):
        if needle in ln:
            return ln
    raise AssertionError("line not found: " + needle)


def comment_line(text, kw):
    for ln in text.split("\n"):
        if ln.startswith("  /* ═") and kw in ln:
            return ln
    raise AssertionError("comment not found: " + kw)


def between(text, start, end, repl, include_end=False):
    i = text.find(start)
    assert i >= 0, f"start not found: {start[:80]!r}"
    j = text.find(end, i + len(start))
    assert j >= 0, f"end not found: {end[:80]!r}"
    if include_end:
        j += len(end)
    return text[:i] + repl + text[j:]


# ───────────────────────── 1. 원본 읽기 ─────────────────────────
src = SRC.read_text(encoding="utf-8")

# a2hs(아이폰 홈 화면 추가 안내) 꼬리 — v29 그대로 가져온다
tail_start = src.index("<!-- A2HS:START")
suffix = src[tail_start:]

# ───────────────────────── 2. 사전(DICT) 정리 ─────────────────────────
def js_to_json(raw):
    s = re.sub(r"(?m)^(\s*)(th|en)\s*:", lambda m: m.group(1) + '"' + m.group(2) + '":', raw)
    s = re.sub(r",(\s*[}\]])", r"\1", s)
    return json.loads(s)


lines = src.split("\n")
dicts = {}
i = 0
while i < len(lines):
    m = re.match(r"^  var (DICT\w*) = (.*)$", lines[i])
    if m and 2000 < i < 3600:
        name = m.group(1)
        j = i
        if not lines[i].rstrip().endswith(";"):
            j = i + 1
            while j < len(lines) and lines[j].strip() != "};":
                j += 1
        body = "\n".join(lines[i:j + 1]).split("=", 1)[1].strip()
        if body.endswith(";"):
            body = body[:-1]
        dicts[name] = js_to_json(body)
        i = j + 1
        continue
    i += 1

assert "DICT" in dicts and "DICT_HTML" in dicts and "DICT_V28" in dicts
TH = dict(dicts["DICT"]["th"])
EN = dict(dicts["DICT"]["en"])
for name in ["DICT_EXT", "DICT_MORE", "DICT_MIC", "DICT_SHARE", "DICT_V9", "DICT_V14", "DICT_V15",
             "DICT_V16", "DICT_V17", "DICT_V19", "DICT_V20", "DICT_V22", "DICT_V26", "DICT_V27", "DICT_V28"]:
    TH.update(dicts[name].get("th", {}))
    EN.update(dicts[name].get("en", {}))

# ── 기존 dream-karrot-only(1차 시도)의 3번 탭 문구 번역(th/en)을 그대로 이어 쓴다
old_i18n = json.loads(part("old_i18n.json"))
for k in old_i18n["ko"]:
    ko = old_i18n["ko"][k]
    if BANNED.search(ko):
        continue
    if old_i18n["th"].get(k):
        TH[ko] = old_i18n["th"][k]
    if old_i18n["en"].get(k):
        EN[ko] = old_i18n["en"][k]

# ── 이번 개편에서 새로 생긴 문구
ADD = {
    # 탭 · 브랜드
    "촬영·분할": ("ถ่าย·แยกภาพ", "Shoot·Split"),
    "상품 다운": ("ดาวน์โหลดสินค้า", "Downloads"),
    "당근 출고": ("ส่งของ", "Karrot Ship"),
    "사진 분할 → 상품 다운 → 당근 출고": ("แยกรูป → ดาวน์โหลดสินค้า → ส่งของ", "Split photos → Downloads → Karrot Ship"),
    "사진 확인 · 복사 · 다운 · 공유": ("ตรวจรูป · คัดลอก · ดาวน์โหลด · แชร์", "Check · Copy · Download · Share"),
    "판매 캡처 → 지시서 → 출고·매출": ("แคปการขาย → ใบสั่ง → ส่ง·ยอดขาย", "Sale capture → Sheet → Done·Sales"),
    # 1번 탭
    "① 사진": ("① รูป", "① Photos"),
    "② 가단 · 총장 · 사이즈 · 품번": ("② รอบอก · ความยาว · ไซซ์ · รหัส", "② Chest · Length · Size · Code"),
    "③ 상품 다운으로 올리기": ("③ ส่งไปดาวน์โหลดสินค้า", "③ Send to Downloads"),
    "가단 · 총장 · 사이즈": ("รอบอก · ความยาว · ไซซ์", "Chest · Length · Size"),
    "숫자만 입력": ("ใส่ตัวเลขเท่านั้น", "Numbers only"),
    "{n}컷 완성 · 마지막 컷에 {stamp}": ("ได้ {n} ภาพ · ภาพสุดท้ายมี {stamp}", "{n} cuts ready · {stamp} on the last cut"),
    "분할할 사진이 없어요.": ("ไม่มีรูปที่จะแยก", "No photos to split."),
    "📥 상품 다운으로 올리기": ("📥 ส่งไปแท็บ 2 (ดาวน์โหลดสินค้า)", "📥 Send to Downloads"),
    "AI가 라벨·사이즈를 읽어 상품명·상세설명을 써서 2번으로 보내요": ("AI อ่านป้าย·ไซซ์ แล้วเขียนชื่อ·รายละเอียด ส่งไปแท็บ 2", "AI reads label & size, writes name & description, sends to tab 2"),
    "🤖 AI가 상품명·상세설명 쓰는 중…": ("🤖 AI กำลังเขียนชื่อ·รายละเอียด…", "🤖 AI is writing name & description…"),
    "상품 다운에 올렸어요 ✓ {no}": ("ส่งไปดาวน์โหลดแล้ว ✓ {no}", "Sent to Downloads ✓ {no}"),
    "AI 없이 기본 이름으로 올렸어요 ✓ {no}": ("ส่งแล้วด้วยชื่อพื้นฐาน (ไม่มี AI) ✓ {no}", "Sent with a basic name (no AI) ✓ {no}"),
    "인터넷이 없어 상품 다운에 못 올렸어요 · 연결되면 다시 눌러 주세요": ("ไม่มีเน็ต ส่งไปดาวน์โหลดไม่ได้ · เชื่อมต่อแล้วกดอีกครั้ง", "Offline — not sent to Downloads · try again once connected"),
    "상품 다운에 올리지 못했어요 · 잠시 뒤 다시 눌러 주세요": ("ส่งไปดาวน์โหลดไม่สำเร็จ · ลองใหม่อีกครั้ง", "Could not send to Downloads · try again"),
    "상태·실측은 사진을 확인해 주세요": ("สภาพ·ขนาดดูจากรูปได้เลย", "See photos for condition·measurements"),
    "분할 중이에요 · 잠시만요": ("กำลังแยกภาพ · รู่แป๊บ", "Splitting · one moment"),
    "사진을 먼저 올려 주세요": ("เพิ่มรูปก่อน", "Add photos first"),
    "🎤 말로 입력": ("🎤 พูดเพื่อกรอก", "🎤 Voice input"),
    # 2번 탭
    "전체 선택": ("เลือกทั้งหมด", "Select all"),
    "전체 해제": ("ยกเลิกทั้งหมด", "Clear selection"),
    "전체 {n}개 · 선택 {m}개 → 선택이 없으면 전체에 적용돼요": ("ทั้งหมด {n} · เลือก {m} → ถ้าไม่เลือกจะใช้ทั้งหมด", "All {n} · selected {m} → applies to all when none selected"),
    "📥 전체 한 번에 다운": ("📥 ดาวน์โหลดทั้งหมดในครั้งเดียว", "📥 Download all at once"),
    "💬 카톡 공유": ("💬 แชร์ KakaoTalk", "💬 Share via KakaoTalk"),
    "📋 복사": ("📋 คัดลอก", "📋 Copy"),
    "⬇️ 다운": ("⬇️ ดาวน์โหลด", "⬇️ Download"),
    "가단·총장 없음": ("ไม่มีรอบอก·ความยาว", "No measurements"),
    "품번·가단·사이즈·상품명을 복사": ("คัดลอกรหัส·รอบอก·ไซซ์·ชื่อสินค้า", "Copy code, chest, size and name"),
    "이 폰에서는 공유 창이 안 열려요 · ⬇️ 다운을 눌러 주세요": ("เครื่องนี้เปิดหน้าต่างแชร์ไม่ได้ · กด ⬇️ ดาวน์โหลด", "Sharing is not available on this phone · use ⬇️ Download"),
    "공유 창이 안 열렸어요 · ⬇️ 다운을 눌러 주세요": ("หน้าต่างแชร์ไม่เปิด · กด ⬇️ ดาวน์โหลด", "Share sheet did not open · use ⬇️ Download"),
    "{n}장까지 함께 보냈어요 · 나머지는 ⬇️ 다운으로": ("ส่งได้ {n} รูป · ที่เหลือใช้ ⬇️ ดาวน์โหลด", "Sent {n} photos · download the rest"),
    "다운": ("ดาวน์โหลด", "Download"),
    "{no} 복사됨 ✓": ("คัดลอก {no} แล้ว ✓", "{no} copied ✓"),
    "<b>아직 올린 상품이 없어요</b><span>1번 <i>촬영·분할</i>에서 사진을 분할해 올리면<br>여기서 확인·복사·다운할 수 있어요.</span>":
        ("<b>ยังไม่มีสินค้าที่ส่งมา</b><span>แยกรูปจากแท็บ 1 <i>ถ่าย·แยกภาพ</i> แล้วส่งมา<br>จะตรวจ·คัดลอก·ดาวน์โหลดได้ที่นี่</span>",
         "<b>No products yet</b><span>Split photos in tab 1 <i>Shoot·Split</i> and send them<br>to check, copy and download them here.</span>"),
    "<b>조건에 맞는 상품이 없어요</b><span>검색어를 바꿔 보세요.</span>":
        ("<b>ไม่มีสินค้าที่ตรงเงื่อนไข</b><span>ลองเปลี่ยนคำค้น</span>", "<b>No items match</b><span>Try another search.</span>"),
    "<b>공용 저장소에 연결되지 않았어요</b><span>인터넷이 연결되면 여기에 상품이 보여요.</span>":
        ("<b>ยังไม่เชื่อมต่อคลัง</b><span>เมื่อมีเน็ต สินค้าจะแสดงที่นี่</span>", "<b>Not connected to the store</b><span>Items appear here once online.</span>"),
    # 동기화
    "공용 저장소 연결됨 · 실시간 공유": ("เชื่อมต่อคลังแล้ว · แชร์ทันที", "Shop store connected · shared live"),
    # 요일 (수거일 표시용)
    "일": ("อา.", "Sun"), "월": ("จ.", "Mon"), "화": ("อ.", "Tue"), "수": ("พ.", "Wed"),
    "목": ("พฤ.", "Thu"), "금": ("ศ.", "Fri"), "토": ("ส.", "Sat"),
    # 3번 탭 · 🚚 당근 출고 v2 (사진 2장 → AI 5칸 → 출고지시서)
    "🚚 당근 출고": ("🚚 ส่งของ", "🚚 Karrot Ship"),
    "사진 2장 → 지시서": ("รูป 2 → ใบสั่งส่ง", "2 photos → Sheet"),
    "사진 2장 → 🤖 AI 5칸": ("รูป 2 → 🤖 AI 5 ช่อง", "2 photos → 🤖 AI 5 fields"),
    "사진 2장을 올리면 5칸을 읽어요": ("อัปรูป 2 รูป AI จะอ่าน 5 ช่อง", "Add 2 photos and AI reads 5 fields"),
    "상품 사진": ("รูปสินค้า", "Product photo"),
    "수거 정보": ("ข้อมูลรับของ", "Pickup info"),
    "사진 1": ("รูปที่ 1", "Photo 1"),
    "사진 2": ("รูปที่ 2", "Photo 2"),
    "사진 2장을 순서 상관없이 올리면": ("อัปรูป 2 รูป (ลำดับไหนก็ได้)", "Add 2 photos in any order"),
    "AI가 알아서 읽고 5칸을 채워요": ("AI จะอ่านและเติม 5 ช่องให้", "AI reads them and fills 5 fields"),
    "올린 사진 2장이 모두 지시서에 들어가요": ("รูปทั้ง 2 รูปที่อัปจะอยู่ในใบสั่งส่ง", "Both photos go on the sheet"),
    "고칠 곳만 고치세요": ("แก้เฉพาะช่องที่ผิด", "Fix only what is wrong"),
    "🤖 자동으로 채움": ("🤖 เติมให้อัตโนมัติ", "🤖 Auto-filled"),
    "출고 날짜": ("วันที่ส่ง", "Ship date"),
    "당근 604D": ("당근 604D", "Karrot 604D"),
    "판매금액": ("ราคาขาย", "Sale amount"),
    "사진은 1번(상품 사진)이 지시서에 들어가요": ("รูปที่ 1 (รูปสินค้า) จะอยู่ในใบสั่งส่ง", "Photo 1 (product photo) goes on the sheet"),
    "🤖 AI가 사진 2장을 읽는 중…": ("🤖 AI กำลังอ่านรูป 2 รูป…", "🤖 AI is reading 2 photos…"),
    "🤖 AI가 사진 2장을 읽었어요": ("🤖 AI อ่านรูป 2 รูปแล้ว", "🤖 AI read both photos"),
    "품번 · 출고 날짜 · 수거번호 · 상품명 · 금액": ("รหัส · วันที่ส่ง · รหัสรับของ · ชื่อสินค้า · ราคา", "Code · date · pickup no. · name · price"),
    "품번 · 출고 날짜 · 수거번호 · 상품명 · 금액을 채웠어요":
        ("เติมรหัส · วันที่ส่ง · รหัสรับของ · ชื่อสินค้า · ราคา แล้ว", "Filled in code, date, pickup no., name and price"),
    "수거일별": ("ตามวันรับของ", "By pickup day"),
    "사진 2장만 올리면": ("อัปรูป 2 รูปแล้ว", "With 2 photos"),
    "AI가 5칸을 채워요": ("AI จะเติม 5 ช่อง", "AI fills 5 fields"),
    "사진 2장 → 지시서 → 출고·매출": ("รูป 2 → ใบสั่งส่ง → ส่ง·ยอดขาย", "2 photos → Sheet → Done"),
    "{d} · {n}건 · {total}원": ("{d} · {n} รายการ · {total} วอน", "{d} · {n} · {total} KRW"),
    "사진 · 품번 · 수거번호 그대로 들어갔어요": ("รูป · รหัส · รหัสรับของ เข้าไปครบแล้ว", "Photo, code and pickup no. all in"),
    "출고지시서": ("ใบสั่งส่ง", "Dispatch sheet"),
    "박스에 써주세요": ("เขียนที่กล่อง", "Write on the box"),
    "📤 카톡으로 보내기": ("📤 ส่งทาง KakaoTalk", "📤 Send via KakaoTalk"),
    "완료하면 오늘 매출 {p}원에 합산돼요": ("เมื่อส่งแล้วจะรวมเข้ายอดขายวันนี้ {p} วอน", "Completing adds {p} KRW to today's sales"),
    "✅ 매출": ("✅ ยอดขาย", "✅ Sales"),
    "완료 매출": ("ยอดขายที่ส่งแล้ว", "Completed sales"),
    "출고 대기 없음": ("ไม่มีงานรอส่ง", "Nothing waiting"),
    "사진 2장 올리면 또 지시서가 만들어져요": ("อัปรูป 2 รูปเพื่อสร้างใบสั่งส่งอีกใบ", "Add 2 photos to make another sheet"),
    # 3번 탭 · 🚚 당근 출고 v3 (2칸 전환 · 사진 2장 · 체크 일괄 출고완료 · ↩️ 복구)
    "출고지시서 만들기": ("สร้างใบสั่งส่ง", "Make sheet"),
    "{n}건": ("{n} รายการ", "{n}"),
    "선택 {n}건": ("เลือก {n} รายการ", "{n} selected"),
    "✅ 출고완료 ({n}건)": ("✅ ส่งแล้ว ({n})", "✅ Shipped ({n})"),
    "↩️ 복구": ("↩️ กู้คืน", "↩️ Undo"),
    "수거번호": ("รหัสรับของ", "Pickup no."),
    "품번": ("รหัสสินค้า", "Item code"),
    "상품명": ("ชื่อสินค้า", "Item name"),
    "원": ("วอน", "KRW"),
    "사진 {n} 크게 보기": ("ดูรูปที่ {n} ขนาดใหญ่", "View photo {n}"),
    "사진 크게 보기": ("ดูรูปขนาดใหญ่", "View photo"),
    "사진 없음": ("ไม่มีรูป", "No photo"),
    "선택": ("เลือก", "Select"),
    "삭제": ("ลบ", "Delete"),
    "매출 보기": ("ดูยอดขาย", "View sales"),
    "← 출고지시서": ("← ใบสั่งส่ง", "← Sheets"),
    "📝 출고지시서 만들기에서 사진 2장을 올려 주세요": ("อัปรูป 2 รูปที่ 📝 สร้างใบสั่งส่ง", "Add 2 photos in 📝 Make sheet"),
    "사진 2장 모두 지시서 카드에 붙어요": ("รูปทั้ง 2 รูปจะติดอยู่บนการ์ดใบสั่งส่ง", "Both photos go on the sheet card"),
    "✅ {n}건 출고 완료 · 매출에 더했어요": ("✅ ส่งแล้ว {n} รายการ · รวมเข้ายอดขายแล้ว", "✅ Shipped {n} · added to sales"),
    "↩️ {n}건 되돌렸어요": ("↩️ คืนกลับ {n} รายการแล้ว", "↩️ Restored {n}"),
    "지시서를 지웠어요 · ↩️ 복구로 되돌릴 수 있어요": ("ลบใบสั่งส่งแล้ว · กด ↩️ กู้คืนเพื่อย้อนกลับ", "Sheet deleted · use ↩️ Undo to bring it back"),
    "출고할 지시서를 체크해 주세요": ("เลือกใบสั่งส่งที่จะส่งก่อน", "Tick the sheets to ship"),
    "복구할 내역이 없어요": ("ไม่มีรายการให้กู้คืน", "Nothing to undo"),
    "완료 내역 {n}건을 비울까요? 매출 합계는 그대로 남아요": ("ล้างรายการที่ส่งแล้ว {n} รายการไหม? ยอดรวมยังอยู่", "Clear {n} completed rows? Sales totals stay."),
    "매출 합계를 0으로 되돌릴까요?": ("ตั้งยอดขายรวมกลับเป็น 0 ไหม?", "Reset sales totals to 0?"),
    "출고할 지시서가 모두 비었어요\n여기엔 출고한 매출만 남습니다": ("ไม่มีใบสั่งส่งค้างแล้ว\nที่นี่เหลือแต่ยอดขายที่ส่งแล้ว", "No sheets left\nOnly shipped sales remain here"),
    "사진은 2장까지예요": ("ใส่ได้สูงสุด 2 รูป", "Up to 2 photos"),
    "상품명을 적어 주세요": ("ใส่ชื่อสินค้า", "Enter the item name"),
    "판매 금액을 적어 주세요": ("ใส่ราคาขาย", "Enter the sale amount"),
    "수거번호를 적어 주세요": ("ใส่รหัสรับของ", "Enter the pickup no."),
    "출고 날짜를 적어 주세요 (예: 12/18)": ("ใส่วันที่ส่ง (เช่น 12/18)", "Enter the ship date (e.g. 12/18)"),
    "📋 출고지시서에 넣었어요": ("📋 ใส่ในใบสั่งส่งแล้ว", "📋 Added to sheets"),
    "사진이 없어요": ("ไม่มีรูป", "No photo"),
    "기간": ("ช่วงเวลา", "Period"),
    "완료 내역을 비웠어요": ("ล้างรายการที่ส่งแล้ว", "Cleared completed rows"),
    "매출을 초기화했어요": ("รีเซ็ตยอดขายแล้ว", "Sales reset"),
    "수거일별": ("ตามวันรับของ", "By pickup day"),
    "크게 보기": ("ดูขนาดใหญ่", "View large"),
    "닫기": ("ปิด", "Close"),
    "↓ 저장": ("↓ บันทึก", "↓ Save"),
    "완료 내역이 없어요": ("ยังไม่มีรายการที่ส่งแล้ว", "No completed rows"),
    "{m}월 누적": ("สะสมเดือน {m}", "{m} total"),
    "총 판매 금액": ("ยอดขายรวม", "Total sales"),
    "🧹 완료 내역 비우기": ("🧹 ล้างรายการที่ส่งแล้ว", "🧹 Clear completed"),
    "🗑️ 매출 초기화": ("🗑️ รีเซ็ตยอดขาย", "🗑️ Reset sales"),
    "✅ 완료 내역": ("✅ รายการที่ส่งแล้ว", "✅ Completed"),
    "출고 완료!": ("ส่งครบแล้ว!", "All shipped!"),
    "📋 출고지시서 만들기": ("📋 สร้างใบสั่งส่ง", "📋 Create sheet"),
    "당근 604D": ("당근 604D", "Karrot 604D"),
    "출고 날짜": ("วันที่ส่ง", "Ship date"),
    "판매금액": ("ราคาขาย", "Sale amount"),
    "전체 선택": ("เลือกทั้งหมด", "Select all"),
    "달력에서 날짜 선택": ("เลือกวันที่จากปฏิทิน", "Pick a date"),
    "🤖 자동으로 채움": ("🤖 เติมให้อัตโนมัติ", "🤖 Auto-filled"),
    "고칠 곳만 고치세요": ("แก้เฉพาะช่องที่ผิด", "Fix only what is wrong"),
    "상품 사진": ("รูปสินค้า", "Product photo"),
    "수거 정보": ("ข้อมูลรับของ", "Pickup info"),
    "사진 1": ("รูปที่ 1", "Photo 1"),
    "사진 2": ("รูปที่ 2", "Photo 2"),
    "사진 2장을 순서 상관없이 올리면": ("อัปรูป 2 รูป (ลำดับไหนก็ได้)", "Add 2 photos in any order"),
    "AI가 알아서 읽고 5칸을 채워요": ("AI จะอ่านและเติม 5 ช่องให้", "AI reads them and fills 5 fields"),
    "올린 사진 2장이 모두 지시서에 들어가요": ("รูปทั้ง 2 รูปที่อัปจะอยู่ในใบสั่งส่ง", "Both photos go on the sheet"),
    "사진 2장만 올리면": ("อัปรูป 2 รูปแล้ว", "With 2 photos"),
    "AI가 5칸을 채워요": ("AI จะเติม 5 ช่อง", "AI fills 5 fields"),
    "사진 2장을 올리면 5칸을 읽어요": ("อัปรูป 2 รูป AI จะอ่าน 5 ช่อง", "Add 2 photos and AI reads 5 fields"),
    "🤖 AI 자동 입력": ("🤖 AI เติมให้", "🤖 AI auto-fill"),
    "🤖 AI가 사진 2장을 읽는 중…": ("🤖 AI กำลังอ่านรูป 2 รูป…", "🤖 AI is reading 2 photos…"),
    "🤖 AI가 사진 2장을 읽었어요": ("🤖 AI อ่านรูป 2 รูปแล้ว", "🤖 AI read both photos"),
    "🤖 AI가 읽은 칸만 채웠어요": ("🤖 AI เติมเฉพาะช่องที่อ่านได้", "🤖 AI filled only what it read"),
    "빈칸은 직접 입력해 주세요": ("ช่องว่างกรอกเอง", "Fill the blanks yourself"),
    "AI가 못 읽었어요": ("AI อ่านไม่ได้", "AI could not read it"),
    "직접 입력해 주세요": ("กรอกเอง", "Type it in"),
    "사진은 지시서 카드에 붙어요": ("รูปจะติดบนการ์ดใบสั่งส่ง", "Photos still go on the sheet card"),
    "품번 · 출고 날짜 · 수거번호 · 상품명 · 금액": ("รหัส · วันที่ส่ง · รหัสรับของ · ชื่อสินค้า · ราคา", "Code · date · pickup no. · name · price"),
    "품번 · 출고 날짜 · 수거번호 · 상품명 · 금액을 채웠어요": ("เติมรหัส · วันที่ส่ง · รหัสรับของ · ชื่อสินค้า · ราคา แล้ว", "Filled in code, date, pickup no., name and price"),
    # 3번 탭 · v4 (날짜별 분류 · 자체 매출 집계 · 📊 매출확인 · ✏️수정/🗑️삭제/↩️복구)
    "출고 집계": ("สรุปการส่ง", "Shipping summary"),
    "출고 현황": ("สถานะการส่ง", "Shipping"),
    "📊 매출확인": ("📊 ตรวจยอดขาย", "📊 Sales"),
    "오늘 출고": ("ส่งวันนี้", "Today ship"),
    "전체 지시서": ("ใบสั่งส่งทั้งหมด", "All sheets"),
    "날짜 없음": ("ไม่มีวันที่", "No date"),
    "✏️ 지시서 수정 중": ("✏️ กำลังแก้ใบสั่งส่ง", "✏️ Editing sheet"),
    "✏️ 수정 저장": ("✏️ บันทึกการแก้", "✏️ Save edit"),
    "✏️ 수정": ("✏️ แก้ไข", "✏️ Edit"),
    "🗑️ 삭제": ("🗑️ ลบ", "🗑️ Delete"),
    "↩️ 방금 {n}건 복구": ("↩️ กู้คืน {n} รายการล่าสุด", "↩️ Restore {n}"),
    "전체 출고완료 매출": ("ยอดขายที่ส่งแล้วทั้งหมด", "All completed sales"),
    "📅 기간조회 매출": ("📅 ยอดขายตามช่วงเวลา", "📅 Sales by period"),
    "시작일": ("วันเริ่ม", "From"),
    "종료일": ("วันสิ้นสุด", "To"),
    "기간 합계": ("รวมช่วงที่เลือก", "Period total"),
    "시작일이 종료일보다 늦어요": ("วันเริ่มช้ากว่าวันสิ้นสุด", "Start is later than end"),
    "이 기간에는 출고완료가 없어요": ("ช่วงนี้ยังไม่มีการส่งที่เสร็จ", "No completed shipments in this period"),
    "📆 날마다 매출": ("📆 ยอดขายรายวัน", "📆 Daily sales"),
    "출고완료된 매출이 없어요": ("ยังไม่มียอดขายที่ส่งเสร็จ", "No completed sales yet"),
    # 2번 탭 · ✏️수정/🗑️삭제/↩️복구
    "상품 수정": ("แก้ไขสินค้า", "Edit item"),
    "가단(cm)": ("รอบอก(cm)", "Chest (cm)"),
    "총장(cm)": ("ความยาว(cm)", "Length (cm)"),
    "방금 삭제한 상품 복구 ({n}건)": ("กู้คืนสินค้าที่เพิ่งลบ ({n})", "Restore deleted ({n})"),
    "삭제했어요 · ↩️ 복구로 되돌릴 수 있어요": ("ลบแล้ว · กด ↩️ กู้คืนเพื่อย้อนกลับ", "Deleted · use ↩️ Undo to restore"),
    "↩️ 되돌렸어요": ("↩️ คืนกลับแล้ว", "↩️ Restored"),
    "✏️ 상품을 수정했어요": ("✏️ แก้ไขสินค้าแล้ว", "✏️ Item updated"),
    "수정을 저장하지 못했어요 · 연결을 확인해 주세요": ("บันทึกการแก้ไม่สำเร็จ · ตรวจการเชื่อมต่อ", "Could not save edit · check connection"),
    "복구하지 못했어요 · 잠시 뒤 다시 눌러 주세요": ("กู้คืนไม่สำเร็จ · ลองใหม่อีกครั้ง", "Could not restore · try again"),
    # 1번 탭 · ↩️ 사진 복구
    "↩️ 방금 지운 사진 복구": ("↩️ กู้คืนรูปที่เพิ่งลบ", "↩️ Restore cleared photos"),
    "↩️ 방금 지운 사진 복구 ({n}장)": ("↩️ กู้คืนรูปที่เพิ่งลบ ({n} รูป)", "↩️ Restore cleared photos ({n})"),
    "✏️ 지시서를 수정했어요": ("✏️ แก้ไขใบสั่งส่งแล้ว", "✏️ Sheet updated"),
}
for ko, (th, en) in ADD.items():
    TH[ko] = th
    EN[ko] = en

# 타사 거래처 관련 문구는 사전에서도 100% 제거
TH = {k: v for k, v in TH.items() if not BANNED.search(k) and not BANNED.search(v)}
EN = {k: v for k, v in EN.items() if not BANNED.search(k) and not BANNED.search(v)}

HTML_TH = {k: v for k, v in dicts["DICT_HTML"]["th"].items() if k != "h_bjHint" and not BANNED.search(v)}

# 카드 버튼 이름을 '⬇️ 전체 저장' → '⬇️ 다운'으로 줄였다 — 옛 버튼 이름을 키로 쓰는 사전은 버린다
TH = {k: v for k, v in TH.items() if '⬇️ 전체 저장' not in k}
EN = {k: v for k, v in EN.items() if '⬇️ 전체 저장' not in k}
HTML_EN = {k: v for k, v in dicts["DICT_HTML"]["en"].items() if k != "h_bjHint" and not BANNED.search(v)}

dict_block = (
    "  var LS_LANG = 'dkonly_lang';\n"
    "  var DICT = " + json.dumps({"th": TH, "en": EN}, ensure_ascii=False, separators=(",", ":")) + ";\n"
    "  var DICT_HTML = " + json.dumps({"th": HTML_TH, "en": HTML_EN}, ensure_ascii=False, separators=(",", ":")) + ";\n"
)

# ───────────────────────── 3. <head> · <style> · body ─────────────────────────
NEW_HEAD = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<meta name="theme-color" content="#0F5132" />
<meta name="format-detection" content="telephone=no" />
<meta name="description" content="위탁 판매자 전용 당근 앱 — 사진 분할 · 상품 다운 · 당근 출고지시서와 매출" />
<meta name="mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-touch-fullscreen" content="yes" />
<meta name="apple-mobile-web-app-title" content="🥕 드림 당근셀러" />
<meta name="apple-mobile-web-app-status-bar-style" content="default" />
<title>🥕 드림 당근셀러</title>
<!-- ═══════════════════════════════════════════════════════════════════════════
     🥕 드림 당근셀러 (dream-karrot-only) — 위탁 판매자 전용 당근 앱
     · 기존 dream-karrot(v29) 엔진을 그대로 복사해 타사 거래처 쪽 기능은 모두 뺀 3탭 앱
       1) 📸 촬영·분할 : 사진 2~6장 → 7~9컷 자동 분할(cutTarget/planCuts) + 가단·총장·사이즈·품번
       2) 📥 상품 다운 : 분할컷 확인 + AI 상품명·상세설명 복사 + 전체 저장 · 카톡 공유
       3) 🚚 당근 출고 : 사진 2장(상품 사진·수거 정보) → AI 5칸(품번 A013·출고 날짜 MM/DD·수거번호·상품명·판매금액) → 출고지시서 → 출고 완료·매출
     · 공통 엔진 / 분리 지점은 README.md 참고 · Firestore shops/dream-karrot-only/** (매장 shops/dream 과 분리)
     ═══════════════════════════════════════════════════════════════════════════ -->
<link rel="manifest" href="./manifest.webmanifest" />
<link rel="icon" type="image/png" sizes="192x192" href="./icon-192.png" />
<link rel="apple-touch-icon" sizes="180x180" href="./icon-180.png" />
<link rel="apple-touch-icon" sizes="192x192" href="./icon-192.png" />
<meta name="application-name" content="🥕 드림 당근셀러" />
"""

def clean_css(css):
    """타사 거래처 관련 CSS 규칙·주석을 통째로 걷어낸다."""
    css = re.sub(r"--[a-z0-9-]*" + W_BUNJANG + r"[a-z0-9-]*\s*:[^;]*;", "", css, flags=re.I)
    comments = []

    def drop_comment(m):
        t = m.group(0)
        if BANNED.search(t):
            return ""
        return t
    css = re.sub(r"/\*.*?\*/", drop_comment, css, flags=re.S)
    out = []
    i, n = 0, len(css)
    buf = ""
    while i < n:
        c = css[i]
        if c == "{":
            # selector = buf since last '}' or ';'
            depth = 0
            j = i
            while j < n:
                if css[j] == "{":
                    depth += 1
                elif css[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            block = buf + css[i:j + 1]
            tail = css[j + 1:]
            if BANNED.search(block):
                # @media 안이면 내부 규칙만 걸러낸다
                if "@media" in buf:
                    inner_sel = buf[buf.rfind("@media"):]
                    inner = block[len(inner_sel):]
                    # 내부를 다시 파싱
                    kept = []
                    k = 0
                    while k < len(inner):
                        if inner[k] == "{":
                            d2 = 0
                            m = k
                            while m < len(inner):
                                if inner[m] == "{":
                                    d2 += 1
                                elif inner[m] == "}":
                                    d2 -= 1
                                    if d2 == 0:
                                        break
                                m += 1
                            pre = inner[k + 1:m + 1]
                            pass
                        k += 1
                    # 단순하게: @media 블록 전체를 버린다
                    out.append("")
                else:
                    out.append("")
                buf = ""
                i = j + 1
                continue
            out.append(block)
            buf = ""
            i = j + 1
            continue
        if c == "}":
            out.append(buf + c)
            buf = ""
            i += 1
            continue
        buf += c
        i += 1
    out.append(buf)
    res = "".join(out)
    # 혹시 남은 금지어 주석 제거
    res = re.sub(r"/\*.*?\*/", lambda m: "" if BANNED.search(m.group(0)) else m.group(0), res, flags=re.S)
    return res


style_start = src.index("<style>")
style_end = src.index("</style>", style_start) + len("</style>")
base_style = "<style>" + clean_css(src[style_start + len("<style>"):style_end - len("</style>")]) + "</style>"
assert not BANNED.search(base_style), BANNED.search(base_style).group(0)
new_style = base_style.replace("</style>", part("style.css") + "\n</style>")

body_part = part("body.html").rstrip() + "\n"

# ───────────────────────── 4. 메인 스크립트 변환 ─────────────────────────
sc_start = src.index("<script>\n(function () {")
sc_end = src.index("\n</script>\n<!-- A2HS:START")
script = src[sc_start + len("<script>\n"):sc_end]
assert script.lstrip().startswith("(function () {") and script.rstrip().endswith("})();")

# (a) 사전 블록 교체
script = between(script, "  var LS_LANG = 'dkpw_lang_v1';", "  var REV = { th: {}, en: {} };", dict_block)

# (b) setLang 교체 (삭제된 시트·음성 입력 참조 제거)
script = between(script, "  function setLang(lg) {", "\n" + comment_line(src, "작은 도구"), """  function setLang(lg) {
    if (lg !== 'ko' && !DICT[lg]) lg = 'ko';
    curLang = lg;
    try { localStorage.setItem(LS_LANG, lg); } catch (e) {}
    document.documentElement.setAttribute('lang', lg);
    document.documentElement.setAttribute('data-lang', lg);
    document.title = '🥕 드림 당근셀러';
    paintLangBar();
    paintI18nHtml();
    applyLang(document.body);
    try {
      setTab(state.tab);
      if (state.tab === 'capture') {
        $('stSave').textContent = T('📥 상품 다운으로 올리기');
        renderPhotos(); paintStamps(); paintHeadNo(); syncInch();
        renderCuts(); renderSaveLabels(); refreshStatus(); renderPfxChips();
      }
      usageInfo();
    } catch (e) {}
  }
""")

# (c) Firestore 동기화 블록 (매장 비밀번호 gate 제거 · SHOP 경로 · 필드 최소화)
script = between(script, "  var LS_PIN = 'dkpw_pin_v1';",
                 comment_line(src, "저장 (localStorage"),
                 part("sync.js"))

# (d) 상품관리(3번 탭 카드·선택·정렬·판매글) 블록 → 최소 state/render
script = between(script, comment_line(src, "상품 상태"),
                 comment_line(src, " 복사 "),
                 """  /* ══════════════════ 화면 상태 — 3탭: 촬영·분할 / 상품 다운 / 당근 출고 ══════════════════ */
  var state = { tab: 'capture', share: 'all', q: '', shQ: '' };
  var sharePick = {};
  function render() {
    if (state.tab === 'share') renderShare();
    else if (state.tab === 'kship') renderKs();
    try { paintShareBadge(); } catch (e) {}
    try { paintHeadNo(); } catch (e) {}
  }

""")

# (e) openStudio · clearCapture 단순화 (상품명·가격·멘트·판매글 입력칸 삭제에 맞춤)
script = between(script, "  function openStudio(item) {", find_line(src, "찍기 탭을 비우고 다음 품번으로"), """  function openStudio(item) {
    editingId = null;
    photos = [];
    cuts = [];
    seqIdx = 0;
    postEdited = false;
    aiBody = '';
    $('stNoInput').value = (item && item.no) || meta.nextNo || 'A001';
    $('stChest').value = '';
    $('stLen').value = '';
    $('stSize').value = '';
    $('stQuality').value = meta.quality === '1080' ? '1080' : '720';
    stampNo = meta.stampNo !== false;
    paintStamps();
    paintHeadNo();
    syncInch();
    renderPhotos();
    renderCuts();
    renderSaveLabels();
    renderPfxChips();
    status('사진을 올리면 장수에 맞춰 자동으로 분할돼요.');
    $('stSave').textContent = T('📥 상품 다운으로 올리기');
    setTab('capture');
    try { $('viewCapture').scrollTop = 0; } catch (e) {}
    saveCaptureTextDraft();
    saveCaptureMediaDraft();
  }
""")
script = between(script, "  function clearCapture(bump) {", "  function closeStudio() {", """  function clearCapture(bump) {
    var lastNo = getNo();
    clearTimeout(splitTimer);
    pendingSplit = false;
    editingId = null;
    photos = [];
    cuts = [];
    seqIdx = 0;
    postEdited = false;
    aiBody = '';
    $('stChest').value = '';
    $('stLen').value = '';
    $('stSize').value = '';
    $('stNoInput').value = bump === false ? lastNo : nextNoOf(lastNo);
    paintHeadNo();
    syncInch();
    renderPhotos();
    renderCuts();
    renderSaveLabels();
    renderPfxChips();
    $('stSave').textContent = T('📥 상품 다운으로 올리기');
    status('사진을 올리면 바로 분할돼요.');
    clearCaptureDraft();
  }
""")

# (f) 1번 탭 글자 초안 — 가단·총장·사이즈·품번만
script = between(script, "  function captureTextSnapshot() {", "  function saveCaptureTextDraft() {", """  function captureTextSnapshot() {
    return {
      v: 2, at: Date.now(),
      no: $('stNoInput') ? $('stNoInput').value : '',
      chest: $('stChest') ? $('stChest').value : '',
      len: $('stLen') ? $('stLen').value : '',
      size: $('stSize') ? $('stSize').value : ''
    };
  }
""")
script = between(script, "  function restoreCaptureTextDraft() {", find_line(src, "사진·분할컷 초안 복원"), """  function restoreCaptureTextDraft() {
    var d = null;
    try { d = JSON.parse(localStorage.getItem(LS_CAPTURE_DRAFT) || 'null'); } catch (e) { d = null; }
    if (!d || typeof d !== 'object') return false;
    if (typeof d.no === 'string' && $('stNoInput')) $('stNoInput').value = d.no;
    if (typeof d.chest === 'string') $('stChest').value = d.chest;
    if (typeof d.len === 'string') $('stLen').value = d.len;
    if (typeof d.size === 'string') $('stSize').value = d.size;
    return true;
  }
""")

# (g) 판매글(buildPost) — 1번 탭에서 뺐다. renderPost 는 빈 함수로
script = between(script, "  function renderPost() {", comment_line(src, "보조 기능 · OpenAI"),
                 "  function renderPost() { /* 판매글 칸은 드림 당근셀러 1번 탭에서 뺐다 — 상품명·설명은 AI가 2번 탭 카드에 쓴다 */ }\n\n")

# (h) t0Split — 버튼 분할 뒤 자동 저장하지 않고 컷 확인만
script = must_replace(script, """      status(res.length
        ? '✓ {sec}초 만에 {n}컷 완성 · 마지막 컷에 {stamp} 찍힘'
        : '분할할 사진이 없어요.', res.length ? 'ok' : 'warn',
        { sec: sec, n: res.length, stamp: stampNo ? noLabel(getNo()) : T('품번 없음') });""",
    """      status(res.length
        ? '{n}컷 완성 · 마지막 컷에 {stamp}'
        : '분할할 사진이 없어요.', res.length ? 'ok' : 'warn',
        { n: res.length, stamp: stampNo ? noLabel(getNo()) : T('품번 없음') });""")
# 2번 카드 버튼 이름 — '⬇️ 전체 저장' → '⬇️ 다운' (콤팩트 카드)
script = must_replace(script, "      lab = T('⬇️ 전체 저장');", "      lab = T('⬇️ 다운');")
script = must_replace(script, "⬇️ 전체 저장을 눌러 주세요", "⬇️ 다운을 눌러 주세요", count=4)
script = must_replace(script, "나머지는 ⬇️ 전체 저장으로", "나머지는 ⬇️ 다운으로")
script = must_replace(script, """    /* v23 — 버튼으로 누른 분할 → 자동 이동이 OFF면 1번 탭에 머물러 분할컷을 확인하게 한다 (기본 ON이면 저장·이동) */
    if (okSplit && reason === 'shop') {
      if (!autoMove) {
        toast('분할했어요 · 확인하고 저장을 눌러 주세요');
        return;
      }
      toast('분할했어요 · 업로드 탭으로 보냈어요');
      saveStudio();
    }""", """    /* 버튼으로 누른 분할 — 컷을 확인한 뒤 저장 버튼으로 상품 다운에 올린다 */
    if (okSplit && reason === 'shop') {
      toast('분할했어요 · 확인하고 저장을 눌러 주세요');
    }""")

# (i) OpenAI 분석 — AI_SYS 문구에서 타사 거래처 명칭 제거 + aiWrite → aiAnalyze
script = must_replace(script,
    "    '옷 사진을 보고 당근마켓·" + W_BJG + "에 올릴 제목·특징·판매 멘트를 쓴다.',",
    "    '옷 사진을 보고 당근마켓에 올릴 제목·특징·판매 멘트를 쓴다.',")
script = between(script, "  function aiWrite() {", find_line(src, "저장(ZIP · 낱장)"), """  /* AI 분석 — '상품 다운으로 올리기'할 때 대표 3컷(전체 + 라벨·디테일 컷, 1024px · detail high)을 보내
     상품명(title) · 한줄특징(summary) · 표기 사이즈(size) · 판매 멘트(note)를 받는다. 가격은 AI가 정하지 않는다. */
  function aiAnalyze() {
    return new Promise(function (resolve) {
      var key = readAIKey();
      if (!key) { resolve(null); return; }
      if (!photos.length) { resolve(null); return; }
      var picked = aiPickSources();
      Promise.all(picked.map(function (c) { return aiSmallURL(c); })).then(function (urls) {
        var imgs = [];
        urls.forEach(function (u, i) { if (u) imgs.push({ url: u, detail: aiDetailOf(picked[i]) }); });
        if (!imgs.length) { resolve(null); return; }
        var hint = [];
        if ($('stSize') && $('stSize').value.trim()) hint.push('이미 채워 둔 표기 사이즈(참고만): ' + $('stSize').value.trim());
        if (($('stChest') && $('stChest').value.trim()) || ($('stLen') && $('stLen').value.trim())) hint.push('실측은 이미 적어 두었으니 숫자는 쓰지 마.');
        var content = [{ type: 'text', text: AI_ASK + (hint.length ? '\\n' + hint.join('\\n') : '') }];
        imgs.forEach(function (im) { content.push({ type: 'image_url', image_url: { url: im.url, detail: im.detail } }); });
        var ctl = window.AbortController ? new AbortController() : null;
        var timer = ctl ? setTimeout(function () { try { ctl.abort(); } catch (e) {} }, 60000) : null;
        fetch(AI_URL, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key },
          body: JSON.stringify({
            model: AI_MODEL, response_format: { type: 'json_object' }, temperature: 0.5, max_tokens: 400,
            messages: [{ role: 'system', content: AI_SYS }, { role: 'user', content: content }]
          }),
          signal: ctl ? ctl.signal : undefined
        }).then(function (res) {
          if (timer) clearTimeout(timer);
          if (!res.ok) { var e = new Error('http-' + res.status); e.status = res.status; throw e; }
          return res.json();
        }).then(function (data) {
          var raw = data && data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content;
          var out = null;
          try { out = raw ? JSON.parse(raw) : null; } catch (e) { out = null; }
          if (!out) { resolve(null); return; }
          var title = String(out.title || '').replace(/\\s+/g, ' ').trim().slice(0, 80);
          var summary = String(out.summary || out.features || '').replace(/\\s+/g, ' ').trim().slice(0, 80);
          var sizeTxt = String(out.size || '').replace(/\\s+/g, ' ').trim().slice(0, 12);
          var note = String(out.note || out.desc || '').replace(/\\r/g, '').trim();
          if (!title && !summary && !note) { resolve(null); return; }
          resolve({ title: title, summary: summary, size: sizeTxt, note: note });
        }).catch(function () { resolve(null); });
      }).catch(function () { resolve(null); });
    });
  }

""")

# (j) saveStudio — 1번 탭 저장 → AI 분석 → 공용 저장소(share)에 분할컷 올리기 → 2번 탭
script = between(script, find_line(src, "상품관리에 저장"), "  function bumpNo(no) {", """  /* ── 1번 탭 → 2번 상품 다운으로 보내기 ──
     가단·총장·사이즈·품번만 받아 두고, AI(대표 3컷 · 1024px detail high)가 라벨·브랜드·표기 사이즈를 읽어
     상품명·상세설명을 써서 공용 저장소(share)에 분할컷과 함께 올린다. */
  function measLineOf(chest, len, size) {
    var parts = [];
    if (numOk(chest)) parts.push('가슴단면 ' + fmtCm(chest) + 'cm (' + toInch(chest) + '")');
    if (numOk(len)) parts.push('총장 ' + fmtCm(len) + 'cm (' + toInch(len) + '")');
    if (String(size || '').trim()) parts.push('표기사이즈 ' + String(size).trim());
    return parts.join(' · ');
  }
  async function saveStudio() {
    var no = getNo();
    if (!no) { $('stNoInput').focus(); toast('품번을 적어 주세요'); return; }
    if (busy) { toast('분할 중이에요 · 잠시만요'); return; }
    if (!cuts.length && photos.length) { await t0Split('auto'); }
    if (!cuts.length && !photos.length) { toast('사진을 먼저 올려 주세요'); return; }
    if (sync.mode !== 'live') {
      if (sync.mode !== 'connecting') startSync();
      toast('인터넷이 없어 상품 다운에 못 올렸어요 · 연결되면 다시 눌러 주세요');
      return;
    }
    var btn = $('stSave');
    var btnText = btn.textContent;
    btn.disabled = true;
    btn.textContent = T('🤖 AI가 상품명·상세설명 쓰는 중…');
    var chest = $('stChest').value.trim();
    var len = $('stLen').value.trim();
    var size = $('stSize').value.trim();
    var ai = null;
    try { ai = await aiAnalyze(); } catch (e) { ai = null; }
    if (ai && ai.size && !size) { size = ai.size; $('stSize').value = size; }
    var meas = measLineOf(chest, len, size);
    var name = (ai && ai.title) || (T('빈티지 의류') + (size ? ' ' + size : ''));
    var summary = (ai && ai.summary) || '';
    var body = (ai && ai.note) || '';
    var desc = [summary, body, meas].filter(Boolean).join('\\n');
    if (!desc) desc = T('상태·실측은 사진을 확인해 주세요');
    var dup = items.filter(function (x) { return String(x.no || '').trim() === no; });
    if (dup.length && !confirm(T('{no} 품번이 이미 있어요. 그래도 올릴까요?', { no: noLabel(no) }))) {
      btn.disabled = false; btn.textContent = btnText;
      return;
    }
    var now = Date.now();
    items.push({
      id: newId(), no: no, collect: '', name: name, price: 0,
      chest: chest, len: len, size: size, note: summary, desc: desc,
      cuts: cuts.length, photoKey: '', thumb: '', packKey: '', packThumb: '',
      createdAt: now, updatedAt: now
    });
    meta.nextNo = nextNoOf(no);
    meta.prefix = noParts(no).p || '';
    meta.stampNo = stampNo;
    meta.quality = $('stQuality').value;
    saveItems();
    saveMeta();
    render();

    var list = [];
    cuts.forEach(function (c) { list.push({ src: c.src, kind: 'cut' }); });
    if (!list.length) photos.forEach(function (p) { list.push({ src: p.src, kind: 'cut' }); });
    try {
      await shareWrite({ no: no, price: 0, note: summary, name: name, chest: chest, len: len, size: size, desc: desc },
        list, function (txt) { btn.textContent = txt; });
    } catch (e) {
      btn.disabled = false;
      btn.textContent = btnText;
      toast('상품 다운에 올리지 못했어요 · 잠시 뒤 다시 눌러 주세요');
      return;
    }
    clearCapture(true);
    btn.disabled = false;
    setTab('share');
    toast(ai ? '상품 다운에 올렸어요 ✓ {no}' : 'AI 없이 기본 이름으로 올렸어요 ✓ {no}', { no: noLabel(no) });
  }

""")

# (k) 탭 정의 · setTab — 3탭 (capture / share / kship)
script = between(script, comment_line(src, " 탭 ("), comment_line(src, "백업 · 복원"), """  /* ══════════════════ 탭 (📸 촬영·분할 → 📥 상품 다운 → 🚚 당근 출고) ══════════════════ */
  var VIEWS = { capture: 'viewCapture', share: 'viewShare', kship: 'viewKship' };
  var TAB_ALIAS = { download: 'share', dispatch: 'kship', karrot: 'kship' };
  /* v24 — 마지막으로 보고 있던 탭을 기억한다 (알트탭·새로고침으로 다시 열려도 그 탭으로) */
  var LS_TAB = 'dkonly_tab_v1';
  function readSavedTab() {
    try { var t = localStorage.getItem(LS_TAB); return (t && VIEWS[t]) ? t : ''; } catch (e) { return ''; }
  }
  function setTab(tab) {
    if (TAB_ALIAS[tab]) tab = TAB_ALIAS[tab];
    state.tab = VIEWS[tab] ? tab : 'capture';
    try { localStorage.setItem(LS_TAB, state.tab); } catch (e) {}
    Object.keys(VIEWS).forEach(function (k) { $(VIEWS[k]).hidden = k !== state.tab; });
    Array.prototype.forEach.call(document.querySelectorAll('.tabs button'), function (b) {
      var on = b.getAttribute('data-tab') === state.tab;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    $('brandTitle').innerHTML = '🥕 드림 당근셀러';
    if (state.tab === 'share') {
      $('brandSub').textContent = T('사진 확인 · 복사 · 다운 · 공유');
      openShareTab();
    } else if (state.tab === 'kship') {
      $('brandSub').textContent = T('사진 2장 → 지시서 → 출고·매출');
      renderKs(true);
    } else {
      $('brandSub').textContent = T('사진 분할 → 상품 다운 → 당근 출고');
      try { paintHeadNo(); renderPfxChips(); } catch (e) {}
    }
    window.scrollTo({ top: 0, behavior: 'auto' });
  }

""")

# (l) listenShare — 삭제된 임시저장(draft) 호출 제거
script = must_replace(script, "        arr.forEach(shareDraftApply);      /* v24 — 아직 못 보낸 입력이 있으면 그 값을 우선 보여 준다 */\n", "")
script = must_replace(script, "        shareDraftFlushAll();              /* v24 — 못 보낸 입력(새로고침 전 등)이 있으면 지금 보낸다 */\n", "")

# (m) 2번 탭 — 목록·선택·카드 (v29 v24 공유함 카드 → 상품 다운 카드)
script = between(script, find_line(src, "2면 목록 — 검색"),
                 find_line(src, "var descOpen = {}"),
                 part("share_ui.js").rstrip() + "\n", include_end=True)

# (n) 공유 문구 — 당근용 한 가지로 단순화 (타사 거래처용 분기 제거)
script = must_replace(script, "  /* 문구 — 당근은 짧게, " + W_BJ + "은 제목·해시태그까지 (둘 다 항상 한국어) */",
                      "  /* 문구 — 당근 판매글 (항상 한국어) */")
script = between(script, "  function shareText(x, ch) {", script[script.index("  /* ── 오픈마켓 필수값"):].split("\n")[0], """  function shareText(x) {
    var lines = [], meas = shareMeas(x), price = sharePriceOf(x);
    var body = shareBodyOf(x), note = shareNoteOf(x);
    lines.push(noLabel(x.no) || 'No.');
    if (note) lines.push(note);
    meas.forEach(function (m) { lines.push(m); });
    if (price) lines.push(price.toLocaleString('en-US') + '원');
    if (body) lines.push('', body);
    return lines.join('\\n');
  }
""")
# 오픈마켓 필수값·차단·복사(제목/가단총장 문구) 블록 → 가단·총장 복사만 남긴다
i_om = script.index(script[script.index("  /* ── 오픈마켓 필수값"):].split("\n")[0])
i_ai = script.index("  /* 🤖 AI 재분석 — 카드의 분할컷으로 제목·상세내용을 다시 쓴다")
script = script[:i_om] + """  /* 📋 가단·총장 복사 — 맨 위에 품번, 그다음 가단·총장(cm/inch) */
  function shareMeasText(x) {
    var lines = [];
    var no = String(x.no || '').trim();
    var chest = shareChestOf(x), len = shareLenOf(x);
    if (no) lines.push(no);
    if (numOk(chest)) lines.push('가슴단면 ' + fmtCm(chest) + 'cm (' + toInch(chest) + '")');
    if (numOk(len)) lines.push('총장 ' + fmtCm(len) + 'cm (' + toInch(len) + '")');
    var size = shareSizeOf(x);
    if (size) lines.push('표기사이즈 ' + size);
    return lines.join('\\n');
  }
""" + script[i_ai:]

# (o) ✅ 완료/타사 거래처 넘기기(v26) 삭제
script = between(script, "  function shareToggleDone(x) {", "  function shareDelete(x) {", "")

# (o2) 매뉴얼 · 큰 상세 · 음성 입력 · 타사 거래처 주소/송장 · CJ/운송장 엑셀 블록 삭제 (새 3탭에서 쓰지 않는다)
script = between(script, comment_line(src, "당근 올리는 법 · 4단계 매뉴얼"), comment_line(src, W_BJ + " 주소 · 송장"), "")
script = between(script, comment_line(src, W_BJ + " 주소 · 송장"), comment_line(src, "사진 공유 (직원"), "")

# (p) 3·4번 탭(v26 타사 거래처 관리 + v28 당근 출고) → 새 🚚 당근 출고 v2 블록(사진 2장 → AI 5칸 → 지시서)
script = between(script, comment_line(src, "v26 시안 · ⚡"),
                 comment_line(src, "이벤트 ═"),
                 part("kship.js").rstrip() + "\n\n")

# (q) bind() 교체
script = between(script, "  function bind() {", "\n" + comment_line(src, "시작 ═"), part("bind.js").rstrip() + "\n")

# (r) 시작(init) 부분 손질
script = must_replace(script, "  document.title = T('드림 당근·" + W_BJ + " 관리');", "  document.title = '🥕 드림 당근셀러';")
script = must_replace(script,
    "  if (wantTab === '" + W_BUNJANG + "' || wantTab === 'share' || wantTab === 'karrot' || wantTab === 'kship' || wantTab === 'capture') setTab(wantTab);",
    "  if (wantTab === 'capture' || wantTab === 'share' || wantTab === 'kship' || wantTab === 'download' || wantTab === 'dispatch' || wantTab === 'karrot') setTab(wantTab);")
# init 순서: renderShare(true) 전에 share.listen 필요 없음 — 그대로 둠. 삭제된 paintChannels/paintAutoMove 호출은
# 함수 자체가 null-guard 라 그대로 둔다.

# (r2) 테스트·검증용 핸들 (이 폰 화면에는 영향 없음)
script = must_replace(script, "  bootSync();\n", "  window.__dk = { state: state, share: share, ks: ks, sync: sync, cloud: sync, readAIKey: readAIKey, items: function () { return items; }, photos: function () { return photos; }, cuts: function () { return cuts; }, ksNormDate: ksNormDate, ksDateGroups: ksDateGroups, ksStatsCalc: ksStatsCalc, ksDoneDateKey: ksDoneDateKey, ksIsoLabel: ksIsoLabel, renderKs: renderKs, renderShare: renderShare, ksSalesOpen: ksSalesOpen, ksStartEdit: ksStartEdit, shareUndo: shareUndo };\n  bootSync();\n")

# (s) Firestore 경로 — shops/dream → shops/dream-karrot-only (SHOP)
script = script.replace("'shops', 'dream'", "'shops', SHOP")
assert "'shops', 'dream'" not in script

# (t) localStorage·IndexedDB 키 분리 — 같은 github.io 오리진의 dream-karrot(매장) 앱과 겹치지 않게 dkonly_
script = script.replace("dkpw_", "dkonly_")

# ───────────────────────── 5. 조립 ─────────────────────────
out = NEW_HEAD + new_style + "\n</head>\n" + body_part + "\n<script>\n" + script + "\n</script>\n" + suffix
OUT.write_text(out, encoding="utf-8")
print("wrote", OUT, len(out), "chars")
# 금지 문구 점검
bad = [m.group(0) for m in BANNED.finditer(out)]
if bad:
    from collections import Counter
    print("BANNED leftovers:", Counter(bad))
    for m in list(BANNED.finditer(out))[:15]:
        p = m.start()
        print("  ...", out[max(0, p - 60):p + 60].replace("\n", " "))
else:
    print("banned words: 0")
