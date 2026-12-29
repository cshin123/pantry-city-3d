# Pantry City models. Run with Blender's Python (bpy). Writes site/models.json and pantry-city.blend
import bpy, bmesh, math, json, base64, struct, random, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from math import pi, sin, cos, tau
OUT = sys.argv[-1]
# surface kinds, read by the page's shader
BODY, LABEL, WIN, FIX, METAL, ALT, GLASS, BEACON, FILL, WOOD, GLOW = range(11)
CREAM=(.93,.86,.74); DARK=(.10,.14,.15); BRASS=(.80,.58,.28); STEEL=(.72,.75,.76); STONE=(.52,.52,.50)
def hexc(h): 
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    return tuple(c)

class M:
    def __init__(s, name):
        s.name=name; s.bm=bmesh.new()
        s.k=s.bm.faces.layers.int.new('kind'); s.c=s.bm.faces.layers.float_vector.new('col'); s.uv=s.bm.loops.layers.uv.new('uv')
    def tag(s, faces, kind, col, smooth=True):
        for f in faces: f[s.k]=kind; f[s.c]=col; f.smooth=smooth
        return faces
    def quad(s, pts, kind, col=CREAM, uv=((0,0),(1,0),(1,1),(0,1))):
        f=s.bm.faces.new([s.bm.verts.new(p) for p in pts]); s.tag([f],kind,col,False)
        if kind==WIN: f[s.c]=(random.random(),random.random(),random.random())   # per-window variation for the shader
        for l,u in zip(f.loops,uv): l[s.uv].uv=u
        return f
    def lathe(s, prof, seg=28, kind=BODY, col=CREAM, at=(0,0,0), wrap=0, squash=1, wob=None):
        rings=[]
        for r,z in prof:
            if r<1e-5: rings.append([s.bm.verts.new((at[0],at[1],at[2]+z))]*seg)
            else: rings.append([s.bm.verts.new((at[0]+r*(wob(i/seg*tau,z) if wob else 1)*sin(i/seg*tau),at[1]-r*(wob(i/seg*tau,z) if wob else 1)*cos(i/seg*tau)*squash,at[2]+z)) for i in range(seg)])
        fs=[]
        z0,z1=prof[0][1],prof[-1][1]
        for a,b,pa,pb in zip(rings,rings[1:],prof,prof[1:]):
            for i in range(seg):
                j=(i+1)%seg
                v=[]
                for x in (a[i],a[j],b[j],b[i]):
                    if x not in v: v.append(x)
                if len(v)<3: continue
                f=s.bm.faces.new(v); fs.append(f)
                if wrap:
                    for l in f.loops:
                        # quarter-turn offset keeps the seam at the back
                        u=(i+(1 if l.vert in (a[j],b[j]) and l.vert not in (a[i],b[i]) else 0))/seg
                        vv=(l.vert.co.z-at[2]-z0)/(z1-z0)
                        l[s.uv].uv=((u*wrap+.5),vv)
        return s.tag(fs,kind,col)
    def box(s, size, at, kind=BODY, col=CREAM, bev=.02, seg=2, rot=None, taper=1):
        n=len(s.bm.faces)
        t=bmesh.new(); bmesh.ops.create_cube(t,size=1)
        for v in t.verts:
            k=taper if v.co.z>0 else 1
            v.co=Vector((v.co.x*size[0]*k,v.co.y*size[1]*k,v.co.z*size[2]))
        if bev: bmesh.ops.bevel(t,geom=t.edges[:],offset=min(bev,min(size)*.45),segments=seg,affect='EDGES',profile=.5)
        return s.merge(t,kind,col,at,rot)
    def merge(s,t,kind,col,at=(0,0,0),rot=None):
        m=Matrix.Translation(at)@((rot.to_matrix() if hasattr(rot,'to_matrix') else rot).to_4x4() if rot else Matrix.Identity(4))
        mp={v:s.bm.verts.new(m@v.co) for v in t.verts}
        fs=[]
        for f in t.faces:
            fs.append(s.bm.faces.new([mp[v] for v in f.verts]))
        t.free(); return s.tag(fs,kind,col)
    def ball(s,r,at,kind=BODY,col=CREAM,scale=(1,1,1),u=16,v=10,rot=None):
        t=bmesh.new(); bmesh.ops.create_uvsphere(t,u_segments=u,v_segments=v,radius=r)
        for x in t.verts: x.co=Vector((x.co.x*scale[0],x.co.y*scale[1],x.co.z*scale[2]))
        return s.merge(t,kind,col,at,rot)
    def rod(s,a,b,r=.02,kind=METAL,col=STEEL,seg=8,r2=None):
        a,b=Vector(a),Vector(b); d=b-a
        t=bmesh.new(); bmesh.ops.create_cone(t,cap_ends=True,segments=seg,radius1=r,radius2=r if r2 is None else r2,depth=d.length)
        return s.merge(t,kind,col,(a+b)/2,Vector((0,0,1)).rotation_difference(d))
    def ring(s,R,r,at,kind=METAL,col=STEEL,rot=None,U=28,V=6):
        t=bmesh.new(); vs=[[t.verts.new(((R+r*cos(b/V*tau))*cos(a/U*tau),(R+r*cos(b/V*tau))*sin(a/U*tau),r*sin(b/V*tau))) for b in range(V)] for a in range(U)]
        for a in range(U):
            for b in range(V): t.faces.new((vs[a][b],vs[(a+1)%U][b],vs[(a+1)%U][(b+1)%V],vs[a][(b+1)%V]))
        return s.merge(t,kind,col,at,rot)
    # --- architecture ---
    def win_flat(s,x,y,z,w,h,face='f',frame=.018,kind=WIN):
        """A framed window on a flat wall; y is the wall's distance from the centre."""
        R={'f':0,'r':pi/2,'b':pi,'l':-pi/2}[face]; m=Matrix.Rotation(R,3,'Z')
        for e,o,k,c in ((frame,.006,FIX,CREAM),(0,.013,kind,CREAM)):
            p=[(x-w/2-e,-y-o,z-h/2-e),(x+w/2+e,-y-o,z-h/2-e),(x+w/2+e,-y-o,z+h/2+e),(x-w/2-e,-y-o,z+h/2+e)]
            s.quad([m@Vector(q) for q in p],k,c)
        q=[(x-w/2-frame,-y-.01,z-h/2-frame),(x+w/2+frame,-y-.01,z-h/2-frame),(x+w/2+frame,-y-.05,z-h/2-frame),(x-w/2-frame,-y-.05,z-h/2-frame)]
        s.quad([m@Vector(v) for v in reversed(q)],FIX,CREAM)
    def win_ring(s,r,z,n,w,h,skip=lambda a:False,frame=.015):
        for i in range(n):
            a=(i+.5)/n*tau
            if skip((a+pi)%tau-pi): continue
            m=Matrix.Rotation(a,3,'Z')
            for e,o,k in ((frame,.008,FIX),(0,.016,WIN)):
                s.quad([m@Vector(p) for p in ((-w/2-e,-r-o,z-h/2-e),(w/2+e,-r-o,z-h/2-e),(w/2+e,-r-o,z+h/2+e),(-w/2-e,-r-o,z+h/2+e))],k,CREAM)
    def door(s,y,w=.2,h=.26,x=0,awn=ALT):
        s.box((w+.06,.05,h+.04),(x,-y-.005,h/2+.02),FIX,CREAM,.01,1)
        s.quad([(x-w/2,-y-.035,.01),(x+w/2,-y-.035,.01),(x+w/2,-y-.035,h),(x-w/2,-y-.035,h)],GLOW,(1,.72,.38))
        s.rod((x,-y-.04,.01),(x,-y-.04,h),.007,FIX,DARK,4)
        s.box((w+.16,.16,.03),(x,-y-.09,h+.05),awn,CREAM,.008,1,Matrix.Rotation(.38,3,'X'))
        for i in range(2): s.box((w+.12+.1*i,.1+.07*i,.035),(x,-y-.05-.03*i,.05-.03*i),FIX,STONE,.006,1)
    def ac(s,x,y,z,k=1):
        s.box((.13*k,.11*k,.08*k),(x,y,z+.04*k),METAL,STEEL,.01,1); s.lathe([(.04*k,0),(.04*k,.02*k),(0,.02*k)],10,FIX,DARK,(x,y,z+.08*k))
    def beacon(s,x,y,z,h=.2):
        s.rod((x,y,z),(x,y,z+h),.01,METAL,STEEL,6); s.ball(.034,(x,y,z+h+.02),BEACON,(1,.3,.1),u=8,v=6)

