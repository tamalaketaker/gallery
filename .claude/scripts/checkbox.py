"""チェック（一覧の選択・タグのメニュー）の絵を作る。style.css の :root の --chk-off / --chk-on / --chk-some に貼る。
    python3 .claude/scripts/checkbox.py
"""
import math
INK='#ECEAE4'
def qb(p0,p1,p2,n=14):
    return [((1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0],(1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1]) for t in [i/n for i in range(n+1)]]
def ribbon(pts, wf):
    L=[];R=[];n=len(pts)
    for i,(x,y) in enumerate(pts):
        a=pts[max(i-1,0)]; b=pts[min(i+1,n-1)]
        dx,dy=b[0]-a[0],b[1]-a[1]; d=math.hypot(dx,dy) or 1
        nx,ny=-dy/d,dx/d; w=wf(i/(n-1))/2
        L.append((x+nx*w,y+ny*w)); R.append((x-nx*w,y-ny*w))
    P=L+R[::-1]
    return 'M'+' '.join(f'{x:.2f} {y:.2f}' for x,y in P)+'Z'
# 筆の跡のようなチェック: 左の短い払いから太く降り、細く伸び上がって先が葉になる
short=qb((7.6,13.2),(9.8,15.6),(12.2,19.6))
long_=qb((12.2,19.6),(15.2,11.5),(21.6,6.6))
check=ribbon(short,lambda t:.7+2.3*t)+ribbon(long_,lambda t:3-2.2*t)
leaf=ribbon(qb((21.2,6.9),(23.4,5.6),(25.8,2.2),12),lambda t:2.6*math.sin(math.pi*t**.8)+.15)
leaf2=ribbon(qb((17.6,10.6),(17.2,7.4),(18.6,5.0),10),lambda t:1.9*math.sin(math.pi*t**.8)+.1)
curl=ribbon(qb((21.6,6.6),(20.4,3.4),(22.8,2.6),8),lambda t:.8-.5*t)
body=check+leaf+leaf2
def box(on):
    b=f"<rect x='4.2' y='4.2' width='19.6' height='19.6' fill='rgba(0,0,0,.45)' stroke='{INK}' stroke-width='1.6'/>"
    b+=f"<rect x='7.5' y='7.5' width='13' height='13' fill='none' stroke='{INK}' stroke-width='1'/>"
    b+=f"<g fill='{INK}'>"+''.join(f"<path transform='rotate({r} 14 14)' d='M4.2 4.2Q1.6 3.4 .8 .8Q3.4 1.6 4.2 4.2Z'/>" for r in (0,90,180,270))+"</g>"
    if on:
        b+=f"<path d='{body}' fill='black' stroke='black' stroke-width='1.8' stroke-linejoin='round'/>"
        b+=''.join(f"<path d='M{d}' fill='{INK}'/>" for d in body.split('M') if d)
    return f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 28 28'>{b}</svg>"
def css(s): return 'url("data:image/svg+xml,'+s.replace('#','%23').replace('<','%3C').replace('>','%3E')+'")'
if __name__ == '__main__':
    some = box(False).replace("</svg>", f"<rect x='10.5' y='13.2' width='7' height='1.6' fill='{INK}'/></svg>")
    print('  --chk-off: ' + css(box(False)) + ';')
    print('  --chk-on: ' + css(box(True)) + ';')
    print('  --chk-some: ' + css(some) + ';')
