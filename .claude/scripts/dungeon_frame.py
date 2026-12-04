"""全画面表示の額縁（石積みのダンジョン風のペン画）の SVG を作る。

使い方: python3 .claude/scripts/dungeon_frame.py
  → style.css に貼る CSS 変数（--df-stone: 石の縁、--df-ivy1 / --df-ivy2: ツタ、--df-weed: 雑草）を出力する。
  python3 .claude/scripts/dungeon_frame.py <出力フォルダ> で、確認用に SVG ファイルも書き出す。
乱数の種を固定しているので、毎回同じ絵になる。

石の縁は border-image（9 分割、1 マス 32）で描く。四隅 32×32、辺は 96×32 のタイルを繰り返す。
ツタと雑草は 32 を 1 単位として描き、CSS で縁の幅（--fb）に合わせて拡大する。
"""
import math
import os
import random
import sys

random.seed(11)
INK = '#ECEAE4'
SW = 1.5      # 石の輪郭の太さ
SW_THIN = .95  # 斜線・ひび


def f(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


def P(pts, close=True):
    return 'M' + ' '.join(f(x) + ' ' + f(y) for x, y in pts) + ('Z' if close else '')


def J(j):
    return random.uniform(-j, j)


def stone(x0, x1, y0, y1, openl=False, openr=False, j=.8, chip=.45):
    """ボロボロの石: 輪郭を揺らし、角を欠き、辺に小さな欠けを入れる"""
    w, h = x1 - x0, y1 - y0
    corners = {'tl': (x0, y0), 'tr': (x1, y0), 'br': (x1, y1), 'bl': (x0, y1)}
    out = []

    def edge(a, b, n):
        pts = []
        for i in range(1, n):
            t = i / n
            pts.append((a[0] + (b[0] - a[0]) * t + J(j), a[1] + (b[1] - a[1]) * t + J(j)))
        # 辺の小さな欠け（V 字）
        if random.random() < .35 and n >= 3:
            k = random.randrange(len(pts) - 1)
            (ax, ay), (bx, by) = pts[k], pts[k + 1]
            mx, my = (ax + bx) / 2, (ay + by) / 2
            nx, ny = -(by - ay), bx - ax
            ln = math.hypot(nx, ny) or 1
            d = random.uniform(1.2, 2.2)
            # 内側へ（石の中心方向）
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if (cx - mx) * nx + (cy - my) * ny < 0:
                d = -d
            pts.insert(k + 1, (mx + nx / ln * d, my + ny / ln * d))
        return pts

    def corner(name, prev_dir, next_dir):
        x, y = corners[name]
        if random.random() < chip:  # 角が欠けている
            c = random.uniform(2, 3.6)
            return [(x + prev_dir[0] * c + J(.3), y + prev_dir[1] * c + J(.3)),
                    (x + next_dir[0] * c + J(.3), y + next_dir[1] * c + J(.3))]
        return [(x + J(j), y + J(j))]

    nx_ = max(2, round(w / 7))
    ny_ = max(2, round(h / 7))
    tl = corner('tl', (0, 1), (1, 0)) if not openl else [(x0, y0)]
    tr = corner('tr', (-1, 0), (0, 1)) if not openr else [(x1, y0)]
    br = corner('br', (0, -1), (-1, 0)) if not openr else [(x1, y1)]
    bl = corner('bl', (1, 0), (0, -1)) if not openl else [(x0, y1)]
    top = edge((x0, y0), (x1, y0), nx_)
    right = edge((x1, y0), (x1, y1), ny_)
    bottom = edge((x1, y1), (x0, y1), nx_)
    left = edge((x0, y1), (x0, y0), ny_)
    if openr:   # 右端で切れる（次のタイルへ続く）: 右の辺は描かない
        return P(br + bottom + bl + left + tl + top + tr, close=False)
    if openl:
        return P(tl + top + tr + right + br + bottom + bl, close=False)
    out = tl + top + tr + right + br + bottom + bl + left
    return P(out)


def hatch(x0, x1, y0, y1, n):
    """右下の影（斜線）"""
    out = []
    for i in range(n):
        s = 3 + i * 2.6
        ax, ay, bx, by = x1 - 1.6 - s, y1 - 1.6, x1 - 1.6, y1 - 1.6 - s
        if ax < x0 + 1.5 or by < y0 + 1.5:
            break
        out.append(f'M{f(ax + J(.3))} {f(ay)}L{f(bx)} {f(by + J(.3))}')
    return ''.join(out)


def crack(x0, x1, y0, y1):
    x, y = random.uniform(x0 + 2, x1 - 2), random.choice([y0 + 1.2, y1 - 1.2])
    pts = [(x, y)]
    dy = 1 if y < (y0 + y1) / 2 else -1
    for _ in range(random.randint(2, 4)):
        x += J(2.2)
        y += dy * random.uniform(1.6, 3)
        if not (y0 + 1 < y < y1 - 1):
            break
        pts.append((x, y))
    return P(pts, close=False) if len(pts) > 1 else ''


def rubble(x0, x1, y0, y1):
    """崩れて抜けた石のあと: 奥の暗がりを細かい斜線（交差）で描き、小石を 1 つ残す"""
    out = []
    for k in range(-12, 24, 2):
        # 右上がりの線と右下がりの線を、穴の範囲に収まるように切る
        for sgn in (1, -1):
            pts = []
            for t in (0, 1):
                x = x0 + 1.5 + k + t * 12
                y = (y1 - 1.5) - t * 12 * 1 if sgn > 0 else (y0 + 1.5) + t * 12
                pts.append((x, y))
            (ax, ay), (bx, by) = pts
            # 範囲で切る
            def clip(ax, ay, bx, by):
                lo, hi = 0.0, 1.0
                for p, q in ((-(bx - ax), ax - (x0 + 1.2)), (bx - ax, (x1 - 1.2) - ax), (-(by - ay), ay - (y0 + 1.2)), (by - ay, (y1 - 1.2) - ay)):
                    if p == 0:
                        if q < 0:
                            return None
                        continue
                    r = q / p
                    if p < 0:
                        lo = max(lo, r)
                    else:
                        hi = min(hi, r)
                if lo >= hi:
                    return None
                return (ax + (bx - ax) * lo, ay + (by - ay) * lo, ax + (bx - ax) * hi, ay + (by - ay) * hi)
            c = clip(ax, ay, bx, by)
            if c:
                out.append(f'M{f(c[0])} {f(c[1])}L{f(c[2])} {f(c[3])}')
    return ''.join(out)


def grass(x, y, up=-1, n=None, h=6):
    """雑草: 根元 (x, y) から up 方向（-1 上 / 1 下）へ伸びる草の葉"""
    out = []
    n = n or random.randint(3, 5)
    for i in range(n):
        lean = (i - (n - 1) / 2) * random.uniform(1.2, 2) + J(.6)
        hh = h * random.uniform(.6, 1.05)
        tip = (x + lean * 1.6, y + up * hh)
        ctrl = (x + lean * .3, y + up * hh * .6)
        out.append(f'M{f(x + J(.4))} {f(y)}Q{f(ctrl[0])} {f(ctrl[1])} {f(tip[0])} {f(tip[1])}')
    return ''.join(out)


# ---------------- 石の縁（border-image） ----------------
L = 96
ya, yb = (3.4, 15.2), (16.8, 28.4)
rowA = [(.9, 20), (21.4, 37), (38.4, 61), (62.4, 75), (76.4, 95.1)]
rowB = [(9.2, 29), (30.4, 51), (52.4, 64), (65.4, 84)]
missing = {('A', 3)}  # 崩れて抜けた石
stones, hatches, cracks, rub = [], [], [], []
for row, ys, items in (('A', ya, rowA), ('B', yb, rowB)):
    for i, (x0, x1) in enumerate(items):
        if (row, i) in missing:
            rub.append(rubble(x0, x1, *ys))
            stones.append(stone(x0 + 1.5, x0 + 4.5, ys[1] - 3.2, ys[1] - .6, j=.4, chip=0))  # 残った小石
            continue
        stones.append(stone(x0, x1, *ys))
        hatches.append(hatch(x0, x1, *ys, random.choice([1, 2, 3])))
        if random.random() < .6:
            cracks.append(crack(x0, x1, *ys))
stones.append(stone(85.4, 96, *yb, openr=True))
stones.append(stone(0, 8, *yb, openl=True))
# 目地から生える雑草（縁の外側に向かって）
weeds = grass(37.7, 15.9, -1, 4, 9) + grass(64.8, 28.7, -1, 3, 7.5)
dots = ''.join(f'M{f(random.uniform(2, 94))} {f(random.choice([random.uniform(5, 14), random.uniform(18, 27)]))}h.01' for _ in range(9))
# 外側の線（ところどころ途切れる）と内側の線
outer = 'M0 1.3H30M33.5 1.3H70M72 1.4H96'
inner = 'M0 30.5H48M51 30.4H96'
edge = (f'<g id="e"><path d="{outer}{inner}" stroke-width="1.4"/>'
        f'<path d="{"".join(stones)}" stroke-width="{SW}"/>'
        f'<path d="{"".join(rub)}" stroke-width=".8" opacity=".4"/>'
        f'<path d="{"".join(hatches)}" stroke-width="{SW_THIN}" opacity=".55"/>'
        f'<path d="{"".join(cracks)}" stroke-width="{SW_THIN}" opacity=".8"/>'
        f'<path d="{weeds}" stroke-width="1.1"/>'
        f'<path d="{dots}" stroke-width="1.3" opacity=".6"/></g>')
cst = stone(3.4, 28.4, 3.4, 28.4, j=.9, chip=.8)
corner = (f'<g id="c"><path d="M1.3 32V1.3H32M30.5 32V30.5H32" stroke-width="1.4"/>'
          f'<path d="{cst}" stroke-width="{SW}"/>'
          f'<path d="M15.9 8.8 23 15.9 15.9 23 8.8 15.9Z" stroke-width="1.2"/>'
          f'<circle cx="15.9" cy="15.9" r="1.8" stroke-width="1.1"/>'
          f'<path d="{hatch(3.4, 28.4, 3.4, 28.4, 4)}{crack(3.4, 28.4, 3.4, 28.4)}" stroke-width="{SW_THIN}" opacity=".6"/></g>')
W = L + 64
uses = (f'<use href="#c"/><use href="#c" transform="translate({W} 0) scale(-1 1)"/>'
        f'<use href="#c" transform="translate(0 {W}) scale(1 -1)"/><use href="#c" transform="translate({W} {W}) scale(-1 -1)"/>'
        f'<use href="#e" transform="translate(32 0)"/><use href="#e" transform="translate({W - 32} {W}) rotate(180)"/>'
        f'<use href="#e" transform="translate(0 {W - 32}) rotate(-90)"/><use href="#e" transform="translate({W} 32) rotate(90)"/>')
STONE = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{W}" viewBox="0 0 {W} {W}" fill="none" '
         f'stroke="{INK}" stroke-linecap="round" stroke-linejoin="round" opacity=".8"><defs>{edge}{corner}</defs>{uses}</svg>')