A=[]
def model(f): m=M(f.__name__); f(m); A.append(m); return f

def rim(r,z,t=.022): return [(r,z),(r+t,z+.008),(r+t,z+.03),(r,z+.038)]

@model
def can(m):
    r,h=.47,.66
    prof=[(0,.0),(r-.03,.0)]+rim(r,0)+[(r-.004,.05),(r-.016,.065),(r-.004,.08),(r-.016,.095),(r,.11),(r,.15)]
    m.lathe(prof,32,METAL,STEEL)
    m.lathe([(r+.004,.15),(r+.004,.51)],32,LABEL,CREAM,wrap=2)
    m.lathe([(r,.51),(r,.55),(r-.016,.565),(r-.004,.58),(r-.016,.595),(r-.004,.61)]+rim(r,.612)+[(r-.03,h-.005),(r-.04,h-.03),(0,h-.03)],32,METAL,STEEL)
    m.win_ring(r+.004,.205,20,.062,.062); m.win_ring(r+.004,.455,20,.062,.062)
@model
def canroof(m):   # ring-pull helipad for the top of a stack; origin sits on the lid
    m.lathe([(.27,0),(.27,.015),(0,.015)],24,FIX,(.24,.30,.31)); m.ring(.2,.012,(0,0,.018),FIX,CREAM,V=4)
    for x in (-.06,.06): m.box((.025,.16,.006),(x,0,.02),FIX,CREAM,0)
    m.box((.12,.025,.006),(0,0,.02),FIX,CREAM,0)
    m.ring(.085,.018,(0,.30,.045),METAL,STEEL,Matrix.Rotation(.35,3,'X'),16,6); m.box((.07,.12,.02),(0,.2,.03),METAL,STEEL,.008,1)
    m.ac(-.3,.1,0,.9); m.beacon(.3,-.12,0,.26)
@model
def base(m):      # plaza and front door shared by round buildings
    m.lathe([(.60,0),(.60,.035),(.585,.045),(0,.045)],32,FIX,STONE)
    m.door(.485,.2,.17)
    for x in (-.42,.42): m.lathe([(.05,0),(.065,.09),(.05,.09),(.05,.08),(0,.08)],10,ALT,CREAM,(x,-.44,.04)); m.ball(.075,(x,-.44,.17),FIX,(.18,.36,.22),u=8,v=6)
@model
def tin(m):
    r,h=.56,.33
    m.lathe([(0,0),(r-.03,0)]+rim(r,0)+[(r,.06)],36,METAL,STEEL)
    m.lathe([(r+.003,.06),(r+.003,.26)],36,LABEL,CREAM,wrap=3)
    m.lathe([(r,.26)]+rim(r,.275)+[(r-.04,h-.01),(r-.05,h-.035),(r-.16,h-.035),(r-.17,h-.045),(0,h-.045)],36,METAL,STEEL)
    m.win_ring(r+.004,.092,26,.055,.035,frame=.01)

def boxy(m,w,d,h,lab,rows,cols,side):
    m.box((w+.18,d+.2,.045),(0,0,.022),FIX,STONE,.012,1)
    m.box((w,d,h),(0,0,.045+h/2),BODY,CREAM,.018,2)
    z0=.045
    lx,lz,lw,lh=lab
    m.box((lw+.03,.014,lh+.03),(lx,-d/2-.004,z0+lz),ALT,CREAM,.004,1)
    m.quad([(lx-lw/2,-d/2-.014,z0+lz-lh/2),(lx+lw/2,-d/2-.014,z0+lz-lh/2),(lx+lw/2,-d/2-.014,z0+lz+lh/2),(lx-lw/2,-d/2-.014,z0+lz+lh/2)],LABEL)
    for i in range(rows):
        z=z0+.17+(h-.27)*i/(rows-1)
        for j in range(cols):
            x=(j-(cols-1)/2)*(w-.12)/cols
            if not(abs(z-z0-lz)<lh/2+.07 and abs(x-lx)<lw/2+.05) and not(z<.42 and abs(x)<.2): m.win_flat(x,d/2,z,.07,.085)
            m.win_flat(x,d/2,z,.07,.085,'b')
        for j in range(side):
            x=(j-(side-1)/2)*(d-.08)/side
            m.win_flat(x,w/2,z,.07,.085,'r'); m.win_flat(x,w/2,z,.07,.085,'l')
    m.door(d/2,.2,.24)
@model
def box(m):
    w,d,h=.98,.52,1.62; boxy(m,w,d,h,(0,.98,.8,.8),9,6,3); t=h+.045
    # opened flaps become a roof terrace
    m.box((w-.06,d-.06,.01),(0,0,t+.002),FIX,(.62,.50,.36),0)
    m.box((w-.03,.24,.016),(0,-d/2-.085,t+.07),BODY,CREAM,.004,1,Matrix.Rotation(-.7,3,'X'))
    m.box((w-.03,.24,.016),(0,d/2+.045,t+.10),BODY,CREAM,.004,1,Matrix.Rotation(1.15,3,'X'))
    for x,a in ((-w/2-.05,.9),(w/2+.05,-.9)): m.box((.2,d-.03,.016),(x,0,t+.08),ALT,CREAM,.004,1,Matrix.Rotation(a,3,'Y'))
    m.ac(-.25,.05,t,1.1); m.ac(.05,.08,t,.9); m.beacon(.3,0,t,.34)
@model
def slim(m):
    w,d,h=.70,.40,1.95; boxy(m,w,d,h,(0,1.3,.54,.54),11,4,2); t=h+.045
    m.box((w*.78,d*.7,.14),(0,0,t+.07),BODY,CREAM,.012,1); m.box((w*.5,d*.45,.12),(0,0,t+.2),ALT,CREAM,.01,1)
    for x in(-.12,0,.12): m.win_flat(x,d*.35,t+.07,.06,.06)
    m.beacon(0,0,t+.26,.42)
