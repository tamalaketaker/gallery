"""全画面表示の額縁（石積みのダンジョン風のペン画）の SVG を作る。
使い方: python3 .claude/scripts/dungeon_frame.py  → style.css の border-image に貼る url(...) を出力する。
乱数の種を固定しているので、毎回同じ絵になる。"""
import random, sys
random.seed(7)
f=lambda v: f"{v:.1f}".rstrip('0').rstrip('.')
def stone(x0,x1,y0,y1,openl=False,openr=False,j=.45):
    J=lambda: random.uniform(-j,j)
    mx=(x0+x1)/2; my=(y0+y1)/2
    tl=(x0+J(),y0+J()); tm=(mx+J(),y0+J()); tr=(x1+J(),y0+J())
    rm=(x1+J(),my+J()); br=(x1+J(),y1+J()); bm=(mx+J(),y1+J()); bl=(x0+J(),y1+J()); lm=(x0+J(),my+J())
    if openr:  # 右端で切れる（次のタイルへ続く）
        tr=(x1,y0); br=(x1,y1)
        pts=[bl,lm,tl,tm,tr]; d="M"+" ".join(f(a)+" "+f(b) for a,b in [br,bm]+pts)
        return d
    if openl:
        tl=(x0,y0); bl=(x0,y1)
        pts=[tl,tm,tr,rm,br,bm,bl]; return "M"+" ".join(f(a)+" "+f(b) for a,b in pts)
    pts=[tl,tm,tr,rm,br,bm,bl,lm]; return "M"+" ".join(f(a)+" "+f(b) for a,b in pts)+"Z"
def hatch(x0,x1,y0,y1,n=3):
    out=[]
    for i in range(n):
        s=3.2+i*2.4
        ax=x1-1.2-s; ay=y1-1.2; bx=x1-1.2; by=y1-1.2-s
        if ax< x0+1: break
        out.append(f"M{f(ax)} {f(ay)}L{f(bx)} {f(by)}")
    return "".join(out)
L=96
A=[(0.8,20),(21.2,37),(38.2,61),(62.2,75),(76.2,95.2)]
B=[(9,29),(30.2,51),(52.2,64),(65.2,84)]
ya=(3.2,15.2); yb=(16.6,28.4)
st=[]; ha=[]
for x0,x1 in A: st.append(stone(x0,x1,*ya)); ha.append(hatch(x0,x1,*ya,n=random.choice([1,2,3])))
for x0,x1 in B: st.append(stone(x0,x1,*yb)); ha.append(hatch(x0,x1,*yb,n=random.choice([1,2,3])))
st.append(stone(85.2,96,*yb,openr=True)); st.append(stone(0,7.8,*yb,openl=True)); ha.append(hatch(0,7.8,*yb,n=1))
cracks="M27 5.5l1.6 2.8-.8 2.2M44 19l2 2.6-.6 2.4 1.4 1.6M80 6.4l-1.2 2.6 1 1.8"
dots="M12 8h.01M55 7h.01M69 11h.01M20 23h.01M40 25h.01M73 21h.01M90 9h.01"
edge=f'''<g id="e"><path d="M0 1.2H{L}M0 30.4H{L}" stroke-width="1"/><path d="{''.join(st)}" stroke-width="1.05"/><path d="{''.join(ha)}" stroke-width=".65" opacity=".5"/><path d="{cracks}" stroke-width=".65" opacity=".7"/><path d="{dots}" stroke-width=".9" opacity=".55"/></g>'''
corner=f'''<g id="c"><path d="M1.2 32V1.2H32M30.4 32V30.4H32" stroke-width="1"/><path d="{stone(3.3,28.3,3.3,28.3,j=.5)}" stroke-width="1.1"/><path d="M15.8 8.6 23 15.8 15.8 23 8.6 15.8Z" stroke-width=".95"/><circle cx="15.8" cy="15.8" r="1.7" stroke-width=".9"/><path d="{hatch(3.3,28.3,3.3,28.3,n=4)}" stroke-width=".65" opacity=".5"/><path d="M6.6 6.6h.01M25 6.6h.01M6.6 25h.01" stroke-width="1.2" opacity=".7"/></g>'''
W=L+64
uses=(f'<use href="#c"/><use href="#c" transform="translate({W} 0) scale(-1 1)"/><use href="#c" transform="translate(0 {W}) scale(1 -1)"/><use href="#c" transform="translate({W} {W}) scale(-1 -1)"/>'
 f'<use href="#e" transform="translate(32 0)"/><use href="#e" transform="translate({W-32} {W}) rotate(180)"/><use href="#e" transform="translate(0 {W-32}) rotate(-90)"/><use href="#e" transform="translate({W} 32) rotate(90)"/>')
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{W}" viewBox="0 0 {W} {W}" fill="none" stroke="#ECEAE4" stroke-linecap="round" stroke-linejoin="round" opacity="{sys.argv[1] if len(sys.argv)>1 else .75}"><defs>{edge}{corner}</defs>{uses}</svg>'
if len(sys.argv) > 2:
    open(sys.argv[2], 'w').write(svg)
else:
    css = svg.replace('"', "'").replace('#', '%23').replace('<', '%3C').replace('>', '%3E')
    print('url("data:image/svg+xml,' + css + '")')