# ---------------- ツタ ----------------
def leaf(x, y, ang, s):
    """ツタの葉（3 つに分かれた形）。中は黒で塗って、後ろの石を隠す"""
    pts = [(0, 0), (-.5 * s, -.3 * s), (-.62 * s, -.62 * s), (-.3 * s, -.62 * s), (0, -1.05 * s),
           (.3 * s, -.62 * s), (.62 * s, -.62 * s), (.5 * s, -.3 * s)]
    c, sn = math.cos(ang), math.sin(ang)
    rot = [(x + px * c - py * sn + J(.25), y + px * sn + py * c + J(.25)) for px, py in pts]
    # 角を少し丸める: 二次曲線でつなぐ
    d = f'M{f(rot[0][0])} {f(rot[0][1])}'
    for i in range(1, len(rot) + 1):
        a, b = rot[i - 1], rot[i % len(rot)]
        d += f'Q{f(a[0])} {f(a[1])} {f((a[0] + b[0]) / 2)} {f((a[1] + b[1]) / 2)}'
    d += 'Z'
    vein = f'M{f(x)} {f(y)}L{f(x + .8 * s * sn)} {f(y - .8 * s * c)}'  # 葉脈
    return d, vein


def vine(points, leaf_every=2, size=(4.2, 6.2), side0=1):
    """点列をなめらかにつないだ茎と、交互につく葉"""
    stem = f'M{f(points[0][0])} {f(points[0][1])}'
    for i in range(1, len(points) - 1):
        (ax, ay), (bx, by) = points[i], points[i + 1]
        stem += f'Q{f(ax)} {f(ay)} {f((ax + bx) / 2)} {f((ay + by) / 2)}'
    stem += f'L{f(points[-1][0])} {f(points[-1][1])}'
    leaves, veins, side = [], [], side0
    for i in range(1, len(points), leaf_every):
        (ax, ay) = points[i - 1]
        (bx, by) = points[i]
        t = math.atan2(by - ay, bx - ax)
        # 葉は茎の横へ、少し先の方へ傾けて出す。leaf() は上向きが基準なので +90°
        ang = t + side * (math.pi / 2 - .45) + math.pi / 2
        s = random.uniform(*size)
        d, v = leaf(bx, by, ang + random.uniform(-.3, .3), s)
        leaves.append(d)
        veins.append(v)
        side = -side
    return stem, leaves, veins