@model
def carton(m):
    w=.74;h=1.18; boxy(m,w,w,h,(0,.76,.56,.56),6,4,4); t=h+.045
    b=m.bm; q=w/2
    P=lambda x,y,z:Vector((x,y,z))
    r=.36
    m.quad([P(-q,-q,t),P(q,-q,t),P(q,-.02,t+r),P(-q,-.02,t+r)],BODY); m.quad([P(q,q,t),P(-q,q,t),P(-q,.02,t+r),P(q,.02,t+r)],BODY)
    for s in(-1,1):
        tri=[P(s*q,-q*s,t),P(s*q,q*s,t),P(s*q*.62,0,t+r)]
        f=b.faces.new([b.verts.new(p) for p in tri]); m.tag([f],ALT,CREAM,False)
    m.box((w,.045,.15),(0,0,t+r+.06),ALT,CREAM,.008,1)
    ro=Matrix.Rotation(.77,3,'X'); m.rod((.1,-.19,t+.19),(.1,-.27,t+.27),.085,ALT,CREAM,16); m.rod((.1,-.23,t+.23),(.1,-.24,t+.24),.1,FIX,CREAM,16)
    m.beacon(-.25,0,t+r+.13,.2)
@model
def sack(m):
    # a paper bag, softened and pinched at the top
    m.box((1.12,.86,.04),(0,0,.02),FIX,STONE,.012,1)
    t=bmesh.new(); bmesh.ops.create_cube(t,size=1); bmesh.ops.subdivide_edges(t,edges=t.edges[:],cuts=9,use_grid_fill=True)
    H=1.22
    def shape(x,y,z):   # x,y in -.5...5, z in 0..1
        bul=1+.10*sin(pi*min(z*1.05,1))
        rx=.94*bul; ry=.62*(1+.22*sin(pi*z))
        k=max(0,(z-.78)/.22); ry*=1-.86*k**1.4; rx*=1+.03*k
        e=.10*(1-abs(z*2-1)**4)
        cx=1-.10*(abs(y*2)**4); cy=1-.16*(abs(x*2)**4)
        wr=.010*sin(23*z+9*x)+.008*sin(31*x+5*z)
        return Vector((x*rx*cx, y*(ry+wr)*cy, .04+z*H))
    for v in t.verts: v.co=shape(v.co.x,v.co.y,v.co.z+.5)
    m.merge(t,BODY,CREAM)
    m.box((.99,.13,.13),(0,0,.04+H+.03),BODY,CREAM,.03,2); m.box((.92,.15,.03),(0,0,.04+H+.02),ALT,CREAM,.01,1)
    def wall(x,z): return -shape(x/ .98,-.5,(z-.04)/H).y
    def patch(x,z,w,h,k,o,n=6,uv=True):
        for i in range(n):
            for j in range(n):
                a=[(i/n,j/n),((i+1)/n,j/n),((i+1)/n,(j+1)/n),(i/n,(j+1)/n)]
                m.quad([(x+(u-.5)*w,-wall(x+(u-.5)*w,z+(v-.5)*h)-o,z+(v-.5)*h) for u,v in a],k,CREAM,a)
    patch(0,.76,.64,.6,ALT,.014,6); patch(0,.76,.58,.54,LABEL,.022,6)
    for x in(-.39,.39):
        for z in (.2,.36,.52,.68,.84,.98): patch(x,z,.10,.105,FIX,.008,1); patch(x,z,.07,.075,WIN,.016,1)
    for z in (.2,.36):
        for x in(-.24,.24): patch(x,z,.10,.105,FIX,.008,1); patch(x,z,.07,.075,WIN,.016,1)
    for s in 'lr':
        for z in (.24,.42,.60,.78,.92):
            for y in(-.15,.0,.15): m.win_flat(y,.515 if .3<z<.9 else .495,z,.07,.075,s)
    m.door(.345,.2,.24); m.beacon(.3,0,1.33,.22)
def lidded(m,r,h,lid,seg=32):
    m.lathe([(r+.12,0),(r+.12,.035),(r+.1,.045),(0,.045)],32,FIX,STONE)
def jarlid(m,r,z,h,kind=ALT,n=40):
    w=lambda a,zz: 1+(.012 if int(round(a/tau*n))%2 else 0)
    m.lathe([(r-.03,z),(r+.01,z)],n,kind,CREAM); m.lathe([(r+.01,z),(r+.01,z+h-.025)],n,kind,CREAM,wob=w)
    m.lathe([(r+.012,z+h-.025),(r-.012,z+h),(r-.05,z+h),(r-.06,z+h-.012),(0,z+h-.012)],n,kind,CREAM)
@model
def jar(m):
    r,h=.46,1.12; b=.045
    lidded(m,r,h,0)
    m.lathe([(0,b+.03),(r-.05,b+.03),(r-.035,b+.06)]+[(r-.035,b+.06+(h-.2)*i/14) for i in range(1,15)]+[(r-.09,b+h-.1),(0,b+h-.1)],28,FILL)
    m.lathe([(r-.06,b),(r,b+.05),(r+.01,b+.1),(r,b+.14),(r,b+h-.2),(r+.008,b+h-.17),(r-.05,b+h-.08),(r-.07,b+h)],32,GLASS)
    jarlid(m,r-.045,b+h-.02,.15)
    m.lathe([(r+.012,b+.36),(r+.012,b+.8)],32,LABEL,CREAM,wrap=2)
    m.door(r+.005,.18,.2); m.ac(-.12,.1,b+h+.12,.8); m.beacon(.14,0,b+h+.12,.24)
@model
def canister(m):
    r,h=.54,1.5; b=.045
    lidded(m,r,h,0)
    m.lathe([(0,b+.03),(r-.05,b+.03),(r-.035,b+.06)]+[(r-.035,b+.06+(h-.14)*i/18) for i in range(1,19)]+[(0,b+h-.08)],28,FILL)
    m.lathe([(r-.05,b),(r,b+.05),(r,b+h-.05),(r-.03,b+h)],32,GLASS)
    for z in(b+.07,b+h*.5+.34,b+h-.1): m.ring(r+.006,.013,(0,0,z),METAL,STEEL,U=32)
    m.lathe([(r+.012,b+.42),(r+.012,b+.98)],32,LABEL,CREAM,wrap=2)
    m.lathe([(r-.04,b+h),(r+.02,b+h+.01),(r+.02,b+h+.06),(r-.03,b+h+.1),(.14,b+h+.17),(0,b+h+.17)],32,ALT)
    m.lathe([(.05,0),(.05,.05),(.1,.09),(.11,.14),(.06,.19),(0,.2)],16,ALT,CREAM,(0,0,b+h+.16))
    m.rod((-.12,-r-.045,b+h+.04),(.12,-r-.045,b+h+.04),.014); m.rod((-.12,-r-.045,b+h+.04),(-.09,-r-.02,b+h-.12),.012); m.rod((.12,-r-.045,b+h+.04),(.09,-r-.02,b+h-.12),.012)
    m.door(r+.005,.2,.22); m.beacon(.3,.1,b+h+.12,.26)
@model
def bottle(m):
    r=.37;b=.045
    lidded(m,r,0,0)
    fill=[(0,b+.03),(r-.03,b+.04)]+[(r-.03,b+.04+1.16*i/14) for i in range(1,15)]+[(r-.06,1.33),(.2,1.52),(.105,1.66),(.095,1.9),(0,1.9)]
    m.lathe(fill,26,FILL)
    m.lathe([(r-.04,b),(r,b+.05),(r,1.22),(r-.03,1.34),(.24,1.54),(.135,1.68),(.125,1.98)],30,GLASS)
    m.ring(.135,.02,(0,0,1.97),FIX,CREAM,U=20)
    m.lathe([(.125,1.98),(.14,1.99),(.14,2.2),(.12,2.22),(.06,2.24),(.045,2.36),(0,2.36)],20,ALT)
    m.lathe([(r+.01,b+.38),(r+.01,b+.94)],30,LABEL,CREAM,wrap=2)
    m.door(r+.005,.16,.2); m.beacon(0,0,2.35,.24)
