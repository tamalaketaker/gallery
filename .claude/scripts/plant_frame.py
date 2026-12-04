"""全画面表示の額縁（ツタと草のペン画、白黒）の SVG を作る。

使い方: python3 .claude/scripts/plant_frame.py
  → style.css の plant-frame:start 〜 end の間に貼る CSS 変数を出力する。
    --pf-vine:  四辺を一周するツタ（border-image、9 分割、1 マス 32。四隅 32×32、辺は 96×32 のタイル）
    --pf-ivy1:  左上の角のツタの茂み（7×5 単位）
    --pf-ivy2:  右下の角のツタの茂み（3×6 単位）
    --pf-weed:  左下の草むらと花（5×2 単位）
  python3 .claude/scripts/plant_frame.py <出力フォルダ> で、確認用に SVG ファイルも書き出す。
32 を 1 単位とし、CSS で縁の幅（--fb）に合わせて拡大する。乱数の種を固定しているので、毎回同じ絵になる。
植物は縁の帯の中だけに描く（写真に重ねない）。
"""
import math
import os
import random
import sys

INK = '#ECEAE4'


def f(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


def J(j):
    return random.uniform(-j, j)


def smooth(points):
    """点列をなめらかにつなぐ（二次曲線）"""
    d = f'M{f(points[0][0])} {f(points[0][1])}'
    for i in range(1, len(points) - 1):
        (ax, ay), (bx, by) = points[i], points[i + 1]
        d += f'Q{f(ax)} {f(ay)} {f((ax + bx) / 2)} {f((ay + by) / 2)}'
    return d + f'L{f(points[-1][0])} {f(points[-1][1])}'


def leaf(x, y, ang, s):
    """ツタの葉（3 つに分かれた形）。上向きが基準。中は黒で塗って後ろを隠す"""
    pts = [(0, 0), (-.5 * s, -.3 * s), (-.62 * s, -.62 * s), (-.3 * s, -.62 * s), (0, -1.05 * s),
           (.3 * s, -.62 * s), (.62 * s, -.62 * s), (.5 * s, -.3 * s)]
    c, sn = math.cos(ang), math.sin(ang)
    rot = [(x + px * c - py * sn + J(.25), y + px * sn + py * c + J(.25)) for px, py in pts]
    d = f'M{f(rot[0][0])} {f(rot[0][1])}'
    for i in range(1, len(rot) + 1):
        a, b = rot[i - 1], rot[i % len(rot)]
        d += f'Q{f(a[0])} {f(a[1])} {f((a[0] + b[0]) / 2)} {f((a[1] + b[1]) / 2)}'
    vein = f'M{f(x)} {f(y)}L{f(x + .8 * s * sn)} {f(y - .8 * s * c)}'
    return d + 'Z', vein


def leaf_at(points, i, side, s, lean=.45):
    """点列の i 番目に、茎の横（side: 1 / -1）へ葉をつける"""
    (ax, ay), (bx, by) = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
    t = math.atan2(by - ay, bx - ax)
    ang = t + side * (math.pi / 2 - lean) + math.pi / 2
    return leaf(points[i][0], points[i][1], ang + J(.25), s)


def curl(x, y, r, turns=1.4, cw=1):
    """巻きひげ（小さなうず巻き）"""
    pts = []
    n = 14
    for i in range(n + 1):
        t = i / n
        a = cw * t * turns * 2 * math.pi
        rr = r * (1 - t * .8)
        pts.append((x + math.cos(a) * rr - r, y + math.sin(a) * rr))
    return smooth(pts)


def berries(x, y, n=3, r=1.3):
    out = ''
    for k in range(n):
        a = k * 2.2 + J(.4)
        cx, cy = x + math.cos(a) * r * 1.6, y + math.sin(a) * r * 1.6
        out += f'M{f(cx + r)} {f(cy)}a{f(r)} {f(r)} 0 1 0 -{f(2 * r)} 0a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0Z'
    return out


def grass(x, y, up=-1, n=None, h=6):
    """草: 根元 (x, y) から伸びる葉"""
    out = []
    n = n or random.randint(3, 5)
    for i in range(n):
        lean = (i - (n - 1) / 2) * random.uniform(1.2, 2) + J(.6)
        hh = h * random.uniform(.6, 1.05)
        tip = (x + lean * 1.6, y + up * hh)
        ctrl = (x + lean * .3, y + up * hh * .6)
        out.append(f'M{f(x + J(.4))} {f(y)}Q{f(ctrl[0])} {f(ctrl[1])} {f(tip[0])} {f(tip[1])}')
    return ''.join(out)


def svg(w, h, body, opacity=.85):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'stroke="{INK}" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity}">{body}</svg>')