def path_along(x0, y0, x1, y1, n, amp, phase=0):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t
        nx, ny = -(y1 - y0), x1 - x0
        ln = math.hypot(nx, ny)
        w = math.sin(t * math.pi * 3 + phase) * amp + J(amp * .25)
        pts.append((x + nx / ln * w, y + ny / ln * w))
    return pts


def ivy_svg(seed, w_units, h_units, runs):
    random.seed(seed)
    W, H = w_units * 32, h_units * 32
    stems, leaves, veins = [], [], []
    for (x0, y0, x1, y1, n, amp, ph, every, sz) in runs:
        s, l, v = vine(path_along(x0, y0, x1, y1, n, amp, ph), every, sz)
        stems.append(s)
        leaves += l
        veins += v
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
            f'stroke="{INK}" stroke-linecap="round" stroke-linejoin="round" opacity=".85">'
            f'<path d="{"".join(stems)}" fill="none" stroke-width="1.5"/>'
            f'<path d="{"".join(leaves)}" fill="#000" stroke-width="1.3"/>'
            f'<path d="{"".join(veins)}" fill="none" stroke-width=".9" opacity=".75"/></svg>')


# 左上の角から、上の辺を右へ・左の辺を下へ伸びるツタ（7×5 単位）
IVY1 = ivy_svg(3, 7, 5, [
    (10, 15, 210, 13, 14, 3.5, .3, 1, (8, 11.5)),
    (15, 12, 13, 150, 10, 3, 1.4, 1, (7.5, 10.5)),
    (96, 16, 112, 24, 2, 1.5, 0, 1, (6, 7.5)),   # 垂れ下がる短い枝
])
# 右下の角から、右の辺を上へ伸びるツタ（3×6 単位、右下に置く）
IVY2 = ivy_svg(8, 3, 6, [
    (80, 180, 82, 24, 11, 3, .8, 1, (7.5, 10.5)),
    (82, 182, 26, 178, 4, 2.5, 2, 1, (7, 9)),
])