@model
def shaker(m):
    r=.25;b=.035
    m.lathe([(r+.08,0),(r+.08,.025),(r+.07,b),(0,b)],24,FIX,STONE)
    m.lathe([(0,b+.02),(r-.02,b+.02)]+[(r-.02,b+.02+.62*i/9) for i in range(1,10)]+[(0,b+.64)],22,FILL)
    m.lathe([(r-.02,b),(r,b+.03),(r,b+.66),(r-.02,b+.68)],24,GLASS)
    m.lathe([(r+.008,b+.17),(r+.008,b+.53)],24,LABEL,CREAM,wrap=2)
    m.lathe([(r+.015,b+.67),(r+.02,b+.68),(r+.02,b+.8),(r-.01,b+.83),(r-.06,b+.89),(r-.13,b+.925),(0,b+.935)],24,ALT)
    for i in range(6): m.ball(.014,(.11*cos(i*tau/6),.11*sin(i*tau/6),b+.92),FIX,DARK,u=6,v=4)
    m.door(r+.002,.11,.13); m.beacon(0,0,b+.92,.13)
@model
def tub(m):
    r=.47;b=.045
    lidded(m,r,0,0)
    m.lathe([(0,b),(r-.06,b),(r-.02,b+.04),(r,b+.12),(r,b+.8),(r-.03,b+.86)],32,BODY)
    m.lathe([(r+.004,b+.27),(r+.004,b+.67)],32,LABEL,CREAM,wrap=2)
    m.win_ring(r,b+.2,18,.07,.07,lambda a:abs(a)<.3); m.win_ring(r,b+.345,18,.06,.05); m.win_ring(r,b+.6,18,.06,.05); m.win_ring(r,b+.745,18,.07,.07)
    jarlid(m,r+.01,b+.85,.2,ALT,44); m.door(r,.18,.17); m.ac(.1,.15,b+1.04); m.beacon(-.15,0,b+1.04,.22)
@model
def bear(m):      # the honey bear, standing as the city's monument
    b=.12
    m.lathe([(.5,0),(.5,.06),(.42,.08),(.42,b),(0,b)],28,FIX,STONE)
    m.ball(.36,(0,0,b+.36),FILL,scale=(1,.86,1.05),u=22,v=16)
    m.ball(.27,(0,-.02,b+.87),FILL,scale=(1,.92,.94),u=20,v=14)
    for s in(-1,1):
        m.ball(.10,(s*.19,.0,b+1.07),FILL,u=12,v=8); m.ball(.14,(s*.21,-.17,b+.1),FILL,scale=(1,1.3,.8),u=12,v=8)
        m.ball(.10,(s*.30,-.16,b+.50),FILL,scale=(.9,1.1,1.6),u=12,v=8,rot=Matrix.Rotation(s*.6,3,'Y')); m.ball(.024,(s*.085,-.245,b+.93),FIX,DARK,u=8,v=6)
    m.ball(.10,(0,-.235,b+.82),FIX,(.98,.82,.52),scale=(1,.7,.75),u=12,v=8); m.ball(.03,(0,-.31,b+.855),FIX,DARK,u=8,v=6)
    m.quad([(-.2,-.335,b+.25),(.2,-.335,b+.25),(.2,-.335,b+.57),(-.2,-.335,b+.57)],LABEL)
    m.box((.43,.012,.35),(0,-.325,b+.41),ALT,CREAM,.004,1)
    m.lathe([(.16,0),(.16,.09),(.07,.13),(.05,.27),(0,.29)],18,ALT,CREAM,(0,0,b+1.08)); m.beacon(0,0,b+1.35,.16)

# ---------- scenery ----------
GREEN=hexc('#2f6b4a'); TR=hexc('#6a4630')
@model
def pine(m):
    m.rod((0,0,0),(0,0,.2),.035,FIX,TR,6)
    for i,(r,z) in enumerate(((.24,.14),(.19,.32),(.14,.49),(.09,.64))):
        m.lathe([(0,z+.02),(r,z),(r*.45,z+.15),(0,z+.27)],9,FIX,tuple(c*(1+.12*i) for c in hexc('#24584a')),wob=lambda a,zz:1+.12*sin(a*3+i))
@model
def tree(m):
    m.rod((0,0,0),(0,0,.24),.028,FIX,TR,6)
    for x,y,z,r in((0,0,.36,.17),(.1,.05,.30,.12),(-.09,-.05,.31,.12),(.01,-.05,.47,.11)): m.ball(r,(x,y,z),FIX,GREEN,u=9,v=6)
@model
def lamp(m):
    m.rod((0,0,0),(0,0,.42),.012,FIX,DARK,6); m.rod((0,0,.42),(0,-.1,.45),.01,FIX,DARK,5); m.ball(.032,(0,-.11,.435),GLOW,(1,.74,.42),u=8,v=6)
@model
def car(m):
    m.box((.30,.145,.07),(0,0,.065),BODY,CREAM,.025,2); m.box((.17,.125,.065),(-.01,0,.125),FIX,(.12,.2,.24),.025,2); m.box((.12,.11,.012),(-.01,0,.158),BODY,CREAM,.004,1)
    for x in(-.09,.09):
        for y in(-.07,.07): m.rod((x,y-.012,.032),(x,y+.012,.032),.032,FIX,DARK,10)
    for y in(-.045,.045): m.ball(.016,(.15,y,.07),GLOW,(1,.93,.75),u=6,v=4); m.ball(.013,(-.15,y,.075),GLOW,(1,.1,.06),u=6,v=4)
@model
def truck(m):
    m.box((.32,.18,.2),(-.06,0,.16),FIX,CREAM,.015,1); m.box((.12,.17,.14),(.17,0,.12),BODY,CREAM,.025,2); m.box((.03,.14,.06),(.225,0,.15),FIX,(.12,.2,.24),.008,1)
    m.box((.325,.185,.035),(-.06,0,.13),BODY,CREAM,.004,1)
    for x in(-.14,.15):
        for y in(-.085,.085): m.rod((x,y-.012,.036),(x,y+.012,.036),.036,FIX,DARK,10)
    for y in(-.055,.055): m.ball(.017,(.235,y,.08),GLOW,(1,.93,.75),u=6,v=4); m.ball(.014,(-.225,y,.09),GLOW,(1,.1,.06),u=6,v=4)
