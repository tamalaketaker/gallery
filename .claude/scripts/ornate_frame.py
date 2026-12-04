"""全画面表示の額縁（唐草の装飾フレーム、白黒）の SVG を作る。

使い方: python3 .claude/scripts/ornate_frame.py
  → style.css の ornate-frame:start 〜 end の間に貼る CSS 変数を出力する。
    --of-frame: 縁（border-image、9 分割、1 マス 32。四隅 32×32、辺は 96×32 のタイル）。
                内側に太線と細線の二重線（角は閉じる）、外側に細い線と小さな葉。
    --of-tl / --of-tr / --of-bl / --of-br: 四隅の唐草（4×4 単位）
    --of-ct / --of-cb: 上下の辺の中央の飾り（6×1 単位）、--of-cl / --of-cr: 左右の辺の中央（1×6 単位）
    --of-flourish: 全画面の下のタグ（二重線の札）の左右に添える唐草（右は反転して使う）
    --of-crest: 「タグ追加」の札の上下の冠、--of-curl-*: タグのメニューの四隅の渦、--of-spray-*: Exif の窓の四隅の葉、
    --of-drop: メニューの上辺の中央の飾り（同じ語彙で、場所ごとに少しずつ変える）
    --of-info-top / --of-info-bottom / --of-rosette: Exif の窓の外側の線に組み込む飾り（上下の中央と四隅）
    --of-cell-*: 一覧の写真の額縁の四隅の小さな飾り。画面全体の大きな額縁は --of-frame と --of-tl 〜 br を小さく使う
  python3 .claude/scripts/ornate_frame.py <出力フォルダ> で、確認用に SVG ファイルも書き出す。

32 を 1 単位とし、CSS で縁の幅（--fb）に合わせて拡大する。縁の帯は外側から 0〜21 が飾り、23〜26.5 が太線、
29.4 が細線。飾りは黒い縁取り（後ろの線を隠す）付きで重ねる。写真には重ねない。
渦巻きは曲がり具合を少しずつ強めて自然に巻き込ませ、葉は炎のような形で、根元から先へ細くなる。
"""
import math
import os
import random
import sys

random.seed(4)
INK = '#ECEAE4'