def layers(stems, leaves, veins, extra='', fills=''):
    return (f'<path d="{stems}" fill="none" stroke-width="1.5"/>'
            f'<path d="{extra}" fill="none" stroke-width="1.1"/>'
            f'<path d="{leaves}" fill="#000" stroke-width="1.3"/>'
            f'<path d="{fills}" fill="#000" stroke-width="1.1"/>'
            f'<path d="{veins}" fill="none" stroke-width=".9" opacity=".75"/>')


# ---------------- 四辺を一周するツタ（border-image） ----------------
random.seed(5)
L = 96


def wave(amp, phase, k=2, n=48):
    """タイルの両端で y=16 になる（つなぎ目がずれない）波"""
    return [(L * i / n, 16 + amp * math.sin(2 * math.pi * k * i / n + phase)) for i in range(n + 1)]


main = wave(4.2, 0)
thin = wave(3.2, math.pi)  # 逆位相の細い茎（絡み合う）
leaves, veins = [], []
for i, side, s in ((5, 1, 9.5), (11, -1, 8.5), (17, 1, 9), (23, -1, 10), (29, 1, 8.5), (35, -1, 9.5), (41, 1, 8)):
    d, v = leaf_at(main, i, side, s)
    leaves.append(d)
    veins.append(v)
for i, side, s in ((8, -1, 6), (26, 1, 6.5), (38, -1, 5.5)):
    d, v = leaf_at(thin, i, side, s)
    leaves.append(d)
    veins.append(v)
extra = curl(47, 8.5, 2.6) + curl(70, 24, 2.4, cw=-1)
edge = (f'<g id="e"><path d="{smooth(main)}" fill="none" stroke-width="1.5"/>'
        f'<path d="{smooth(thin)}" fill="none" stroke-width="1.1"/>'
        f'<path d="{extra}" fill="none" stroke-width="1"/>'
        f'<path d="{"".join(leaves)}" fill="#000" stroke-width="1.3"/>'
        f'<path d="{"".join(veins)}" fill="none" stroke-width=".9" opacity=".75"/></g>')
# 角: 上の辺の茎 (32,16) と左の辺の茎 (16,32) を、ひとまわりする弧でつなぐ。葉と実を添える
c_leaf, c_vein = leaf(21.5, 21.5, -math.pi / 4, 9.5)  # 弧の中ほどから角の方へ
corner = (f'<g id="c"><path d="M32 16C22 16 16 22 16 32" fill="none" stroke-width="1.5"/>'
          f'<path d="M32 16C24 15 17 20 15.5 26" fill="none" stroke-width="1.1"/>'
          f'<path d="{c_leaf}" fill="#000" stroke-width="1.3"/>'
          f'<path d="{c_vein}" fill="none" stroke-width=".9" opacity=".75"/>'
          f'<path d="{berries(26.5, 26.5, 3, 1.1)}" fill="#000" stroke-width="1"/></g>')
W = L + 64
uses = (f'<use href="#c"/><use href="#c" transform="translate({W} 0) scale(-1 1)"/>'
        f'<use href="#c" transform="translate(0 {W}) scale(1 -1)"/><use href="#c" transform="translate({W} {W}) scale(-1 -1)"/>'
        f'<use href="#e" transform="translate(32 0)"/><use href="#e" transform="translate({W - 32} {W}) rotate(180)"/>'
        f'<use href="#e" transform="translate(0 {W - 32}) rotate(-90)"/><use href="#e" transform="translate({W} 32) rotate(90)"/>')