@model
def peachtower(m):
    for i in range(6):
        a=i/6*tau+.3; m.rod((.42*cos(a),.42*sin(a),0),(.25*cos(a),.25*sin(a),1.5),.024,FIX,CREAM,8)
        b=a+tau/6
        for z,r in((.5,.363),(1.0,.306)): m.rod((r*cos(a),r*sin(a),z),(r*cos(b),r*sin(b),z),.012,FIX,CREAM,5)
        m.rod((.42*cos(a),.42*sin(a),0),(.363*cos(b),.363*sin(b),.5),.007,FIX,CREAM,4); m.rod((.363*cos(a),.363*sin(a),.5),(.306*cos(b),.306*sin(b),1),.007,FIX,CREAM,4)
    m.rod((0,0,0),(0,0,1.5),.05,FIX,CREAM,10); m.lathe([(.4,1.46),(.4,1.49),(0,1.49)],28,FIX,CREAM); m.ring(.4,.01,(0,0,1.57),FIX,CREAM,U=28,V=4)
    t=bmesh.new(); bmesh.ops.create_uvsphere(t,u_segments=36,v_segments=22,radius=.56)
    cols={}
    for v in t.verts:
        x,y,z=v.co; a=math.atan2(x,-y); th=math.acos(max(-1,min(1,z/.56)))
        c=1-.13*math.exp(-(a/.17)**2)*sin(th)**.6      # the cleft
        dip=.16*math.exp(-(th/.32)**2)
        v.co=Vector((x*c,y*c,z*.94-dip+ (-.05*math.exp(-((pi-th)/.25)**2)))); 
    fs=m.merge(t,FIX,(1,.5,.25),(0,0,1.98))
    for f in fs:
        c=f.calc_center_median(); k=max(0,min(1,.5+.55*c.x+.35*(c.z-1.98))); a=hexc('#f7a13c'); b=hexc('#e8483a'); f[m.c]=tuple(p+(q-p)*k for p,q in zip(a,b))
    m.rod((0,0,2.33),(.05,0,2.62),.025,FIX,TR,8)
    for s,l in((1,.42),(-1,.3)):
        P=[]
        n=8
        for i in range(n+1):
            u=i/n; w=.10*sin(pi*u)**.8; cx=s*(.03+l*u); z=2.56+.12*sin(pi*u*.9)-.10*u
            P.append((Vector((cx,-w,z-.03)),Vector((cx,0,z)),Vector((cx,w,z-.03))))
        for p,q in zip(P,P[1:]):
            for a,b in((0,1),(1,2)): m.quad([p[a],q[a],q[b],p[b]] if s>0 else [q[a],p[a],p[b],q[b]],FIX,hexc('#4f9a55'))
            for a,b in((0,1),(1,2)): m.quad(list(reversed([p[a]+Vector((0,0,-.004)),q[a]+Vector((0,0,-.004)),q[b]+Vector((0,0,-.004)),p[b]+Vector((0,0,-.004))] if s>0 else [q[a]-Vector((0,0,.004)),p[a]-Vector((0,0,.004)),p[b]-Vector((0,0,.004)),q[b]-Vector((0,0,.004))])),FIX,hexc('#3d7a45'))
    m.ball(.03,(.05,0,2.65),BEACON,(1,.2,.1),u=8,v=6)
@model
def wheel(m):     # citrus-slice observation wheel, axle at origin, facing front
    R=Matrix.Rotation(pi/2,3,'X'); o=hexc('#f08a24'); p=hexc('#ffd08a'); q=hexc('#ff9f2e')
    m.ring(1,.035,(0,0,0),FIX,o,R,56,6); m.ring(.93,.018,(0,0,0),GLOW,(1,.78,.42),R,56,4)
    for i in range(10):
        a0=i/10*tau; n=6; g=.055
        am=a0+tau/20
        def pt(r,a,y): return Vector((r*cos(a),y,r*sin(a)))
        c=pt(.13,am,0)
        arc=[pt(.87-.03*abs(2*j/n-1)**3,a0+g+(tau/10-2*g)*j/n,0) for j in range(n+1)]
        for y,rev in((-.022,False),(.022,True)):
            f=[c+Vector((0,y,0))]+[x+Vector((0,y,0)) for x in arc]
            m.tag([m.bm.faces.new([m.bm.verts.new(v) for v in (reversed(f) if rev else f)])],FIX,q,False)
        loop=[c]+arc
        for u,v in zip(loop,loop[1:]+loop[:1]): m.quad([u+Vector((0,-.022,0)),u+Vector((0,.022,0)),v+Vector((0,.022,0)),v+Vector((0,-.022,0))],FIX,p)
        m.rod((0,0,0),pt(.98,a0,0),.010,FIX,p,5)
        g0=pt(1.05,a0,0); m.ball(.06,g0,GLOW if i%2 else FIX,(1,.80,.5) if i%2 else CREAM,u=10,v=7)
    m.rod((0,-.14,0),(0,.14,0),.06,FIX,o,14)
@model
def wheelstand(m):
    for y in(-.13,.13):
        for x in(-.5,.5): m.rod((x,y*1.7,0),(0,y,1.2),.028,FIX,CREAM,8)
    m.box((1.25,.56,.05),(0,0,.025),FIX,STONE,.012,1); m.box((.2,.16,.16),(.5,-.3,.1),FIX,hexc('#d9482f'),.01,1); m.box((.24,.2,.03),(.5,-.3,.2),FIX,CREAM,.01,1)
@model
def peanut(m):    # peanut blimp, nose along +x
    L=1.0; prof=[]
    for i in range(29):
        t=i/28; x=(t-.5)*2*L; r=.34*math.sqrt(max(0,1-abs(2*t-1)**2.6))*(1-.26*math.exp(-((t-.5)/.13)**2)); prof.append((r,x))
    t=M('t'); t.lathe(prof,30,FIX,hexc('#d9a35b'),wob=lambda a,z:1+.028*(1 if round(a/tau*30)%2 else -1)+.012*sin(z*26))
    tb=bmesh.new(); R=Matrix.Rotation(pi/2,3,'Y'); mp={v:tb.verts.new(R@v.co) for v in t.bm.verts if v.link_faces}
    for f in t.bm.faces: tb.faces.new([mp[v] for v in f.verts])
    m.merge(tb,FIX,hexc('#d9a35b'))
    m.box((.42,.16,.13),(.05,0,-.36),FIX,CREAM,.04,2)
    for x in(-.08,.04,.16):
        for y,rv in((-.082,0),(.082,1)):
            q=[(x-.035,y,-.38),(x+.035,y,-.38),(x+.035,y,-.33),(x-.035,y,-.33)]; m.quad(q[::-1] if rv else q,GLOW,(1,.75,.4))
    red=hexc('#d9482f')
    for a in range(4):
        r=Matrix.Rotation(a*pi/2+pi/4,3,'X'); m.box((.26,.02,.3),r@Vector((-.86,0,.26)),FIX,red,.01,1,r)
    m.ball(.03,(1.0,0,0),BEACON,(1,.2,.1),u=8,v=6)
@model
def crane(m):
    y=hexc('#f0b429')
    m.box((.24,.24,.06),(0,0,.03),FIX,STONE,.01,1)
    for x in(-.05,.05):
        for z in(-.05,.05): m.rod((x,z,0),(x,z,1.5),.009,FIX,y,4)
    for i in range(10):
        z=i*.15; s=1 if i%2 else -1
        for yy in(-.05,.05): m.rod((-.05*s,yy,z),(.05*s,yy,z+.15),.006,FIX,y,4)
        for xx in(-.05,.05): m.rod((xx,-.05*s,z),(xx,.05*s,z+.15),.006,FIX,y,4)
    m.box((.1,.1,.12),(0,-.02,1.52),FIX,CREAM,.01,1); m.rod((0,0,1.5),(0,0,1.82),.012,FIX,y,5)
    for yy in(-.035,.035): m.rod((-.4,yy,1.6),(.95,yy,1.6),.008,FIX,y,4)
    m.rod((0,0,1.68),(.95,0,1.66),.008,FIX,y,4)
    for i in range(9): x=.05+i*.1; m.rod((x,-.035,1.6),(x+.05,0,1.67),.005,FIX,y,4); m.rod((x+.05,0,1.67),(x+.1,.035,1.6),.005,FIX,y,4)
    m.rod((0,0,1.82),(.8,0,1.66),.004,FIX,DARK,4); m.rod((0,0,1.82),(-.36,0,1.6),.004,FIX,DARK,4); m.box((.12,.1,.12),(-.36,0,1.56),FIX,STONE,.01,1)
    m.rod((.65,0,1.6),(.65,0,.95),.004,FIX,DARK,4); m.box((.16,.16,.1),(.65,0,.9),FIX,hexc('#b9774a'),.01,1); m.ball(.022,(0,0,1.84),BEACON,(1,.2,.1),u=8,v=6)