def f(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


def poly(pts):
    """閉じた形。角を丸めるため、中点を通る二次曲線でつなぐ"""
    n = len(pts)
    mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    m0 = mid(pts[-1], pts[0])
    d = f'M{f(m0[0])} {f(m0[1])}'
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        m = mid(a, b)
        d += f'Q{f(a[0])} {f(a[1])} {f(m[0])} {f(m[1])}'
    return d + 'Z'


BOX = [1e9, 1e9, -1e9, -1e9]  # 描いた範囲（はみ出しの確認用）


def ribbon(center, width):
    """中心線 center に沿って、幅 width(t)（t: 0〜1）の帯（塗りつぶす形）を作る"""
    n = len(center)
    left, right = [], []
    for i, (x, y) in enumerate(center):
        a = center[max(0, i - 1)]
        b = center[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        w = width(i / (n - 1)) / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    for x, y in left + right:
        BOX[0], BOX[1], BOX[2], BOX[3] = min(BOX[0], x), min(BOX[1], y), max(BOX[2], x), max(BOX[3], y)
    return poly(left + right[::-1])


def curve(x, y, heading, length, k0, k1, power=2.5, step=1.0):
    """曲がり具合を k0 から k1 へ強めながら進む線（渦巻き）"""
    pts = [(x, y)]
    th = heading
    s = 0
    while s < length:
        t = s / length
        th += (k0 + (k1 - k0) * t ** power) * step
        x += math.cos(th) * step
        y += math.sin(th) * step
        pts.append((x, y))
        s += step
    return pts


def spiral(x0, y0, lead, R, turns, up=True, west=False, end=.22, wave=0):
    """(x0, y0) から横へ lead だけ進み、半径 R から小さくなりながら turns 回巻く渦。
    up: 上（外側）へ巻く。west: 左へ進む"""
    sx = -1 if west else 1
    pts = []
    n = max(2, int(lead / 2))
    for i in range(n):
        t = i / n
        pts.append((x0 + sx * lead * t, y0 + wave * math.sin(t * math.pi)))
    cx, cy = x0 + sx * lead, y0 + (-R if up else R)
    total = turns * 2 * math.pi
    m = int(turns * 16)
    for i in range(m + 1):
        t = i / m
        r = R * (1 - (1 - end) * t ** .8)
        a = t * total
        # 進む向きから巻き始める: 下（上へ巻くとき）の点から反時計回り（画面上）
        if up:
            px, py = cx + sx * r * math.sin(a), cy + r * math.cos(a)
        else:
            px, py = cx + sx * r * math.sin(a), cy - r * math.cos(a)
        pts.append((px, py))
    return pts


def stem(x, y, heading, length, k0, k1, w0, w1=.5, power=2.5):
    pts = curve(x, y, heading, length, k0, k1, power)
    pts = pts[::2] + ([pts[-1]] if len(pts) % 2 == 0 else [])  # 形を出すのは 2 つおきの点で足りる
    return ribbon(pts, lambda t: w0 + (w1 - w0) * t), pts


def leaf(x, y, ang, length, width, bend=.5):
    """炎のような葉: 根元は細く、中ほどで太く、先は反りながらとがる"""
    pts = curve(x, y, ang, length, 0, bend / length * 6, power=1.6, step=length / 10)
    return ribbon(pts, lambda t: width * (math.sin(math.pi * min(1, t * 1.15)) ** .9) * (1 - t * .35) + .25)


def bead(x, y, r):
    return f'M{f(x + r)} {f(y)}a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0Z'


def at(pts, s):
    """線上の s 番目の点と、その向き"""
    i = max(1, min(len(pts) - 1, int(s)))
    (ax, ay), (bx, by) = pts[i - 1], pts[i]
    return bx, by, math.atan2(by - ay, bx - ax)


def mirror_diag(d):
    """パスの x と y を入れ替える（角の唐草を対角線で折り返す）"""
    import re
    nums = re.findall(r'[A-Za-z]|-?\d*\.?\d+', d)
    out, buf = [], []
    for tok in nums:
        if tok.isalpha():
            out += buf
            buf = []
            out.append(tok)
        else:
            buf.append(tok)
            if len(buf) == 2:
                out += [buf[1], buf[0]]
                buf = []
    out += buf
    s = ''
    for tok in out:
        s += tok if tok.isalpha() else (' ' if s and not s[-1].isalpha() else '') + tok
    return s


# ---------------- 四隅の唐草（外側の角が (0,0)、上の辺に沿う半分を作り、対角線で折り返す） ----------------
def corner_half():
    parts = []
    main = spiral(16, 14.5, 58, 7, 1.55, up=True, wave=-2)
    parts.append(ribbon(main, lambda t: 4.6 - 3.4 * t))
    n = len(main)
    # 外側（上）へ反り返る大きな葉と、内側の小さな葉
    for k, side, ln, wd in ((.08, -1, 13, 6.6), (.2, -1, 12, 6.2), (.32, -1, 10.5, 5.4), (.14, 1, 5, 3.8), (.27, 1, 4.6, 3.4),
                            (.62, 1, 6, 3.6)):
        x, y, th = at(main, k * n)
        ang = th + math.pi + side * .85
        parts.append(leaf(x, y, ang, ln, wd, bend=side * -1.1))
    # 下へ巻く小さな渦（途中から枝分かれ）
    x, y, th = at(main, .36 * n)
    small = spiral(x, y, 4, 3.2, 1.3, up=False, west=True)
    parts.append(ribbon(small, lambda t: 2.4 - 1.8 * t))
    return parts


def corner_svg():
    half = corner_half()
    other = [mirror_diag(d) for d in half]
    # 角の扇形の葉と、小さな玉
    fan = [leaf(15, 15, -math.pi * .75 + a, ln, wd, bend=b) for a, ln, wd, b in
           ((0, 15, 7.4, 0), (.6, 11, 5.6, .7), (-.6, 11, 5.6, -.7))]
    return ''.join(half + other + fan) + bead(16.5, 16.5, 2.6)


# ---------------- 辺の中央の飾り（上の辺用、幅 192 × 高さ 32、中心 x=96） ----------------
def center_left():
    parts = []
    main = spiral(90, 14.5, 50, 6.6, 1.5, up=True, west=True, wave=-1.5)
    parts.append(ribbon(main, lambda t: 4.2 - 3.1 * t))
    n = len(main)
    for k, side, ln, wd in ((.1, -1, 12, 6), (.24, -1, 10.5, 5.4), (.36, -1, 9, 4.6), (.17, 1, 4.8, 3.6), (.6, 1, 5.5, 3.4)):
        x, y, th = at(main, k * n)
        ang = th + math.pi - side * .85
        parts.append(leaf(x, y, ang, ln, wd, bend=side * 1.1))
    return parts


def mirror_x(d, w):
    import re
    toks = re.findall(r'[A-Za-z]|-?\d*\.?\d+', d)
    out, idx, cmd = [], 0, ''
    # このスクリプトのパスは M/Q/Z と a（円）だけ。M/Q は絶対座標の組、a は相対
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t
            out.append(t)
            i += 1
            continue
        if cmd in 'MQ':
            out += [f(w - float(toks[i])), toks[i + 1]]
            i += 2
        elif cmd == 'a':
            rx, ry, rot, la, sw, dx, dy = toks[i:i + 7]
            out += [rx, ry, rot, la, str(1 - int(sw)), f(-float(dx)), dy]
            i += 7
        else:
            out.append(t)
            i += 1
    s = ''
    for tok in out:
        s += tok if tok.isalpha() else (' ' if s and not s[-1].isalpha() else '') + tok
    return s


def center_svg_body():
    left = center_left()
    right = [mirror_x(d, 192) for d in left]
    fan = [leaf(96, 16, -math.pi / 2 + a, ln, wd, bend=b) for a, ln, wd, b in
           ((0, 13.5, 7, 0), (.55, 11, 5.6, .8), (-.55, 12.5, 6, -.8), (1.1, 9, 4.6, .9), (-1.1, 9, 4.6, -.9))]
    return ''.join(left + right + fan) + bead(96, 16, 3)


def ornament(w, h, body, transform='', halo='#000'):
    """黒い縁取り（後ろの線を隠す）→ 白い本体の順に重ねる"""
    g = f'<g transform="{transform}">' if transform else '<g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<defs><path id="o" d="{body}"/></defs>{g}'
            f'<use href="#o" fill="{halo}" stroke="{halo}" stroke-width="5" stroke-linejoin="round"/>'
            f'<use href="#o" fill="{INK}" fill-opacity=".88"/></g></svg>')


BOX[:] = [1e9, 1e9, -1e9, -1e9]
CORNER = corner_svg()
CORNER_BOX = BOX[:]
S = 128
TL = ornament(S, S, CORNER)
TR = ornament(S, S, CORNER, f'translate({S} 0) scale(-1 1)')
BL = ornament(S, S, CORNER, f'translate(0 {S}) scale(1 -1)')
BR = ornament(S, S, CORNER, f'translate({S} {S}) scale(-1 -1)')
BOX[:] = [1e9, 1e9, -1e9, -1e9]
CENTER = center_svg_body()
CENTER_BOX = BOX[:]
CT = ornament(192, 32, CENTER)
CB = ornament(192, 32, CENTER, 'translate(0 32) scale(1 -1)')
CL = ornament(32, 192, CENTER, 'translate(0 192) rotate(-90)')
CR = ornament(32, 192, CENTER, 'translate(32 0) rotate(90)')

# ---------------- 縁（border-image） ----------------
L = 96
# 外側の細い線は、ゆるく波打つツタにして、山と谷から交互に小さな葉を出す（96 で一周して継ぎ目なくつながる）
vine = [(x, 13 + 2.2 * math.sin(2 * math.pi * x / 32)) for x in range(0, L + 1, 2)]
sprig = ribbon(vine, lambda t: 1.3)
for x in (8, 24, 40, 56, 72, 88):
    y = 13 + 2.2 * math.sin(2 * math.pi * x / 32)
    up = y < 13  # 山（外側）からは外へ、谷（内側）からは内へ、進む向きに傾けて出す
    sprig += leaf(x - 1, y, -.8 if up else .8, 7.5, 3.8, bend=-.7 if up else .7)
edge = (f'<g id="e"><path d="M0 23H{L}V26.5H0Z{sprig}" fill="{INK}" fill-opacity=".88"/>'
        f'<path d="M0 29.4H{L}" fill="none" stroke="{INK}" stroke-opacity=".88" stroke-width="1.2"/></g>')
corner = (f'<g id="c"><path d="M23 23H32V26.5H26.5V32H23Z" fill="{INK}" fill-opacity=".88"/>'
          f'<path d="M32 29.4H29.4V32M32 13H13V32" fill="none" stroke="{INK}" stroke-opacity=".88" stroke-width="1.2"/></g>')
W = L + 64
uses = (f'<use href="#c"/><use href="#c" transform="translate({W} 0) scale(-1 1)"/>'
        f'<use href="#c" transform="translate(0 {W}) scale(1 -1)"/><use href="#c" transform="translate({W} {W}) scale(-1 -1)"/>'
        f'<use href="#e" transform="translate(32 0)"/><use href="#e" transform="translate({W - 32} {W}) rotate(180)"/>'
        f'<use href="#e" transform="translate(0 {W - 32}) rotate(-90)"/><use href="#e" transform="translate({W} 32) rotate(90)"/>')
FRAME = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{W}" viewBox="0 0 {W} {W}">'
         f'<defs>{edge}{corner}</defs>{uses}</svg>')

