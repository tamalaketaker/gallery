"""全画面表示の額縁（ツタと草のペン画、白黒）の SVG を作る。
ツタは 3 種類を重ねる: とがった葉（明るく塗り、黒い葉脈）、ハート形の葉（濃いグレー）、向かい合う丸い葉（輪郭）。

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
    """葉（先のとがった楕円形）。上向きが基準。白く塗り、葉脈は黒い線（中央の脈と左右 2 対）"""
    w = .4 * s * random.uniform(.9, 1.1)
    c, sn = math.cos(ang), math.sin(ang)
    R = lambda px, py: (x + px * c - py * sn, y + px * sn + py * c)
    p = lambda px, py: '{} {}'.format(*map(f, R(px, py)))
    tip = (J(.06 * s), -s)
    d = (f'M{p(0, 0)}C{p(-w * .9, -.12 * s)} {p(-w * 1.05, -.62 * s)} {p(*tip)}'
         f'C{p(w * 1.05, -.62 * s)} {p(w * .9, -.12 * s)} {p(0, 0)}Z')
    vein = f'M{p(0, -.08 * s)}L{p(tip[0] * .8, -.86 * s)}'
    for t in (.3, .52):
        vein += f'M{p(0, -t * s)}L{p(-.27 * s, -(t + .14) * s)}M{p(0, -t * s)}L{p(.27 * s, -(t + .14) * s)}'
    return d, vein


def heart(x, y, ang, s):
    """ハート形の葉（つるの先の方を向く）。短い葉柄と中央の脈"""
    c, sn = math.cos(ang), math.sin(ang)
    R = lambda px, py: (x + px * c - py * sn, y + px * sn + py * c)
    p = lambda px, py: '{} {}'.format(*map(f, R(px * s, py * s)))
    n = -.2  # 付け根のくぼみ
    d = (f'M{p(0, n)}C{p(-.22, 0)} {p(-.72, -.1)} {p(-.62, -.48)}C{p(-.52, -.8)} {p(-.16, -.9)} {p(J(.04), -1)}'
         f'C{p(.16, -.9)} {p(.52, -.8)} {p(.62, -.48)}C{p(.72, -.1)} {p(.22, 0)} {p(0, n)}Z')
    vein = f'M{p(0, 0)}L{p(0, n)}M{p(0, n)}L{p(0, -.82)}M{p(0, -.42)}L{p(-.3, -.58)}M{p(0, -.42)}L{p(.3, -.58)}'
    return d, vein


def round_leaf(x, y, ang, s):
    """小さな丸い葉（輪郭だけ）。短い葉柄の先に付く"""
    c, sn = math.cos(ang), math.sin(ang)
    r = s / 2
    cx, cy = x + .25 * s * sn + r * sn, y - .25 * s * c - r * c
    k = 7
    pts = [(cx + math.cos(a) * r * random.uniform(.88, 1.06), cy + math.sin(a) * r * random.uniform(.88, 1.06))
           for a in [i * 2 * math.pi / k for i in range(k)]]
    d = f'M{f(pts[0][0])} {f(pts[0][1])}'
    for i in range(1, k + 1):
        a, b = pts[i - 1], pts[i % k]
        d += f'Q{f(a[0])} {f(a[1])} {f((a[0] + b[0]) / 2)} {f((a[1] + b[1]) / 2)}'
    vein = f'M{f(x)} {f(y)}L{f(x + 1.05 * s * sn)} {f(y - 1.05 * s * c)}'  # 葉柄から葉の中央の脈
    return d + 'Z', vein


def leaf_at(points, i, side, s, lean=.45, shape=None):
    """点列の i 番目に、茎の横（side: 1 / -1）へ葉をつける"""
    (ax, ay), (bx, by) = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
    t = math.atan2(by - ay, bx - ax)
    ang = t + side * (math.pi / 2 - lean) + math.pi / 2
    return (shape or leaf)(points[i][0], points[i][1], ang + J(.25), s)


# 葉の種類ごとの描き方（奥から: 丸い葉 → ハート → とがった葉）
STYLE = {
    'round': ('fill="#ECEAE4" fill-opacity=".16" stroke-width="1.1"', 'fill="none" stroke-width=".8" opacity=".85"'),
    'heart': ('fill="#ECEAE4" fill-opacity=".38" stroke-width="1.2"', 'fill="none" stroke-width=".9" opacity=".9"'),
    'leaf': ('fill="#ECEAE4" fill-opacity=".72" stroke-width="1.2"', 'fill="none" stroke="#000" stroke-width="1"'),
}
SHAPE = {'round': round_leaf, 'heart': heart, 'leaf': leaf}


def draw(stems, parts):
    """stems: [(d, 太さ)]、parts: {種類: ([葉], [脈])} を、奥の種類から順に重ねる"""
    out = ''.join(f'<path d="{d}" fill="none" stroke-width="{w}"/>' for d, w in stems if d)
    for kind in ('round', 'heart', 'leaf'):
        if kind in parts and parts[kind][0]:
            lf, vn = parts[kind]
            out += f'<path d="{"".join(lf)}" {STYLE[kind][0]}/><path d="{"".join(vn)}" {STYLE[kind][1]}/>'
    return out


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


# ---------------- 四辺を一周するツタ（border-image） ----------------
random.seed(5)
L = 96


def wave(amp, phase, k=2, n=48):
    """タイルの両端で y=16 になる（つなぎ目がずれない）波"""
    return [(L * i / n, 16 + amp * math.sin(2 * math.pi * k * i / n + phase)) for i in range(n + 1)]


main = wave(3, 0)
thin = wave(2.4, math.pi)              # 逆位相の細い茎（絡み合う）
heart_v = wave(5.5, math.pi / 2, k=1)   # ハートの葉のつる（ゆったりした波）
round_v = wave(4.5, 0, k=3)             # 丸い葉のつる（細かい波）
parts = {'leaf': ([], []), 'heart': ([], []), 'round': ([], [])}


def add(kind, pts, specs):
    for i, side, sz in specs:
        d, v = leaf_at(pts, i, side, sz, shape=SHAPE[kind])
        parts[kind][0].append(d)
        parts[kind][1].append(v)


add('leaf', main, ((5, 1, 12.5), (13, -1, 11.5), (21, 1, 12), (29, -1, 12.5), (37, 1, 11.5)))
add('leaf', thin, ((9, 1, 8), (33, -1, 8.5), (42, -1, 7.5)))
add('heart', heart_v, ((8, -1, 10.5), (25, 1, 11), (40, -1, 10)))
# 丸い葉は向かい合って 2 枚ずつ
add('round', round_v, tuple((i, sd, random.uniform(6.6, 7.6)) for i in (3, 17, 31, 44) for sd in (1, -1)))
extra = curl(52, 9, 2.4) + curl(87, 23, 2.2, cw=-1) + curl(31, 25, 2, cw=-1)
edge = ('<g id="e">' + draw([(smooth(round_v), .9), (smooth(heart_v), 1.2), (smooth(main), 1.5), (smooth(thin), 1.1), (extra, 1)], parts)
        + '</g>')
# 角: 上の辺の茎 (32,16) と左の辺の茎 (16,32) を、ひとまわりする弧でつなぐ。葉と実を添える
c_parts = {'leaf': [[], []], 'heart': [[], []], 'round': [[], []]}
for kind, x, y, ang, sz in (('round', 28, 23, -math.pi * .15, 6.5), ('round', 23, 28, -math.pi * .35, 6.5),
                            ('heart', 25, 18, -math.pi * .05, 9), ('leaf', 21.5, 21.5, -math.pi / 4, 11.5)):
    d, v = SHAPE[kind](x, y, ang, sz)
    c_parts[kind][0].append(d)
    c_parts[kind][1].append(v)
corner = ('<g id="c">' + draw([('M32 16C22 16 16 22 16 32', 1.5), ('M32 16C24 15 17 20 15.5 26', 1.1)], c_parts)
          + f'<path d="{berries(27, 27, 3, 1.1)}" fill="#000" stroke-width="1"/></g>')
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
    stems, parts = [], {'leaf': ([], []), 'heart': ([], []), 'round': ([], [])}
    for run in runs:
        (x0, y0, x1, y1, n, amp, ph, sz), kind = run[:8], (run[8] if len(run) > 8 else 'leaf')
        pts = path_along(x0, y0, x1, y1, n, amp, ph)
        stems.append((smooth(pts), {'leaf': 1.5, 'heart': 1.2, 'round': .9}[kind]))
        side = 1
        for i in range(1, len(pts)):
            for sd in ((1, -1) if kind == 'round' else (side,)):
                d, v = leaf_at(pts, i, sd, random.uniform(*sz), shape=SHAPE[kind])
                parts[kind][0].append(d)
                parts[kind][1].append(v)
            side = -side
    extra, fills = extra_fn() if extra_fn else ('', '')
    stems.append((extra, 1.1))
    return svg(wu * 32, hu * 32, draw(stems, parts) + f'<path d="{fills}" fill="#000" stroke-width="1.1"/>')


IVY1 = bush(3, 7, 5, [
    (20, 15, 200, 14, 10, 3, .3, (11, 14)),
    (15, 20, 14, 150, 7, 2.5, 1.4, (10.5, 13.5)),
    (40, 20, 120, 10, 6, 2, 2.2, (8.5, 10.5)),
    (10, 22, 170, 22, 8, 3.5, 1, (9.5, 11.5), 'heart'),
    (24, 10, 20, 120, 5, 3, .4, (6.5, 7.5), 'round'),
], lambda: (curl(150, 26, 3) + curl(26, 96, 3, cw=-1), berries(60, 26, 3, 1.4) + berries(22, 60, 3, 1.4)))
IVY2 = bush(8, 3, 6, [
    (80, 172, 82, 24, 8, 2.5, .8, (10.5, 13.5)),
    (76, 177, 20, 178, 4, 2, 2, (10, 12)),
    (72, 180, 76, 60, 7, 3.5, 1.8, (9.5, 11.5), 'heart'),
    (86, 160, 84, 40, 5, 2.5, .2, (6.5, 7.5), 'round'),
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