@model
def lot(m):       # cleared lot for something that ran out
    m.box((1.1,1.0,.04),(0,0,.02),FIX,hexc('#8a6a4c'),.01,1)
    for x in(-.5,.5):
        for y in(-.45,.45): m.box((.05,.05,.16),(x,y,.1),FIX,CREAM,.006,1)
    for z in(.09,.15):
        for y in(-.45,.45): m.box((1.0,.012,.025),(0,y,z),FIX,hexc('#e8632c') if z>.1 else CREAM,.002,1)
        for x in(-.5,.5): m.box((.012,.9,.025),(x,0,z),FIX,hexc('#e8632c') if z>.1 else CREAM,.002,1)
    m.rod((-.22,-.5,0),(-.22,-.5,.3),.014,FIX,TR,5); m.rod((.22,-.5,0),(.22,-.5,.3),.014,FIX,TR,5)
    m.box((.62,.02,.32),(0,-.51,.4),ALT,CREAM,.006,1); m.quad([(-.28,-.523,.26),(.28,-.523,.26),(.28,-.523,.54),(-.28,-.523,.54)],LABEL)
@model
def shelf(m):     # 10.6 wide, 3.7 deep board; top surface at z=0
    m.box((10.6,3.7,.26),(0,0,-.131),WOOD,hexc('#8a5634'),.05,3)
    for x in(-5.42,5.42): m.box((.26,3.9,2.0),(x,0,-.75),WOOD,hexc('#74462a'),.05,3)
@model
def plate(m):     # brass label holder, face plane left for the page's lettering
    m.box((2.9,.03,.34),(0,0,0),METAL,BRASS,.012,2); m.box((2.76,.02,.25),(0,-.012,0),FIX,CREAM,.004,1)
    for x in(-1.4,1.4): m.ball(.022,(x,-.02,0),METAL,BRASS,u=8,v=6)
def tower(m,x,y,w,d,h,col,rows,cols,top=None,round_=False):
    n0=len(m.bm.faces)
    if round_: m.lathe([(w/2,0),(w/2,h),(w/2-.03,h+.02),(0,h+.02)],28,FIX,col,(x,y,0))
    else: m.box((w,d,h),(x,y,h/2),FIX,col,.015,1)
    for i in range(rows):
        z=.12+(h-.2)*i/(rows-1)
        for j in range(cols):
            if round_:
                a=(j-(cols-1)/2)/cols*pi*.95; mm=Matrix.Rotation(a,3,'Z'); r=w/2+.008
                pts=[mm@Vector(p)+Vector((x,y,0)) for p in((-.03,-r,z-.028),(.03,-r,z-.028),(.03,-r,z+.028),(-.03,-r,z+.028))]
            else:
                xx=x+(j-(cols-1)/2)*(w-.06)/cols; pts=[(xx-.028,y-d/2-.008,z-.028),(xx+.028,y-d/2-.008,z-.028),(xx+.028,y-d/2-.008,z+.028),(xx-.028,y-d/2-.008,z+.028)]
            m.quad(pts,WIN)
        if not round_:
            for s in(-1,1):
                for j in range(max(2,cols-2)):
                    yy=y+(j-(max(2,cols-2)-1)/2)*(d-.06)/max(2,cols-2); q=[(x+s*(w/2+.008),yy-.028,z-.028),(x+s*(w/2+.008),yy+.028,z-.028),(x+s*(w/2+.008),yy+.028,z+.028),(x+s*(w/2+.008),yy-.028,z+.028)]
                    m.quad(q if s>0 else q[::-1],WIN)
@model
def skyline(m):   # a loose nod to Midtown and Downtown Atlanta
    a=hexc('#7d4a44'); b=hexc('#3f6470'); c=hexc('#b98a6a'); d=hexc('#52606b'); e=hexc('#93a7a5')
    # stepped red tower with a lattice pyramid and needle
    tower(m,-.6,.1,.95,.8,3.5,a,20,8); m.box((.82,.68,.22),(-.6,.1,3.6),FIX,a,.01,1)
    for i in range(7): k=1-i/7.5; m.box((.72*k,.6*k,.035),(-.6,.1,3.76+i*.12),GLOW,(1,.66,.30),.004,1)
    for sx in(-1,1):
        for sy in(-1,1): m.rod((-.6+sx*.38,.1+sy*.31,3.7),(-.6,.1,4.62),.018,METAL,BRASS,5)
    m.rod((-.6,.1,4.55),(-.6,.1,5.2),.02,METAL,BRASS,6,.004); m.ball(.03,(-.6,.1,5.2),BEACON,(1,.2,.1),u=8,v=6)
    # round glass hotel with a disc restaurant
    tower(m,1.0,.05,.78,.78,3.05,b,19,11,round_=True); m.lathe([(.3,3.05),(.3,3.12),(.46,3.14),(.46,3.26),(.3,3.3),(0,3.3)],28,FIX,e,(1.0,.05,0)); m.ring(.465,.018,(1.0,.05,3.2),GLOW,(1,.8,.5),U=30,V=4); m.rod((1,.05,3.3),(1,.05,3.75),.014,METAL,STEEL,5); m.ball(.026,(1,.05,3.77),BEACON,(1,.2,.1),u=8,v=6)
    # twin-peaked postmodern tower
    tower(m,2.2,.15,.9,.7,2.7,c,16,7); 
    for i in range(5): k=1-i/5.4; m.box((.8*k,.6*k,.13),(2.2,.15,2.76+i*.12),FIX,c,.01,1)
    m.rod((2.2,.15,3.25),(2.2,.15,3.75),.014,METAL,BRASS,5)
    tower(m,-2.0,.1,.85,.7,2.5,d,15,7); m.box((.6,.5,.22),(-2.0,.1,2.6),FIX,d,.01,1); m.box((.36,.3,.2),(-2.0,.1,2.78),FIX,e,.01,1); m.rod((-2,.1,2.9),(-2,.1,3.4),.014,METAL,STEEL,5)
    tower(m,.2,-.35,.62,.5,1.75,e,10,5); tower(m,3.25,0,.72,.7,1.9,b,11,6); tower(m,-3.1,.05,.8,.7,1.75,c,10,6); tower(m,-1.35,-.35,.6,.5,1.35,b,8,5); tower(m,1.72,-.4,.5,.45,1.3,a,8,4)
    tower(m,4.1,.1,.6,.6,1.3,d,8,5); tower(m,-4.0,.1,.66,.6,1.15,e,7,5); tower(m,2.75,-.45,.5,.4,.95,d,6,4); tower(m,-2.6,-.4,.5,.4,1.0,a,6,4)


