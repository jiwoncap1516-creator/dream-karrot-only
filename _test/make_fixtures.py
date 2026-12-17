"""테스트용 가짜 사진 픽스처 (옷 두 벌이 나란히 있는 사진 + 판매 캡처 2장)"""
import pathlib
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
FX = HERE / "fixtures"
FX.mkdir(exist_ok=True)


def garments():
    im = Image.new("RGB", (900, 700), (238, 232, 222))
    d = ImageDraw.Draw(im)
    # 왼쪽 옷 (네이비 셔츠)
    d.rectangle([60, 70, 400, 640], fill=(70, 92, 130))
    d.polygon([(60, 70), (400, 70), (330, 180), (130, 180)], fill=(90, 112, 150))
    d.line([(230, 180), (230, 640)], fill=(40, 56, 80), width=6)
    for y in (240, 320, 400, 480, 560):
        d.ellipse([222, y - 6, 238, y + 6], fill=(240, 240, 240))
    # 오른쪽 옷 (베이지 패딩)
    d.rectangle([500, 70, 840, 640], fill=(205, 184, 154))
    d.polygon([(500, 70), (840, 70), (770, 170), (570, 170)], fill=(224, 206, 180))
    d.line([(670, 170), (670, 640)], fill=(170, 148, 118), width=6)
    for y in (230, 310, 390, 470, 550):
        d.line([(510, y), (830, y)], fill=(184, 162, 132), width=4)
    im.save(FX / "two_garments.jpg", quality=90)

    # 판매 캡처 1 (상품글) — 초록 헤더 + 베이지 옷 사진 + 가격
    s1 = Image.new("RGB", (900, 1400), (255, 255, 255))
    d = ImageDraw.Draw(s1)
    d.rectangle([0, 0, 900, 150], fill=(255, 111, 15))
    d.rectangle([40, 190, 860, 900], fill=(214, 196, 168))
    d.ellipse([330, 260, 570, 500], fill=(240, 228, 208))
    d.rectangle([320, 500, 580, 860], fill=(198, 176, 144))
    d.rectangle([40, 960, 860, 964], fill=(230, 230, 230))
    d.text((50, 1000), "K2 FUR HOOD PADDING BEIGE 95", fill=(30, 30, 30))
    d.text((50, 1120), "40,000 won", fill=(200, 60, 0))
    s1.save(FX / "sale_listing.jpg", quality=88)

    # 판매 캡처 2 (수거정보) — 딥 그린 헤더 + 당근 오렌지 블록
    s2 = Image.new("RGB", (900, 1400), (248, 250, 246))
    d = ImageDraw.Draw(s2)
    d.rectangle([0, 0, 900, 140], fill=(15, 81, 50))
    d.rounded_rectangle([60, 230, 840, 560], radius=30, fill=(255, 241, 230), outline=(255, 111, 15), width=5)
    d.rounded_rectangle([60, 650, 840, 980], radius=30, fill=(232, 243, 236), outline=(20, 108, 67), width=5)
    d.text((100, 360), "Karrot pickup 144-dong", fill=(20, 108, 67))
    d.text((100, 780), "Pickup 12/17 (Thu)", fill=(15, 81, 50))
    s2.save(FX / "sale_pickup.jpg", quality=88)
    print("fixtures:", sorted(p.name for p in FX.iterdir()))


def garment_six():
    """분할 테스트용 옷 사진 6장 (900x1200)"""
    colors = [(70, 92, 130), (205, 184, 154), (60, 60, 60),
              (160, 60, 60), (236, 236, 230), (80, 130, 90)]
    for i, c in enumerate(colors):
        im = Image.new("RGB", (900, 1200), (238, 232, 222))
        d = ImageDraw.Draw(im)
        d.rectangle([150, 160, 750, 1040], fill=c)
        d.polygon([(150, 160), (750, 160), (640, 300), (260, 300)],
                  fill=tuple(min(255, v + 22) for v in c))
        d.line([(450, 300), (450, 1040)], fill=tuple(max(0, v - 30) for v in c), width=8)
        d.rectangle([280, 90, 620, 150], fill=(250, 250, 250))
        d.text((300, 108), "LABEL %d  SIZE L" % (i + 1), fill=(30, 30, 30))
        im.save(FX / ("g%d.jpg" % (i + 1)), quality=88)


def karrot_v2_shots():
    """3번 탭(🚚 당근 출고 v2) 테스트용 사진 2장 — ① 상품 사진 · ② 수거 정보.
       확정 시안(work/_karrot_kship_v2_preview/assets)에서 잘라 둔 실제 캡처가 있으면 그대로 쓰고,
       없으면 비슷한 그림을 그려 만든다."""
    src = HERE.parent.parent / "_karrot_kship_v2_preview" / "assets"
    for a, b in (("jacket.jpg", "ks_product.jpg"), ("pickup.jpg", "ks_pickup.jpg")):
        s = src / a
        if s.exists():
            Image.open(s).convert("RGB").save(FX / b, quality=90)
            continue
        im = Image.new("RGB", (520, 360), (232, 226, 214))
        d = ImageDraw.Draw(im)
        if b == "ks_product.jpg":
            d.rectangle([90, 40, 430, 330], fill=(205, 184, 154))
            for y in (110, 170, 230, 290):
                d.line([(100, y), (420, y)], fill=(184, 162, 132), width=5)
        else:
            d.rectangle([130, 90, 390, 300], fill=(200, 170, 130))
            d.text((170, 180), "KARROT 604D", fill=(40, 40, 40))
        im.save(FX / b, quality=90)
    print("karrot v2 shots:", (FX / "ks_product.jpg").exists(), (FX / "ks_pickup.jpg").exists())


if __name__ == "__main__":
    garment_six()
    garments()
    karrot_v2_shots()
    print("fixtures:", sorted(p.name for p in FX.iterdir()))