# ---------------- 全画面の下のタグに添える唐草（右端が札の側。右の分は CSS で左右反転して使う） ----------------
def flourish_body():
    main = spiral(76, 15, 46, 7, 1.5, up=True, west=True, wave=-2)
    parts = [ribbon(main, lambda t: 3.6 - 2.6 * t)]
    n = len(main)
    for k, side, ln, wd in ((.08, -1, 11, 5.6), (.2, 1, 9, 4.8), (.32, -1, 9, 4.6), (.44, 1, 7, 3.8)):
        x, y, th = at(main, k * n)
        parts.append(leaf(x, y, th + math.pi - side * .9, ln, wd, bend=side * 1.0))
    return ''.join(parts) + bead(77.5, 15, 2.4)


FLOURISH = (f'<svg xmlns="http://www.w3.org/2000/svg" width="80" height="30" viewBox="0 0 80 30">'
            f'<path d="{flourish_body()}" fill="{INK}" fill-opacity=".88"/></svg>')


# ---------------- 札・パネルの飾り（同じ唐草の語彙で、場所ごとに少しずつ変える） ----------------
def plain(w, h, body, transform=''):
    """縁取りなし（パネルの内側に置く飾り）"""
    tr = f' transform="{transform}"' if transform else ''
    # 形ごとに別の path にする（1 本にまとめると、重なった所が向きの違いで穴になる）。
    # 薄さはまとめて付ける（形ごとだと重なった所が濃くなる）
    paths = ''.join(f'<path d="M{d}"/>' for d in body.split('M') if d)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<g fill="{INK}" opacity=".88"{tr}>{paths}</g></svg>')