# ---------------- 雑草（左下の角） ----------------
def weed_svg(seed):
    random.seed(seed)
    W, H = 128, 64
    d = grass(40, 62, -1, 7, 24) + grass(56, 62, -1, 5, 16) + grass(76, 62, -1, 4, 12) + grass(24, 62, -1, 4, 14)
    # 小さな花（丸に点）
    flower = 'M46 33a3.2 3.2 0 1 0 .01 0ZM46 36.2 44.6 52'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" '
            f'stroke="{INK}" stroke-linecap="round" stroke-linejoin="round" opacity=".85">'
            f'<path d="{d}" stroke-width="1.5"/><path d="{flower}" fill="#000" stroke-width="1.2"/></svg>')


WEED = weed_svg(21)


def css_url(svg):
    return 'url("data:image/svg+xml,' + svg.replace('"', "'").replace('#', '%23').replace('<', '%3C').replace('>', '%3E') + '")'


if __name__ == '__main__':
    if len(sys.argv) > 1:
        os.makedirs(sys.argv[1], exist_ok=True)
        for name, svg in (('stone', STONE), ('ivy1', IVY1), ('ivy2', IVY2), ('weed', WEED)):
            open(os.path.join(sys.argv[1], name + '.svg'), 'w').write(svg)
    for name, svg in (('stone', STONE), ('ivy1', IVY1), ('ivy2', IVY2), ('weed', WEED)):
        print(f'  --df-{name}: {css_url(svg)};')