COPPER=hexc('#3f8f7f'); STUCCO=hexc('#ead2a6'); RED=hexc('#c8432c')
@model
def foodhall(m):  # market hall with a copper barrel roof and glowing stalls (the sign's letters are separate, see E/A/T/S)
    m.box((2.5,1.1,.05),(0,0,.025),FIX,STONE,.012,1)
    m.box((2.3,.8,.62),(0,.08,.36),FIX,STUCCO,.01,1); m.box((2.36,.86,.04),(0,.08,.68),FIX,CREAM,.008,1)
    n=14; R=.41; rib=lambda x,r:[Vector((x,.08-r*cos(i/n*pi),.70+r*1.05*sin(i/n*pi))) for i in range(n+1)]
    a,b=rib(-1.14,R),rib(1.14,R)
    fs=[]; va=[m.bm.verts.new(p) for p in a]; vb=[m.bm.verts.new(p) for p in b]
    for i in range(n): fs.append(m.bm.faces.new((va[i],vb[i],vb[i+1],va[i+1])))
    m.tag(fs,FIX,COPPER,True)
    for s,p in((-1,a),(1,b)):   # fan windows close the ends of the roof
        m.tag([m.bm.faces.new([m.bm.verts.new(v) for v in(p if s<0 else p[::-1])])],FIX,STUCCO,False)
        for k in range(5):
            t0,t1=(k+.12)/5*pi,(k+.88)/5*pi; q=[Vector((s*1.147,.08-r*cos(t),.73+r*sin(t))) for r,t in((.12,t0),(.32,t0),(.32,t1),(.12,t1))]
            m.quad(q if s<0 else q[::-1],WIN)
    for k in range(7):   # standing seams
        x=-1.12+k*2.24/6; c=rib(x,R+.008)
        for p,q in zip(c,c[1:]): m.rod(p,q,.014,FIX,CREAM,4)
    # round lantern on the ridge
    m.lathe([(.17,1.08),(.17,1.18),(.14,1.19),(.14,1.36),(.19,1.37),(.17,1.43),(.10,1.50),(0,1.54)],20,FIX,COPPER,(0,.12,0))
    for k in range(8):
        t=(k+.5)/8*tau; mm=Matrix.Rotation(t,3,'Z'); m.quad([mm@Vector(p)+Vector((0,.12,0)) for p in((-.035,-.146,1.21),(.035,-.146,1.21),(.035,-.146,1.34),(-.035,-.146,1.34))],WIN)
    m.rod((0,.12,1.54),(0,.12,1.72),.01,METAL,BRASS,6); m.ball(.025,(0,.12,1.73),BEACON,(1,.2,.1),u=8,v=6)
    # stepped front that carries the sign
    m.box((1.24,.2,.98),(0,-.38,.54),FIX,RED,.012,1); m.box((1.32,.26,.05),(0,-.38,1.05),FIX,CREAM,.01,1)
    m.door(.48,.34,.36,awn=FIX)
    for x in(-.43,.43): m.win_flat(x,.48,.30,.18,.26)
    for x in(-.42,-.14,.14,.42): m.win_flat(x,.48,.76,.15,.2)
    # stalls under striped awnings
    for s in(-1,1):
        x0=s*.89; m.quad([(x0-.22,-.326,.12),(x0+.22,-.326,.12),(x0+.22,-.326,.44),(x0-.22,-.326,.44)],GLOW,(1,.72,.38))
        m.box((.48,.13,.12),(x0,-.40,.11),FIX,hexc('#8a5634'),.008,1)
        for k in range(6):
            m.box((.082,.24,.014),(x0+(k-2.5)*.082,-.42,.50),FIX,CREAM if k%2 else COPPER,0,1,Matrix.Rotation(.42,3,'X'))
            m.ball(.034,(x0+(k-2.5)*.078,-.40,.195),FIX,[RED,hexc('#e7a13a'),hexc('#7d9c58')][k%3],u=8,v=6)
        for y in(-.14,.12,.36): m.quad([(s*1.158,y-.07,.24),(s*1.158,y+.07,.24),(s*1.158,y+.07,.54),(s*1.158,y-.07,.54)][::s],WIN)
def letter(ch):
    def f(m):
        t=.07;W=.26;H=.34; L=-W/2+t/2; row=lambda *zs:[(0,z,W,t) for z in zs]; lo,mid,hi=t/2,H/2,H-t/2
        bars={'E':[(L,H/2,t,H)]+row(lo,mid,hi),'A':[(L,H/2,t,H),(-L,H/2,t,H)]+row(mid-.02,hi),'T':[(0,H/2,t,H)]+row(hi),'S':row(lo,mid,hi)+[(L,H*.73,t,H*.45),(-L,H*.27,t,H*.45)]}[ch]
        for x,z,w,h in bars: m.box((w,.05,h),(x,0,z),GLOW,(1,.84,.42),.006,1)
    f.__name__='letter'+ch; return f
