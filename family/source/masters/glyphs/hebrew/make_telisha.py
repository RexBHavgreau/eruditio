#!/usr/bin/env python3
"""make_telisha.py - draw telisha qetana and gedola as a clean ring with a straight, tapered tail.

USAGE
    python3 make_telisha.py [options]        prints both outlines as SFD SplineSet text
    python3 make_telisha.py -h

OPTIONS (defaults are the values in the font)
    --ring-y 840     height of the ring's centre
    --radius 46      outer radius of the ring
    --ring 22        ring stroke (the masora circle's is also 22)
    --w0 40          tail width where it leaves the ring (silluq's foot is 40)
    --w1 26          tail width at its end (silluq's top is 26)
    --bulge 6        how far the squared end curves out at its middle (0 = flat; silluq's foot: 9 on 40)
    --foot 693       lowest point of the tail
    --qetana -5      qetana's tail angle in degrees from straight down (negative leans right)
    --gedola 24      gedola's tail angle (positive leans left)

EXAMPLE
    python3 make_telisha.py --gedola 20
    Paste each block between SplineSet and EndSplineSet of uni05A9 (qetana) and uni05A0 (gedola)
    in EruditioRegular.sfd, keeping the file's CRLF line endings; set hb_above_mk basemark to the
    ring's top (ring-y + radius).
"""
import argparse, math, numpy as np
ap=argparse.ArgumentParser(add_help=False)
for k,v in (('ring-y',840),('radius',46),('ring',22),('w0',40),('w1',26),('foot',693),('bulge',6),('qetana',-5),('gedola',24)):
    ap.add_argument('--'+k,type=float,default=v)
ap.add_argument('-h','--help',action='store_true')
a=ap.parse_args()
if a.help: print(__doc__); raise SystemExit
CY=a.ring_y; BULGE=a.bulge; R=a.radius; RING=a.ring; W0=a.w0; W1=a.w1; FOOT=a.foot
ANG={'uni05A9 telisha qetana':a.qetana,'uni05A0 telisha gedola':a.gedola}
K=0.5523
def arc(c,r,a0,a1):            # cubic segments for a circular arc from angle a0 to a1 (radians)
    n=max(1,math.ceil(abs(a1-a0)/(math.pi/2)-1e-9)); out=[]; da=(a1-a0)/n
    for i in range(n):
        s,e=a0+i*da,a0+(i+1)*da; h=4/3*math.tan((e-s)/4)
        p0=c+r*np.array([math.cos(s),math.sin(s)]); p3=c+r*np.array([math.cos(e),math.sin(e)])
        p1=p0+h*r*np.array([-math.sin(s),math.cos(s)]); p2=p3-h*r*np.array([-math.sin(e),math.cos(e)])
        out.append((p1,p2,p3))
    return out
def build(deg):
    th=math.radians(deg); d=np.array([-math.sin(th),-math.cos(th)]); n=np.array([-d[1],d[0]])  # n: to the left of d
    C=np.array([0.0,CY]); r1=W1/2
    L=(CY-FOOT-BULGE)/math.cos(th)         # middle of the end, before its outward curve
    E=C+d*L
    hw=lambda t: W0/2+(W1/2-W0/2)*(t-R)/(L-R)
    def hit(side):                          # where an edge meets the outer circle
        # point C + d t + side*n*hw(t), |..|=R ; solve for t near R
        t=R
        for _ in range(50):
            p=d*t+side*n*hw(t); f=np.dot(p,p)-R*R
            dp=d+side*n*(W1/2-W0/2)/(L-R); t-=f/(2*np.dot(p,dp))
        return t, C+d*t+side*n*hw(t)
    _,PL=hit(-1); _,PR=hit(+1)          # n points to the right of the tail (seen upright): -1 is its left edge
    ang=lambda p: math.atan2(p[1]-C[1],p[0]-C[0])
    # outer contour, clockwise (y up): from the left edge's join, over the top, to the right edge's join
    aL,aR=ang(PL),ang(PR)
    while aR>aL-math.pi: aR-=2*math.pi      # clockwise (decreasing angle) the long way, over the top
    segs=[('m',PL)]+[('c',*s) for s in arc(C,R,aL,aR)]
    segs.append(('l',E+n*r1))               # down the right edge
    # squared end with rounded corners, curving out BULGE at its middle (silluq's foot, scaled)
    b=BULGE; m=E+d*b
    segs.append(('c',E+n*r1+d*0.67*b, E+n*0.55*r1+d*b, m))
    segs.append(('c',E-n*0.55*r1+d*b, E-n*r1+d*0.67*b, E-n*r1))
    segs.append(('l',PL))
    hole=[('m',C+np.array([0,R-RING]))]+[('c',*s) for s in arc(C,R-RING,math.pi/2,math.pi/2+2*math.pi)]  # counter-clockwise
    def txt(ss):
        o=[]
        for k,*p in ss:
            v=' '.join('%d %d'%tuple(np.round(q)) for q in p)
            o.append((v if k=='m' else ' '+v)+' %s 0'%k)
        return o
    return '\n'.join(txt(segs)+txt(hole))+'\n'
for k,v in ANG.items():
    print('#',k); print(build(v))