def four(make, w, body):
    """左上の絵から、四隅の分（左上・右上・左下・右下）を作る"""
    return (make(w, w, body), make(w, w, body, f'translate({w} 0) scale(-1 1)'),
            make(w, w, body, f'translate(0 {w}) scale(1 -1)'), make(w, w, body, f'translate({w} {w}) scale(-1 -1)'))


# 「タグ追加」の札の上下に載せる小さな冠（外側。後ろの線を黒で隠す）: 中央の葉と左右の小さな葉、玉
def crest_body(w, y):
    c = w / 2
    parts = [leaf(c, y, -math.pi / 2, 8, 4.6), leaf(c - 1, y, math.pi + .45, 7, 3.4, bend=.8), leaf(c + 1, y, -.45, 7, 3.4, bend=-.8)]
    return ''.join(parts) + bead(c, y, 1.8)


CREST = ornament(28, 14, crest_body(28, 11))

# タグのメニュー: 内側の四隅に、角へ巻き込む小さな渦（上の辺と左の辺から 1 本ずつ）
def curl_half():
    sp = spiral(15, 2, 6, 2.8, 1.25, up=False, west=True)
    return ribbon(sp, lambda t: 1.6 - 1.1 * t)


CURL = curl_half() + mirror_diag(curl_half()) + leaf(2, 2, math.pi / 4, 5.5, 3) + bead(2, 2, 1.2)
CURLS = four(plain, 16, CURL)
# メニューと Exif の上辺の中央に下がる小さな飾り（上の辺から垂れる葉）
DROP = plain(36, 10, leaf(18, 1, math.pi / 2, 7.5, 4.2) + leaf(17, 1.5, math.pi - .35, 9, 3.2, bend=-.9)
             + leaf(19, 1.5, .35, 9, 3.2, bend=.9) + bead(18, 1.6, 1.4))

# Exif の窓: 内側の四隅に、角から内へ広がる 3 枚の葉と小さな渦
SPRAY = (leaf(2, 2, math.pi / 4, 12, 4.2)                                          # 角から内へ
         + ribbon(curve(3, 2.4, 0, 26, 0, .32, power=3), lambda t: 1.7 - 1.2 * t)             # 上の辺に沿う茎（先で少し巻く）
         + ribbon(curve(2.4, 3, math.pi / 2, 26, 0, -.32, power=3), lambda t: 1.7 - 1.2 * t)  # 左の辺に沿う茎
         + leaf(12, 2.6, .75, 7.5, 3.4, bend=.6) + leaf(2.6, 12, math.pi / 2 - .75, 7.5, 3.4, bend=-.6)
         + bead(2, 2, 1.8))