for ch in 'EATS': model(letter(ch))
@model
def produce(m):    # a little green pickup with crates of fruit in the back
    g=COPPER; w=(.95,.93,.86)
    m.box((.46,.17,.05),(0,0,.085),FIX,g,.012,1); m.box((.13,.16,.17),(.05,0,.18),FIX,g,.03,2); m.box((.11,.15,.07),(.165,0,.135),FIX,g,.025,2)
    m.box((.012,.13,.07),(.117,0,.215),FIX,(.12,.2,.24),.004,1)
    for y in(-.081,.081): m.box((.08,.006,.06),(.05,y,.215),FIX,(.12,.2,.24),.002,1); m.box((.21,.014,.06),(-.125,y,.14),FIX,w,.003,1)
    m.box((.012,.17,.06),(-.23,0,.14),FIX,w,.003,1); m.box((.02,.17,.02),(.228,0,.075),METAL,STEEL,.004,1)
    for i,x in enumerate((-.175,-.075)):
        m.box((.088,.13,.06),(x,0,.145),FIX,hexc('#8a5634'),.004,1)
        for k in range(6): m.ball(.022,(x+(k%2-.5)*.042,(k//2-1)*.04,.185),FIX,[RED,hexc('#f08a3c')][i],u=7,v=5)
    for x in(-.14,.15):
        for y in(-.082,.082): m.rod((x,y-.013,.045),(x,y+.013,.045),.045,FIX,DARK,12); m.rod((x,y-.016,.045),(x,y+.016,.045),.02,FIX,w,8)
    for y in(-.055,.055): m.ball(.018,(.222,y,.135),GLOW,(1,.93,.75),u=8,v=6); m.ball(.012,(-.236,y,.095),GLOW,(1,.1,.06),u=6,v=4)
@model
def court(m):      # hard court; the ball and players are moved by the page
    G=hexc('#2f7a55'); B=hexc('#2a5fa3'); L=(.97,.97,.92)
    m.box((2.5,1.42,.05),(0,0,.025),FIX,G,.012,1)
    m.quad([(-.95,-.45,.053),(.95,-.45,.053),(.95,.45,.053),(-.95,.45,.053)],FIX,B)
    ln=lambda x,y,w,h:m.quad([(x-w/2,y-h/2,.056),(x+w/2,y-h/2,.056),(x+w/2,y+h/2,.056),(x-w/2,y+h/2,.056)],FIX,L)
    for y in(-.45,-.34,.34,.45): ln(0,y,1.9,.014)
    for x in(-.95,.95): ln(x,0,.014,.9)
    for x in(-.51,.51): ln(x,0,.014,.68)
    ln(0,0,1.02,.014)
    for y in(-.52,.52): m.rod((0,y,.05),(0,y,.2),.012,FIX,DARK,6)
    m.box((.008,1.04,.02),(0,0,.19),FIX,L,0)
    for i in range(27): y=-.51+i*.0392; m.rod((0,y,.06),(0,y,.18),.0025,FIX,DARK,3)
    for z in(.09,.12,.15): m.rod((0,-.52,z),(0,.52,z),.0025,FIX,DARK,3)
    for x in(-1.2,1.2):
        for y in(-.66,.66): m.rod((x,y,.05),(x,y,.8),.014,FIX,CREAM,6); m.box((.14,.05,.08),(x*.98,y*.97,.82),GLOW,(1,.95,.82),.008,1)
    for i in range(3): m.box((1.5,.09,.06+.06*i),(0,.56+.075*i,.05+(.06+.06*i)/2),FIX,CREAM,.006,1)
    for i in range(11): m.ball(.028,(-.62+i*.125,.56+.075*(i%3),.16+.06*(i%3)),FIX,[hexc('#e7a13a'),hexc('#2f7f86'),hexc('#d9482f'),CREAM][i%4],u=7,v=5)
@model
def player(m):
    m.rod((-.025,0,0),(-.012,0,.09),.013,FIX,hexc('#8a5a3c'),6); m.rod((.025,0,0),(.012,0,.09),.013,FIX,hexc('#8a5a3c'),6)
    m.rod((0,0,.085),(0,0,.17),.034,BODY,CREAM,10,.026); m.ball(.026,(0,0,.2),FIX,hexc('#8a5a3c'),u=8,v=6); m.box((.055,.055,.012),(0,0,.217),FIX,(.96,.96,.92),.004,1)
    m.rod((.02,0,.15),(.075,-.02,.13),.009,FIX,hexc('#8a5a3c'),5); m.rod((.075,-.02,.13),(.12,-.03,.15),.004,FIX,DARK,4); m.ring(.026,.004,(.142,-.034,.158),FIX,hexc('#d9482f'),Matrix.Rotation(pi/2,3,'X'),12,4)

# ---------- normals, ambient occlusion, export ----------
random.seed(4)
def hemi(n=40):
    r=[]
    for i in range(n):
        u=(i+.5)/n; ph=i*2.399963; rr=math.sqrt(u); r.append(Vector((rr*cos(ph),rr*sin(ph),math.sqrt(1-u))))
    return r
H=hemi()
res={}; total=0
for m in A:
    bm=m.bm
    loose=[v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm,geom=loose,context='VERTS')
    lathed=m.name
    bm.normal_update(); bmesh.ops.triangulate(bm,faces=bm.faces[:],quad_method='BEAUTY'); bm.normal_update()
    solid=bmesh.new(); mp={}
    for f in bm.faces:
        if f[m.k]==GLASS: continue
        for v in f.verts:
            if v not in mp: mp[v]=solid.verts.new(v.co)
        solid.faces.new([mp[v] for v in f.verts])
    ground=m.name not in('wheel','peanut','canroof','plate','shelf','letterE','letterA','letterT','letterS')
    if ground: solid.faces.new([solid.verts.new(p) for p in((-9,-9,0),(9,-9,0),(9,9,0),(-9,9,0))])
    solid.normal_update(); tree_=BVHTree.FromBMesh(solid); solid.free()
    acache={}
    def ao(p,n):
        key=(round(p.x,3),round(p.y,3),round(p.z,3),round(n.x,1),round(n.y,1),round(n.z,1))
        if key in acache: return acache[key]
        q=Vector((0,0,1)).rotation_difference(n); o=p+n*.012; hit=0; D=.7
        for d in H:
            h=tree_.ray_cast(o,q@d,D)
            if h[0]: hit+=(1-h[3]/D)**.7
        acache[key]=1-hit/len(H); return acache[key]
    ca=cos(math.radians(38)); verts={}; idx=[[],[]]; buf=[]
    xs=[v.co for v in bm.verts]; lo=Vector([min(v[i] for v in xs) for i in range(3)]); hi=Vector([max(v[i] for v in xs) for i in range(3)])
    ext=max(max(abs(x) for x in lo),max(abs(x) for x in hi))
    for f in bm.faces:
        k=f[m.k]; g=1 if k==GLASS else 0
        for l in f.loops:
            n=Vector()
            if f.smooth:
                for g2 in l.vert.link_faces:
                    if g2.smooth and g2.normal.dot(f.normal)>ca: n+=g2.normal*g2.calc_area()
            n=(n if n.length>1e-9 else f.normal).normalized()
            p=l.vert.co; a=1 if k in(GLASS,WIN,GLOW,BEACON) else ao(p,n)
            c=f[m.c]; uv=l[m.uv].uv
            q=lambda x,s:max(-s,min(s,int(round(x*s))))
            rec=struct.pack('<3h3b5B2h',q(p.x/ext,32767),q(p.z/ext,32767),q(-p.y/ext,32767),q(n.x,127),q(n.z,127),q(-n.y,127),k,int(a*255),*[max(0,min(255,int(x*255+.5))) for x in c],q(uv[0]/4,32767),q(uv[1]/4,32767))
            i=verts.get(rec)
            if i is None: i=verts[rec]=len(buf); buf.append(rec)
            idx[g].append(i)
    total+=len(buf); assert len(buf)<65536
    b64=lambda b:base64.b64encode(b).decode()
    res[m.name]={'n':len(buf),'ext':round(ext,5),'h':round(hi.z,4),'v':b64(b''.join(buf)),'i':b64(struct.pack('<%dH'%len(idx[0]),*idx[0])),'g':b64(struct.pack('<%dH'%len(idx[1]),*idx[1]))}
    print(m.name,len(buf),len(idx[0])//3,len(idx[1])//3,round(hi.z,2))
json.dump(res,open(OUT+'/models.json','w'),separators=(',',':'))
print('total',total)
# a .blend with everything laid out, for editing by hand
bpy.ops.wm.read_factory_settings(use_empty=True)
pal={BODY:(.8,.25,.15),LABEL:(.95,.9,.8),WIN:(1,.7,.3),METAL:(.75,.77,.78),ALT:(.2,.45,.45),GLASS:(.8,.95,.95),BEACON:(1,.3,.1),FILL:(.9,.65,.3)}
x=0
for m in A:
    me=bpy.data.meshes.new(m.name); m.bm.to_mesh(me); at=me.color_attributes.new('Color','FLOAT_COLOR','CORNER')
    for p in me.polygons:
        k=me.attributes['kind'].data[p.index].value; c=pal.get(k) or tuple(me.attributes['col'].data[p.index].vector)
        for li in p.loop_indices: at.data[li].color=(*c,1)
    o=bpy.data.objects.new(m.name,me); w=max(v.co.x for v in me.vertices)-min(v.co.x for v in me.vertices); x+=w/2; o.location=(x,0,0); x+=w/2+.5; bpy.context.scene.collection.objects.link(o)
bpy.ops.wm.save_as_mainfile(filepath=OUT+'/../pantry-city.blend',compress=True)