VINE = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{W}" viewBox="0 0 {W} {W}" '
        f'stroke="{INK}" stroke-linecap="round" stroke-linejoin="round" opacity=".85"><defs>{edge}{corner}</defs>{uses}</svg>')


# ---------------- 角の茂み ----------------
def path_along(x0, y0, x1, y1, n, amp, phase=0):
    pts = []
    for i in range(n + 1):
        t = i / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        nx, ny = -(y1 - y0), x1 - x0
        ln = math.hypot(nx, ny)
        w = math.sin(t * math.pi * 3 + phase) * amp + J(amp * .25)
        pts.append((x + nx / ln * w, y + ny / ln * w))
    return pts


def bush(seed, wu, hu, runs, extra_fn=None):
    random.seed(seed)
    stems, leaves, veins = [], [], []
    for (x0, y0, x1, y1, n, amp, ph, sz) in runs:
        pts = path_along(x0, y0, x1, y1, n, amp, ph)
        stems.append(smooth(pts))
        side = 1
        for i in range(1, len(pts)):
            d, v = leaf_at(pts, i, side, random.uniform(*sz))
            leaves.append(d)
            veins.append(v)
            side = -side
    extra, fills = extra_fn() if extra_fn else ('', '')
    return svg(wu * 32, hu * 32, layers(''.join(stems), ''.join(leaves), ''.join(veins), extra, fills))


IVY1 = bush(3, 7, 5, [
    (8, 12, 200, 14, 13, 3.5, .3, (9, 12.5)),
    (12, 8, 14, 150, 9, 3, 1.4, (8.5, 11.5)),
    (40, 20, 120, 10, 7, 2.5, 2.2, (6.5, 8.5)),
], lambda: (curl(150, 26, 3) + curl(26, 96, 3, cw=-1), berries(60, 26, 3, 1.4) + berries(22, 60, 3, 1.4)))
IVY2 = bush(8, 3, 6, [
    (80, 184, 82, 24, 10, 3, .8, (8.5, 11.5)),
    (84, 182, 20, 178, 4, 2.5, 2, (8, 10)),
], lambda: (curl(74, 60, 3), berries(76, 150, 3, 1.4)))


def weed_svg(seed):
    random.seed(seed)
    w, h = 160, 64
    d = (grass(40, 63, -1, 7, 26) + grass(58, 63, -1, 5, 18) + grass(78, 63, -1, 4, 13)
         + grass(22, 63, -1, 4, 15) + grass(104, 63, -1, 3, 10) + grass(124, 63, -1, 3, 8))
    # 小さな花: 茎と、5 枚の花びら
    def flower(cx, cy, r, stem_to):
        petals = ''.join(f'M{f(cx)} {f(cy)}m{f(math.cos(a) * r)} {f(math.sin(a) * r)}a{f(r * .55)} {f(r * .55)} 0 1 0 .01 0Z'
                         for a in [k * 2 * math.pi / 5 - math.pi / 2 for k in range(5)])
        return f'M{f(cx)} {f(cy + r)}Q{f(cx - 1.5)} {f((cy + stem_to) / 2)} {f(cx - .5)} {f(stem_to)}', petals
    s1, p1 = flower(48, 30, 2.6, 63)
    s2, p2 = flower(90, 42, 2.1, 63)
    return svg(w, h, f'<path d="{d}{s1}{s2}" fill="none" stroke-width="1.5"/>'
                     f'<path d="{p1}{p2}" fill="#000" stroke-width="1.1"/>')


WEED = weed_svg(21)
ARTS = (('vine', VINE), ('ivy1', IVY1), ('ivy2', IVY2), ('weed', WEED))


def css_url(s):
    return 'url("data:image/svg+xml,' + s.replace('"', "'").replace('#', '%23').replace('<', '%3C').replace('>', '%3E') + '")'


if __name__ == '__main__':
    if len(sys.argv) > 1:
        os.makedirs(sys.argv[1], exist_ok=True)
        for name, s in ARTS:
            open(os.path.join(sys.argv[1], name + '.svg'), 'w').write(s)
    for name, s in ARTS:
        print(f'  --pf-{name}: {css_url(s)};')