SPRAYS = four(plain, 32, SPRAY)

# Exif の窓の外側の線に組み込む飾り（線をまたいで載せ、パネルの色の縁取りで線を切る）
SHADE = '#1D1D1B'


def info_top_body():
    left = spiral(31, 10, 13, 4.2, 1.4, up=True, west=True, wave=-.8)
    parts = [ribbon(left, lambda t: 2.4 - 1.7 * t)]
    x, y, th = at(left, len(left) * .25)
    parts.append(leaf(x, y, th + math.pi + .9, 6.5, 3.2, bend=-.9))
    x, y, th = at(left, len(left) * .12)
    parts.append(leaf(x, y, th + math.pi - .9, 5, 2.6, bend=.9))
    right = [mirror_x(d, 72) for d in parts]
    fan = [leaf(36, 11, -math.pi / 2, 9, 5), leaf(36, 11, -math.pi / 2 - .75, 7, 3.6, bend=-.7),
           leaf(36, 11, -math.pi / 2 + .75, 7, 3.6, bend=.7), leaf(36, 11, math.pi / 2, 6, 3.4)]
    return ''.join(parts + right + fan) + bead(36, 10.5, 2)


def info_bottom_body():
    left = spiral(22, 6, 9, 3.4, 1.3, up=False, west=True, wave=.6)
    parts = [ribbon(left, lambda t: 2.2 - 1.6 * t)]
    x, y, th = at(left, len(left) * .2)
    parts.append(leaf(x, y, th + math.pi - .9, 5.5, 2.8, bend=.9))
    right = [mirror_x(d, 52) for d in parts]
    return ''.join(parts + right) + leaf(26, 6, math.pi / 2, 8, 4.4) + leaf(26, 6, -math.pi / 2, 4.5, 3) + bead(26, 6, 1.9)


ROSETTE_BODY = ''.join(leaf(7, 7, math.pi / 4 + k * math.pi / 2, 5.5, 3) for k in range(4)) + bead(7, 7, 1.7)
INFO_TOP = ornament(72, 20, info_top_body(), halo=SHADE)
INFO_BOTTOM = ornament(52, 14, info_bottom_body(), halo=SHADE)
ROSETTE = ornament(14, 14, ROSETTE_BODY, halo=SHADE)

# 一覧の写真の額縁の四隅に付ける金具: 角の線に沿って細くなる L 字と、角の玉、内へ向く小さな葉 1 枚。
# 線の上（写真との余白）に載せ、写真にはほとんどかからない。一覧では何十枚も並ぶので、全画面より小さく軽く
def cell_half():
    bar = [(2 + i, 2 + .015 * i * i / 4) for i in range(0, 23, 2)]
    return ribbon(bar, lambda t: 4 - 3.2 * t)


CELL_CORNER = (cell_half() + mirror_diag(cell_half()) + leaf(3.5, 3.5, math.pi / 4, 7.5, 3.8)
               + bead(2.8, 2.8, 3))
CELLS = four(plain, 30, CELL_CORNER)

ARTS = (('frame', FRAME), ('tl', TL), ('tr', TR), ('bl', BL), ('br', BR), ('ct', CT), ('cb', CB), ('cl', CL), ('cr', CR), ('flourish', FLOURISH), ('crest', CREST), ('drop', DROP),
        ('curl-tl', CURLS[0]), ('curl-tr', CURLS[1]), ('curl-bl', CURLS[2]), ('curl-br', CURLS[3]),
        ('spray-tl', SPRAYS[0]), ('spray-tr', SPRAYS[1]), ('spray-bl', SPRAYS[2]), ('spray-br', SPRAYS[3]),
        ('info-top', INFO_TOP), ('info-bottom', INFO_BOTTOM), ('rosette', ROSETTE),
        ('cell-tl', CELLS[0]), ('cell-tr', CELLS[1]), ('cell-bl', CELLS[2]), ('cell-br', CELLS[3]))


def css_url(s):
    return 'url("data:image/svg+xml,' + s.replace('"', "'").replace('#', '%23').replace('<', '%3C').replace('>', '%3E') + '")'


if __name__ == '__main__':
    if len(sys.argv) > 1:
        os.makedirs(sys.argv[1], exist_ok=True)
        for name, s in ARTS:
            open(os.path.join(sys.argv[1], name + '.svg'), 'w').write(s)
    for name, s in ARTS:
        print(f'  --of-{name}: {css_url(s)};')
    print('corner', [round(v, 1) for v in CORNER_BOX], 'center', [round(v, 1) for v in CENTER_BOX], file=sys.stderr)
