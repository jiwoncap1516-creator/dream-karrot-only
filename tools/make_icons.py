"""🥕 드림 당근셀러 앱 아이콘 생성 — 딥 에메랄드 배경 + 당근 + '셀러' 배지.
   icon-source.png (1024) → icon-512.png / icon-192.png / icon-180.png
"""
import math
import pathlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
CJK = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def gradient(size, c0, c1):
    img = Image.new("RGB", (size, size), c0)
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x * 0.45 + y * 0.55) / size
            px[x, y] = lerp(c0, c1, min(1.0, max(0.0, t)))
    return img


def carrot_layer(size=1024):
    """투명 레이어에 똑바로 선 당근을 그리고 살짝 기울인다."""
    S = size
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = S // 2

    # 당근 몸통 (위는 둥글고 아래로 뾰족)
    body = []
    top_y, tip_y = int(S * 0.34), int(S * 0.80)
    half_top = int(S * 0.145)
    # 왼쪽 가장자리
    pts = []
    for i in range(0, 101, 2):
        t = i / 100.0
        y = top_y + (tip_y - top_y) * t
        # 폭: 위에서 완만히 줄다가 끝에서 뾰족
        w = half_top * (1 - t) ** 0.72
        pts.append((cx - w, y))
    pts.append((cx, tip_y + int(S * 0.052)))
    for i in range(100, -1, -2):
        t = i / 100.0
        y = top_y + (tip_y - top_y) * t
        w = half_top * (1 - t) ** 0.72
        pts.append((cx + w, y))
    d.polygon(pts, fill=(255, 111, 15, 255))
    # 위쪽 둥근 어깨
    d.ellipse([cx - half_top, top_y - int(S * 0.055), cx + half_top, top_y + int(S * 0.065)],
              fill=(255, 111, 15, 255))

    # 몸통 음영 (오른쪽 어둡게)
    shade = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.polygon([(cx + int(half_top * 0.25), top_y), (cx + half_top, top_y),
                (cx + int(half_top * 0.30), tip_y + int(S * 0.03)), (cx, tip_y + int(S * 0.052))],
               fill=(214, 78, 0, 110))
    shade.putalpha(shade.getchannel("A"))
    layer = Image.alpha_composite(layer, Image.composite(shade, Image.new("RGBA", (S, S), (0, 0, 0, 0)), shade.getchannel("A")))
    d = ImageDraw.Draw(layer)

    # 결(줄무늬)
    for t in (0.22, 0.42, 0.62, 0.80):
        y = top_y + (tip_y - top_y) * t
        w = half_top * (1 - t) ** 0.72
        d.line([(cx - w * 0.78, y), (cx - w * 0.05, y + int(S * 0.012))], fill=(214, 78, 0, 190), width=max(4, int(S * 0.011)))
        if t < 0.7:
            d.line([(cx + w * 0.10, y + int(S * 0.014)), (cx + w * 0.76, y + int(S * 0.002))], fill=(214, 78, 0, 190), width=max(4, int(S * 0.011)))

    # 잎 (3갈래)
    leaf_top = top_y - int(S * 0.045)
    leaves = [
        (cx - int(S * 0.075), leaf_top, cx - int(S * 0.185), leaf_top - int(S * 0.175), int(S * 0.060)),
        (cx + int(S * 0.075), leaf_top, cx + int(S * 0.190), leaf_top - int(S * 0.160), int(S * 0.060)),
        (cx, leaf_top + int(S * 0.005), cx + int(S * 0.015), leaf_top - int(S * 0.215), int(S * 0.066)),
    ]
    for (x0, y0, x1, y1, wd) in leaves:
        # 잎 하나: 잎꼭지에서 끝으로 가는 곡선 잎
        ang = math.atan2(y1 - y0, x1 - x0)
        nx, ny = -math.sin(ang), math.cos(ang)
        tip = (x1, y1)
        midx, midy = (x0 + x1) / 2, (y0 + y1) / 2
        p1 = (midx + nx * wd, midy + ny * wd)
        p2 = (midx - nx * wd, midy - ny * wd)
        for k in range(int(S * 0.07)):
            pass
        d.polygon([(x0, y0), p1, tip, p2], fill=(104, 211, 145, 255))
        # 잎맥
        d.line([(x0, y0), (x1, y1)], fill=(52, 168, 97, 255), width=max(3, int(S * 0.008)))

    # 기울이기
    layer = layer.rotate(-18, resample=Image.BICUBIC, expand=False, center=(cx, int(S * 0.52)))
    return layer


def make():
    S = 1024
    bg = gradient(S, (20, 108, 67), (15, 81, 50)).convert("RGBA")  # #146C43 → #0F5132

    # 은은한 하이라이트
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-int(S * 0.35), -int(S * 0.45), int(S * 0.72), int(S * 0.5)], fill=(255, 255, 255, 26))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    bg = Image.alpha_composite(bg, glow)

    # 테두리 링 (세련된 포인트)
    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.rounded_rectangle([int(S * 0.055), int(S * 0.055), int(S * 0.945), int(S * 0.945)],
                         radius=int(S * 0.20), outline=(255, 255, 255, 34), width=int(S * 0.012))
    bg = Image.alpha_composite(bg, ring)

    # 당근
    car = carrot_layer(S)
    bg = Image.alpha_composite(bg, car)

    # 아래 '셀러' 배지 — 웜 화이트 알약 + 딥 그린 글자
    d = ImageDraw.Draw(bg)
    pw, ph = int(S * 0.44), int(S * 0.135)
    px0, py0 = (S - pw) // 2, int(S * 0.795)
    d.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph // 2, fill=(255, 249, 240, 255))
    d.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=ph // 2, outline=(255, 111, 15, 255), width=int(S * 0.011))
    font = ImageFont.truetype(CJK, int(ph * 0.56))
    txt = "셀러"
    bb = d.textbbox((0, 0), txt, font=font, stroke_width=2)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text(((S - tw) // 2 - bb[0], py0 + (ph - th) // 2 - bb[1]), txt, font=font,
           fill=(15, 81, 50, 255), stroke_width=2, stroke_fill=(15, 81, 50, 255))

    src = bg.convert("RGB")
    src.save(ROOT / "icon-source.png")
    for sz, name in ((512, "icon-512.png"), (192, "icon-192.png"), (180, "icon-180.png")):
        im = src.resize((sz, sz), Image.LANCZOS)
        im.save(ROOT / name, optimize=True)
    print("icons written", [p.name for p in ROOT.glob("icon-*.png")])


if __name__ == "__main__":
    make()
