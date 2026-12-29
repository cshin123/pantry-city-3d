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
TR=hexc('#5c3d2a'); BRICK=hexc('#9c4a34'); LEAF=11
random.seed(12)
def tone(c,k): return tuple(max(0,min(1,x*k)) for x in c)
def bough(m,r,z,drop,n,col,k0):      # a ragged ring of drooping branches
    c=m.bm.verts.new((0,0,z+drop*1.15)); ring=[]
    for i in range(n*2):
        a=i/(n*2)*tau+k0; rr=r*(1 if i%2 else .60)*random.uniform(.88,1.1); ring.append(m.bm.verts.new((rr*cos(a),rr*sin(a),z-(drop*.28 if i%2 else -.03)+random.uniform(-.012,.012))))
    under=m.bm.verts.new((0,0,z+drop*.32)); fs=[]
    for i in range(n*2):
        j=(i+1)%(n*2); fs.append(m.bm.faces.new((c,ring[i],ring[j]))); fs.append(m.bm.faces.new((under,ring[j],ring[i])))
    m.tag(fs,LEAF,col,False)
@model
def pine(m):          # layered conifer
    m.rod((0,0,0),(0,0,.9),.035,FIX,TR,6,.008); g=hexc('#2c6650')
    for i in range(6): u=i/5; bough(m,.27*(1-u)**.85+.04,.13+u*.66,.22-.06*u,7 if i<4 else 5,tone(g,.82+.42*u+random.uniform(-.06,.06)),i*1.1)
def blob(m,p,r,col,sq=.85):
    t=bmesh.new(); bmesh.ops.create_icosphere(t,subdivisions=SUB,radius=r*(1.1 if SUB==1 else 1))
    for v in t.verts: d=v.co.normalized(); n=1+.13*sin(d.x*7+p[0]*30)*sin(d.y*8+p[1]*20)+.10*sin(d.z*9+p[2]*25)+random.uniform(-.025,.025); v.co=Vector((v.co.x*n,v.co.y*n,v.co.z*n*sq))
    m.merge(t,LEAF,col,p)
def broad(m,g,lo=0):
    global SUB; SUB=1 if lo else 2
    m.rod((0,0,0),(.01,0,.3),.032,FIX,TR,6,.02)
    for a in(() if lo else (0,2.1,4.2)): m.rod((.01,0,.2),(.1*cos(a),.1*sin(a),.34),.016,FIX,TR,4,.008)
    for i,(x,y,z,r) in enumerate(((0,0,.46,.17),(.12,.04,.38,.125),(-.11,.06,.39,.13),(-.02,-.12,.38,.125),(.05,.1,.52,.11),(-.07,-.03,.55,.105))): blob(m,(x,y,z),r,tone(g,.85+.3*(z-.36)/.2+random.uniform(-.05,.05)))
@model
def tree(m): broad(m,hexc('#4f8a4e'))
@model
def dogwood(m): broad(m,hexc('#e9a9a6'),1)        # Georgia dogwood in bloom
@model
def maple(m): broad(m,hexc('#d9782f'),1)
@model
def oak(m): broad(m,hexc('#4f8a4e'),1)
@model
def farpine(m):
    for z,r in((.1,.3),(.38,.2)): m.lathe([(r,z),(0,z+.5)],6,LEAF,tone(hexc('#24584a'),.8+z))
@model
def rock(m):
    t=bmesh.new(); bmesh.ops.create_icosphere(t,subdivisions=1,radius=.33)
    for v in t.verts: n=random.uniform(.82,1.12); v.co=Vector((v.co.x*n*1.2,v.co.y*n,max(-.05,v.co.z*n*.75)))
    for f in m.merge(t,FIX,hexc('#8d8478')): f.smooth=False
@model
def cabin(m):
    W=hexc('#8a4f34'); m.box((.62,.46,.05),(0,0,.025),FIX,STONE,.01,1)
    for i in range(6): m.box((.54,.38,.052),(0,0,.075+i*.054),FIX,tone(W,1+.12*(i%2)),.012,1)
    for s in(-1,1):
        f=m.quad([(s*.27,-.19,.37),(s*.27,.19,.37),(s*.27,0,.56),(s*.27,0,.56001)],FIX,W); m.box((.64,.29,.03),(0,s*.115,.47),FIX,hexc('#2f4a4e'),.006,1,Matrix.Rotation(-s*.80,3,'X'))
    m.box((.09,.09,.3),(.15,.09,.55),FIX,BRICK,.008,1); m.door(.19,.09,.17,-.02)
    for x in(-.18,.16): m.win_flat(x,.19,.21,.08,.09)
    for fc in 'lr': m.win_flat(0,.27,.22,.1,.09,fc)
    m.box((.5,.14,.02),(0,-.27,.05),FIX,hexc('#a8764c'),.004,1)
    for x in(-.24,.24): m.rod((x,-.33,.05),(x,-.33,.27),.01,FIX,CREAM,5)
    m.box((.54,.2,.018),(0,-.27,.28),FIX,hexc('#2f4a4e'),.004,1,Matrix.Rotation(.2,3,'X'))
@model
def boat(m):          # little sloop with a cabin light
    pr=[(0,.0),(.10,.0),(.15,.06),(.165,.12)]; n=len(m.bm.faces)
    fs=m.lathe([(0,0),(.10,.0),(.14,.05),(.165,.12),(.15,.12),(.13,.08),(0,.08)],20,FIX,CREAM,squash=1)
    for v in {v for f in fs for v in f.verts}: v.co.x*=2.5-1.0*max(0,v.co.x/.17)*0; v.co.y*=1-.55*max(0,v.co.x/.42)**2
    m.box((.2,.13,.06),(-.03,0,.12),FIX,hexc('#8a5634'),.015,1); m.box((.03,.135,.03),(.0,0,.13),GLOW,(1,.72,.36),.002,1); m.rod((.06,0,.1),(.06,0,.98),.009,FIX,CREAM,5); m.rod((.06,0,.2),(-.36,0,.2),.007,FIX,CREAM,5)
    def sail(P,c):
        for o in(-.004,.004): m.quad([Vector(p)+Vector((0,o,0)) for p in(P if o<0 else P[::-1])],FIX,c)
    sail([(.05,0,.23),(.05,0,.94),(-.1,.03,.58),(-.33,.03,.23)][::-1],(.98,.93,.82)); sail([(.39,0,.14),(.08,0,.86),(.08,.02,.5),(.1,.02,.18)],hexc('#d9482f')); m.ball(.014,(.06,0,1.0),GLOW,(1,.9,.7),u=6,v=4)
@model
def balloon(m):       # a peach-striped hot-air balloon
    prof=[(.09,.62),(.16,.70),(.30,.88),(.42,1.08),(.48,1.30),(.46,1.50),(.36,1.68),(.2,1.79),(0,1.83)]
    fs=m.lathe(prof,24,GLOW,(1,.5,.25))
    for f in fs: c=f.calc_center_median(); i=int(((math.atan2(c.y,c.x)+tau)%tau)/tau*12); b=1-.55*min(1,max(0,(c.z-.7)/1.1)); f[m.c]=tuple(x*b for x in((.95,.42,.20),(.98,.80,.52))[i%2])
    m.box((.17,.17,.14),(0,0,.34),FIX,hexc('#8a5634'),.02,2); m.ball(.03,(0,0,.52),GLOW,(1,.8,.4),(1,1,1.6),8,6)
    for x in(-.07,.07):
        for y in(-.07,.07): m.rod((x,y,.4),(x*1.1,y*1.1,.66),.005,FIX,DARK,3)
@model
def bridge(m):        # 24 long cable bridge, deck at z=0, runs along x
    m.box((24,.62,.09),(0,0,-.05),FIX,hexc('#5b5f62'),0,1)
    for s in(-1,1): m.box((24,.03,.06),(0,s*.3,.02),FIX,CREAM,0,1)
    for x in(-5.4,5.4):
        for s in(-1,1): m.box((.16,.10,4.6),(x,s*.36,1.0),FIX,CREAM,.02,1)
        for z in(1.3,3.1): m.box((.12,.8,.14),(x,0,z),FIX,CREAM,.02,1)
        for s in(-1,1): m.ball(.05,(x,s*.36,3.36),BEACON,(1,.25,.1),u=6,v=4)
        for i in range(1,10):
            for d in(-1,1):
                for s in(-1,1): m.rod((x,s*.36,3.2-.09*i),(x+d*i*.56,s*.32,0),.008,GLOW,(.55,.40,.24),3)
        m.box((.6,1.0,.4),(x,0,-1.25),FIX,STONE,.03,1)
    for i in range(41):
        for s in(-1,1): m.ball(.022,(-12+i*.6,s*.31,.09),GLOW,(1,.74,.42),u=5,v=3)
@model
def dock(m):
    for i in range(14): m.box((.13,.5,.025),(.07+i*.145,0,.2),FIX,tone(hexc('#a8764c'),random.uniform(.8,1.1)),.003,1)
    for i in range(5):
        for s in(-1,1): m.rod((.1+i*.46,s*.24,-.3),(.1+i*.46,s*.24,.3),.02,FIX,TR,5)
    for s in(-1,1): m.rod((1.95,s*.24,.2),(1.95,s*.24,.62),.012,FIX,DARK,5); m.ball(.035,(1.95,s*.24,.64),GLOW,(1,.74,.42),u=7,v=5)
# ---- street life, sized to the shelf city
SK=[hexc(c) for c in('#8a5a3c','#d9a583','#5b3a28','#b97f58')]
def person(m,shirt,trou,skin,hair,stride=.03,hat=None):
    for s in(-1,1): m.rod((s*stride,s*.013,0),(0,s*.011,.092),.012,FIX,trou,5)
    m.rod((0,0,.086),(0,0,.168),.028,FIX,shirt,8,.024)
    for s in(-1,1): m.rod((0,s*.03,.158),(-s*stride*.9,s*.038,.10),.008,FIX,shirt,4); 
    m.ball(.024,(0,0,.198),FIX,skin,u=8,v=6); m.ball(.0255,(-.004,0,.204),FIX,hair,(1,1,.85),8,5)
    if hat: m.lathe([(.04,.212),(.04,.216),(.022,.22),(.02,.236),(0,.238)],10,FIX,hat)
@model
def walkA(m): person(m,hexc('#d9482f'),hexc('#24485a'),SK[0],hexc('#2a1c14'))
@model
def walkB(m): person(m,hexc('#f2e3c6'),hexc('#6a4630'),SK[1],hexc('#b98a3a'),hat=hexc('#e7a13a'))
@model
def walkC(m): person(m,hexc('#2f7f86'),hexc('#d8cbb0'),SK[3],hexc('#1a1a1a')); m.box((.03,.025,.045),(-.032,0,.135),FIX,hexc('#e7a13a'),.006,1)
@model
def walkD(m): # with a dog
    person(m,hexc('#7d9c58'),hexc('#24485a'),SK[2],hexc('#1a1412')); m.rod((.10,.05,.045),(.17,.05,.05),.017,FIX,hexc('#c98a4a'),6); m.ball(.017,(.185,.05,.068),FIX,hexc('#c98a4a'),u=6,v=4); m.rod((.098,.05,.05),(.075,.05,.075),.005,FIX,hexc('#c98a4a'),3)
    for x in(.11,.16):
        for y in(.04,.06): m.rod((x,y,0),(x,y,.04),.005,FIX,hexc('#a86f38'),3)
    m.rod((.17,.05,.065),(.02,.035,.11),.002,FIX,DARK,3)
@model
def cafe(m):          # umbrella table, two chairs, two guests
    m.lathe([(.09,.10),(.09,.108),(0,.108)],12,FIX,CREAM); m.rod((0,0,0),(0,0,.34),.007,FIX,CREAM,5)
    n=8; rim_=[Vector((.2*cos(i/n*tau),.2*sin(i/n*tau),.265)) for i in range(n)]; top=Vector((0,0,.345))
    for i in range(n):
        a,b=rim_[i],rim_[(i+1)%n]; k,c=(BODY,CREAM) if i%2 else(FIX,CREAM); m.quad([a,b,top,top+Vector((0,0,.0001))],k,c); m.quad([b,a,top-Vector((0,0,.004)),top-Vector((0,0,.0041))],FIX,(.75,.6,.45)); m.quad([a-Vector((0,0,.02)),b-Vector((0,0,.02)),b,a],k,c)
    m.ball(.013,(.03,.02,.122),GLOW,(1,.7,.34),u=6,v=4)
    for s,sh in((-1,hexc('#24485a')),(1,hexc('#d9482f'))):
        x=s*.135; m.box((.06,.06,.008),(x,0,.065),FIX,DARK,.002,1); m.box((.008,.06,.075),(x+s*.03,0,.105),FIX,DARK,.002,1)
        for dx in(-.025,.025): m.rod((x+dx,0,0),(x+dx,0,.065),.004,FIX,DARK,3)
        m.rod((x,0,.07),(x,0,.145),.026,FIX,sh,7,.022); m.ball(.023,(x,0,.172),FIX,SK[0 if s<0 else 1],u=7,v=5); m.ball(.0245,(x+s*.004,0,.178),FIX,hexc('#2a1c14'),(1,1,.85),7,4); m.rod((x,0,.075),(x-s*.055,0,.07),.011,FIX,hexc('#d8cbb0'),4)
@model
def bench(m):
    for i in range(3): m.box((.24,.02,.008),(0,-.03+i*.024,.06),FIX,hexc('#a8764c'),.002,1)
    for i in range(2): m.box((.24,.008,.022),(0,.032+i*.004,.085+i*.028),FIX,hexc('#a8764c'),.002,1)
    for x in(-.1,.1): m.box((.012,.07,.06),(x,0,.03),FIX,DARK,.002,1)
@model
def planter(m):
    m.box((.26,.09,.07),(0,0,.035),BODY,CREAM,.008,1)
    for i in range(5): m.ball(.035,(-.1+i*.05,random.uniform(-.01,.01),.085),LEAF,hexc('#4f8a4e'),u=6,v=4)
    for i in range(9): m.ball(.011,(-.11+i*.027,random.uniform(-.03,.02),.112+random.uniform(0,.012)),FIX,[hexc('#f2c14e'),hexc('#e86a5a'),(1,.95,.9)][i%3],u=5,v=3)
@model
def hydrant(m): m.lathe([(.022,0),(.022,.01),(.015,.015),(.015,.06),(.02,.063),(.014,.08),(0,.088)],8,FIX,hexc('#d9482f')); m.rod((-.024,0,.045),(.024,0,.045),.007,FIX,hexc('#e7a13a'),5)
@model
def cart(m):          # peach stand on wheels
    m.box((.3,.15,.1),(0,0,.1),BODY,CREAM,.01,1); m.box((.31,.16,.012),(0,0,.155),FIX,hexc('#a8764c'),.002,1)
    for x in(-.13,.13): m.rod((x,.06,.15),(x,.06,.34),.006,FIX,CREAM,4); m.rod((x,-.06,.15),(x,-.06,.34),.006,FIX,CREAM,4)
    for i in range(6): m.box((.055,.22,.012),(-.1375+i*.055,-.01,.345),BODY if i%2 else FIX,CREAM,.002,1,Matrix.Rotation(.22,3,'X'))
    for i in range(12): m.ball(.021,(-.115+(i%6)*.046,-.035+.05*(i//6),.172),FIX,[hexc('#f7a13c'),hexc('#ee6f43')][i%2],u=6,v=4)
    for x in(-.09,.09): m.ring(.04,.006,(x,-.085,.045),FIX,DARK,Matrix.Rotation(pi/2,3,'X'),12,4)
    m.box((.24,.004,.02),(0,-.115,.318),GLOW,(1,.72,.38),0,1)
@model
def fence(m):         # 1.0 long balustrade for the street edge
    m.box((1.0,.02,.014),(0,0,.12),FIX,hexc('#d8c6a4'),0,1); m.box((1.0,.02,.012),(0,0,.018),FIX,hexc('#d8c6a4'),0,1)
    for i in range(11): m.rod((-.5+i*.1,0,.018),(-.5+i*.1,0,.115),.007,FIX,hexc('#d8c6a4'),3)
    m.box((.04,.04,.16),(-.5,0,.08),FIX,hexc('#d8c6a4'),.006,1); m.ball(.018,(-.5,0,.175),GLOW,(1,.74,.42),u=6,v=4)
@model
def lights(m):        # 2.2 long swag of bulbs between two lamps, hung at z=0
    P=[Vector((-1.1+i*.1375,0,-.16*(1-((i-8)/8)**2))) for i in range(17)]
    for a,b in zip(P,P[1:]): m.rod(a,b,.003,FIX,DARK,3)
    for i,p in enumerate(P[1:-1]): m.ball(.0155,p-Vector((0,0,.02)),GLOW,[(1,.70,.34),(1,.42,.22),(1,.86,.6)][i%3],u=5,v=3)
@model
def ivy(m):           # trailing greenery for a shelf's front lip, hangs from z=0
    x=-.6
    while x<.6:
        l=.12+.22*abs(sin(x*5.1))*random.uniform(.6,1.2); z=0
        while z<l: m.ball(random.uniform(.034,.05),(x+random.uniform(-.03,.03),random.uniform(-.03,.0),-z),LEAF,tone(hexc('#4f8a4e'),random.uniform(.7,1.25)),(1.3,.7,1.1),4,2); z+=.075
        x+=.085
@model
def bracket(m):       # brass corner with a hanging lantern
    m.box((.10,.02,.34),(0,0,-.1),METAL,BRASS,.008,1); m.ring(.055,.008,(0,-.05,-.16),METAL,BRASS,Matrix.Rotation(pi/2,3,'Y'),12,4); m.rod((0,-.06,-.21),(0,-.06,-.25),.004,METAL,BRASS,3)
    m.lathe([(0,0),(.03,0),(.038,.09),(0,.09)],6,GLOW,(1,.66,.30),(0,-.06,-.35)); m.lathe([(.05,.09),(.012,.125),(0,.13)],6,METAL,BRASS,(0,-.06,-.35)); m.lathe([(0,-.012),(.036,-.012),(.036,.004)],6,METAL,BRASS,(0,-.06,-.35))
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
    ground=m.name not in('wheel','peanut','canroof','plate','shelf','balloon','boat','bridge','ivy','lights')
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

print('total',total)

# ---------- the land: heights, planting, and light baked by Cycles ----------
import numpy as np, os
SITE=OUT+'/' ; R=random.Random(33); WATER=-2.35
def h2(ix,iz): 
    n=math.sin(ix*127.1+iz*311.7)*43758.5453; return n-math.floor(n)
def vn(x,z):
    i,j=math.floor(x),math.floor(z); f,g=x-i,z-j; f=f*f*(3-2*f); g=g*g*(3-2*g)
    return (h2(i,j)*(1-f)+h2(i+1,j)*f)*(1-g)+(h2(i,j+1)*(1-f)+h2(i+1,j+1)*f)*g
def fbm(x,z,o=4): return sum(vn(x*2**k+k*7.3,z*2**k-k*3.1)/2**(k+1) for k in range(o))/(1-.5**o)
sm=lambda a,b,x:(lambda t:t*t*(3-2*t))(max(0,min(1,(x-a)/(b-a))))
def fallx(z): return -6.75+.28*sin(z*.9)+.16*sin(z*2.3)
CAB=[(7.55,-2.6,-.55),(-8.35,-8.6,.6),(7.5,-12.4,-.5),(7.0,-22.6,-.3),(-6.9,-23.5,.35)]
def raw(x,z):
    line=max(-1.98,min(9.2,-2.4+(1.85-z)*.5676)); ax=abs(x); nz=fbm(x*.55+9,z*.55)-.5
    side=sm(5.4,10.2+1.3*(fbm(z*.22+3,x*.01,2)-.5)*2,ax+nz*.7); h=line*(1-side)+(-3.3)*side
    h=h*(1-sm(-22,-34+3*nz,z) if False else 1-sm(22,34,-z+3*nz))+(-3.4)*sm(22,34,-z+3*nz)
    if z>1.7: h=min(h,-1.96-1.5*sm(2.6,8.2+2.2*(vn(x*.35,4)-.5),z))
    k=sm(5.35,5.9,ax) if z>-20.4 and z<1.9 else 1
    h+=nz*1.15*k*sm(5.4,7.5,ax if z>-20.4 else 9)
    if ax<5.35 and -20.4<z<1.6: h=min(h,line-1.3)
    return h
FLAT=[(x,z,raw(x,z)) for x,z,_ in CAB]
def height(x,z):
    h=raw(x,z)
    for cx,cz,ch in FLAT: w=1-sm(.45,1.15,math.hypot(x-cx,z-cz)); h=h*(1-w)+max(ch,-1.95)*w
    if z<4.6 and z>-17.6: d=(x-fallx(z))/.34; h-=.30*math.exp(-d*d)
    return h
def slope(x,z): e=.12; return math.hypot(height(x+e,z)-height(x-e,z),height(x,z+e)-height(x,z-e))/(2*e)
# island mesh, kind to the page: only what stands above the water
X0,X1,Z0,Z1=-12,12,-38,10; NX,NZ=80,160
P=[(X0+(X1-X0)*i/NX,Z0+(Z1-Z0)*j/NZ) for j in range(NZ+1) for i in range(NX+1)]; Hh=[height(*p) for p in P]
keep={}; vs=[]; tris=[]
def vid(k):
    if k not in keep: keep[k]=len(vs); vs.append((P[k][0],Hh[k],P[k][1]))
    return keep[k]
for j in range(NZ):
    for i in range(NX):
        a=j*(NX+1)+i; q=(a,a+1,a+NX+2,a+NX+1); cx,cz=P[a][0]+.15,P[a][1]+.15
        if max(Hh[k] for k in q)<WATER-.35 or(abs(cx)<5.0 and -20<cz<1.3): continue
        v=[vid(k) for k in q]; tris+=[(v[0],v[3],v[2]),(v[0],v[2],v[1])] if (i+j)%2 else [(v[0],v[3],v[1]),(v[1],v[3],v[2])]
print('island',len(vs),len(tris))
# planting
inst={k:[] for k in('pine','tree','dogwood','maple','farpine','rock','cabin','dock','bridge','lamp')}; taken=[]
def free(x,z,r):
    if any((x-a)**2+(z-b)**2<(r+c)**2 for a,b,c in taken): return False
    taken.append((x,z,r)); return True
for x,z,ry in CAB: taken.append((x,z,.75)); inst['cabin'].append([x,height(x,z)-.03,z,1.35,1.35,1.35,ry])
for x,z,ry in((-2.6,4.6,-pi/2),(9.0,-7.2,0)): inst['dock'].append([x,WATER+.12,z,1.15,1.15,1.15,ry]); taken.append((x,z,.5))
n=0
while n<9000:
    n+=1; x=R.uniform(-11,11); z=R.uniform(-36,8); h=height(x,z)
    if h<WATER+.16 or(abs(x)<5.95 and -21<z<2.3) or abs(x-fallx(z))<.42 and -18<z<5: continue
    s=slope(x,z); near=abs(x)<7 and -20<z<3; 
    if z>2 and abs(x)<4.6 and R.random()<.75: continue
    if s>2.6 or R.random()<.04:
        if R.random()<.5 and free(x,z,.18): k=R.uniform(.35,1.1); inst['rock'].append([x,h-.03,z,k,k*R.uniform(.7,1.2),k,R.uniform(0,6)])
        continue
    kind='pine' if fbm(x*.3+40,z*.3)>.56 or z<-22 and R.random()<.55 else R.choice(('tree','tree','tree','dogwood','maple'))
    k=R.uniform(.9,1.35) if near else R.uniform(1.2,2.1); k*=1 if kind=='pine' else 1.15
    if free(x,z,.24*k): inst[kind].append([x,h-.04,z,k,k*R.uniform(.9,1.2),k,R.uniform(0,6)])
for z in(1.2,-3,-6.5,-10.2,-14,-17.5):
    for s in(-1,1):
        x=s*5.95 if s>0 else -5.9; inst['lamp'].append([x,height(x,z)-.02,z,1.2,1.2,1.2,s*pi/2+pi])
# far shore: polar strip behind the island
CX,CZ=0,-10; TH=[-1.95+3.9*i/170 for i in range(171)]; RR=[52+3*(j/6) if j<7 else 55+(j-6)**1.30*1.62 for j in range(30)]
def farh(a,r):
    x,z=r*sin(a),-r*cos(a); shore=57+7*(fbm(a*4+20,1.5,3)-.5)*2; b=(r-shore)
    if b<0: return max(-3.5,-2.35+b*.35)
    g=sm(16,62,b); rid=1-abs(2*fbm(x*.022+5,z*.022+8,4)-1); h=-2.1+min(.5,b*.2)+g*(1.5+10*rid**2*(.55+.7*vn(a*2.2+4,2)))+fbm(x*.1,z*.1,3)*1.2*sm(4,14,b)
    dome=math.exp(-(((a+.50)/.115)**2+((r-112)/15)**2)); h=max(h,-2+14.5*min(1,dome*1.5)**.75) if dome>.05 else h    # Stone Mountain
    return h
fv=[]; ft=[]
for j,r in enumerate(RR):
    for a in TH: fv.append((CX+r*sin(a),farh(a,r),CZ-r*cos(a)))
for j in range(len(RR)-1):
    for i in range(len(TH)-1): a=j*len(TH)+i; ft+=[(a,a+1,a+len(TH)+1),(a,a+len(TH)+1,a+len(TH))]
print('far',len(fv),len(ft),'rmax',RR[-1])
# the skyline across the water: downtown, midtown, buckhead and smaller hubs
city=[]; hubs=[(-.13,64,1.0,42,6),(.22,66,.85,34,5),(.62,66,1.1,44,6.5),(-.86,66,.8,34,5),(1.12,66,.8,30,5),(-1.35,68,.8,24,5),(1.55,70,.7,16,5)]
for a0,r0,big,n,sp in hubs:
    ct=0
    for _ in range(n*30):
        if ct>=n: break
        u,v=R.gauss(0,1)*sp,abs(R.gauss(0,.7))*sp*.9; a=a0+u/r0; r=r0+v; x,z=CX+r*sin(a),CZ-r*cos(a); core=math.exp(-(u/sp)**2*.9-(v/sp)**2*.5); w=R.uniform(.8,1.5); h=(1.3+R.random()**1.4*10.5*core)*big+R.uniform(0,1)
        if any((x-c[0])**2+(z-c[2])**2<(w+c[3])**2*.42 for c in city): continue
        ct+=1; y=farh(a,r); ry=R.choice((0,.2,.5))-a; tint=R.random(); style=R.random(); city.append([x,y-.5,z,w,h+.5,w*R.uniform(.7,1),ry,tint])
        if h>5 and style<.75:
            q=h
            for k in range(R.choice((1,2,3))): w*=.72; hh=R.uniform(.35,1.1); city.append([x,y+q-.02,z,w,hh,w,ry,tint]); q+=hh
            if R.random()<.7: city.append([x,y+q,z,.07,R.uniform(1,2.4),.07,ry,2])
        elif h>3.4: city.append([x,y+h,z,w*.5,.25,w*.4,ry,3])
for _ in range(2300):   # forest and low roofs on the far bank
    a=R.uniform(-1.75,1.75); r=58+R.random()**1.5*52; y=farh(a,r); x,z=CX+r*sin(a),CZ-r*cos(a)
    if y<-2.1 or any((x-c[0])**2+(z-c[2])**2<(c[3]+.4)**2 for c in city): continue
    if R.random()<.16 and r<76: city.append([x,y-.2,z,R.uniform(.5,1),R.uniform(.5,1.1),.6,R.uniform(0,3),R.random()])
    else: k=R.uniform(.7,1.35); inst['farpine'].append([x,y-.1,z,k*1.1,k*1.25,k*1.1,R.uniform(0,6)])
a0,a1=(-6.6,-30.2),(-20.5,-66); dx,dz=a1[0]-a0[0],a1[1]-a0[1]; LB=math.hypot(dx,dz)
inst['bridge'].append([(a0[0]+a1[0])/2,-1.05,(a0[1]+a1[1])/2,LB/24,1.6,1.7,math.atan2(-dz,dx)]); print('bridge',LB,'end ground',farh(math.atan2(a1[0]-CX,-(a1[1]-CZ)),math.hypot(a1[0]-CX,a1[1]-CZ)))
print({k:len(v) for k,v in inst.items()},'towers',len(city))

# ---- Cycles light bake
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=int(os.environ.get('SPP','48')); sc.cycles.max_bounces=3
W=bpy.data.worlds.new('w'); sc.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.26,.22,.27,1); W.node_tree.nodes['Background'].inputs[1].default_value=.55
sl=bpy.data.lights.new('s','SUN'); sl.energy=2.6; sl.angle=.05; sl.color=(1,.52,.26); so=bpy.data.objects.new('s',sl); so.rotation_mode='QUATERNION'; so.rotation_quaternion=Vector((0,0,1)).rotation_difference(Vector((-17,-27,17)).normalized()); sc.collection.objects.link(so)
def mat_(name,col,em=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=1
    if em: b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=em
    return m
MG=mat_('leaf',(.05,.12,.07)); ML=mat_('lamp',(1,.6,.28),14); MW=mat_('wood',(.25,.12,.06)); meshes={}
B3=lambda x,y,z:(x,-z,y)
def mesh_of(name):
    if name in meshes: return meshes[name]
    m=next(q for q in A if q.name==name); me=bpy.data.meshes.new(name); m.bm.to_mesh(me); me.materials.append(MG if name in('pine','tree','dogwood','maple','rock','farpine') else MW); me.materials.append(ML)
    ks=me.attributes['kind'].data
    for p in me.polygons: p.material_index=1 if ks[p.index].value in(GLOW,WIN) else 0
    meshes[name]=me; return me
def put(name,l):
    o=bpy.data.objects.new(name,mesh_of(name)); o.location=B3(*l[:3]); o.scale=(l[3],l[5],l[4]); o.rotation_euler=(0,0,l[6]); sc.collection.objects.link(o)
for k in('pine','tree','dogwood','maple','rock','cabin','dock'):
    for l in inst[k]: put(k,l)
for l in inst['lamp']: 
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.06,segments=8,ring_count=6,location=B3(l[0],l[1]+.5,l[2])); bpy.context.object.data.materials.append(ML)
for s in range(6):    # the shelves, for their shade and the glow they spill
    bpy.ops.mesh.primitive_cube_add(size=1,location=B3(0,s*2.1-.75,-s*3.7)); o=bpy.context.object; o.scale=(11.1,3.8,1.9); o.data.materials.append(MW)
    for sd in(-1,1): bpy.ops.mesh.primitive_plane_add(size=1,location=B3(sd*5.3,s*2.1+.9,-s*3.7)); o=bpy.context.object; o.rotation_euler=(0,sd*pi/2,0); o.scale=(1.0,3.0,1); o.data.materials.append(mat_('spill',(1,.52,.22),.9))
def land(name,vs,tris,uv,colf,size):
    me=bpy.data.meshes.new(name); me.from_pydata([B3(*v) for v in vs],[],tris); me.update()
    for p in me.polygons: p.use_smooth=True
    U=me.uv_layers.new(name='uv')
    for l in me.loops: U.data[l.index].uv=uv[l.vertex_index]
    img=bpy.data.images.new(name,*size,float_buffer=True); alb=colf(size); im2=bpy.data.images.new(name+'a',*size,float_buffer=True); im2.colorspace_settings.name='Non-Color'; im2.pixels.foreach_set(np.concatenate([alb,np.ones((*alb.shape[:2],1),np.float32)],2).ravel())
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; t=nt.nodes.new('ShaderNodeTexImage'); t.image=im2; nt.links.new(t.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color']); nt.nodes['Principled BSDF'].inputs['Roughness'].default_value=1; nt.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=0
    b=nt.nodes.new('ShaderNodeTexImage'); b.image=img; nt.nodes.active=b; me.materials.append(m); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT','INDIRECT','COLOR'},margin=8)
    px=np.empty(size[0]*size[1]*4,np.float32); img.pixels.foreach_get(px); px=px.reshape(size[1],size[0],4)[...,:3]; print(name,'light mean',px.mean((0,1)),'p99',np.percentile(px,99)); return px
def noise2(X,Z,o=5):
    r=np.zeros_like(X)
    for k in range(o):
        x=X*2**k+k*7.3; z=Z*2**k-k*3.1; i,j=np.floor(x),np.floor(z); f,g=x-i,z-j; f=f*f*(3-2*f); g=g*g*(3-2*g); hh=lambda a,b:(lambda n:n-np.floor(n))(np.sin(a*127.1+b*311.7)*43758.5453)
        r+=((hh(i,j)*(1-f)+hh(i+1,j)*f)*(1-g)+(hh(i,j+1)*(1-f)+hh(i+1,j+1)*f)*g)/2**(k+1)
    return r/(1-.5**o)
S=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1)); C=lambda *c:np.array(c,np.float32)
mixc=lambda a,b,t:a*(1-t[...,None])+b*t[...,None]
G=np.array(Hh,np.float32).reshape(NZ+1,NX+1)
def isl(size):
    w,h=size; u,v=np.meshgrid((np.arange(w)+.5)/w,(np.arange(h)+.5)/h); X=X0+u*(X1-X0); Z=Z0+v*(Z1-Z0); gx,gz=u*NX,v*NZ; i,j=np.minimum(gx.astype(int),NX-1),np.minimum(gz.astype(int),NZ-1); f,g=gx-i,gz-j
    Hm=(G[j,i]*(1-f)+G[j,i+1]*f)*(1-g)+(G[j+1,i]*(1-f)+G[j+1,i+1]*f)*g; dz,dx_=np.gradient(Hm,(Z1-Z0)/h,(X1-X0)/w); sl_=np.hypot(dx_,dz); n1=noise2(X*1.6,Z*1.6); n2=noise2(X*9,Z*9,4); n3=noise2(X*40,Z*40,2)
    c=mixc(C(.075,.15,.055),C(.20,.24,.075),S(.35,.7,n1)); c=mixc(c,C(.16,.10,.055),S(.55,.75,n2)*.7); strata=.5+.5*np.sin(Hm*9+n1*7); rock_=mixc(C(.20,.17,.15),C(.36,.29,.23),strata*.6+n2*.4); c=mixc(c,rock_,S(1.75,2.5,sl_+n2*.9-.3))
    c=mixc(c,C(.46,.37,.25),S(WATER+.38,WATER+.10,Hm+(n2-.5)*.3)); fx=-6.75+.28*np.sin(Z*.9)+.16*np.sin(Z*2.3); c=mixc(c,C(.10,.095,.09)+n2[...,None]*.12,S(.55,.22,abs(X-fx)+(n2-.5)*.2)*(Z>-18)*(Z<5))
    path=np.minimum(abs(X-6.05-.14*np.sin(Z*1.3)),abs(X+5.95)*3); c=mixc(c,C(.42,.33,.23)*(.75+.5*n3[...,None]),S(.22,.13,path+(n2-.5)*.08)*(Z<2)*(Z>-21))
    for x,z,_ in CAB: c=mixc(c,C(.42,.33,.23),S(.85,.5,np.hypot(X-x,Z-z)+(n2-.5)*.5)*.8)
    return (c*(.72+.56*n3[...,None])).astype(np.float32)
def fr(size):
    w,h=size; u,v=np.meshgrid((np.arange(w)+.5)/w,(np.arange(h)+.5)/h); a=TH[0]+u*(TH[-1]-TH[0]); r=np.interp(v*(len(RR)-1),range(len(RR)),RR); X,Z=r*np.sin(a),-r*np.cos(a); n1=noise2(X*.16,Z*.16); n2=noise2(X*.9,Z*.9,4); c=mixc(C(.05,.11,.055),C(.13,.16,.06),S(.35,.65,n1)); c*=(.55+.9*n2)[...,None]; d=np.exp(-(((a+.50)/.10)**2+((r-112)/14)**2)); c=mixc(c,C(.34,.29,.26)*(.75+.5*n2[...,None]),S(.32,.5,d)); return mixc(c,C(.4,.32,.22),S(3.2,1.0,abs(r-57.5)+n2*2)*.6).astype(np.float32)
def enc(px,name,q):
    e=np.sqrt(np.clip(px/2,0,1)); from PIL import Image; Image.fromarray((e[::-1]*255+.5).astype(np.uint8)).save(SITE+name,quality=q); print(name,os.path.getsize(SITE+name))
q16=lambda v,s:base64.b64encode(np.round(np.array(v,np.float32).ravel()/s*32767).astype('<i2').tobytes()).decode()
iu=[((x-X0)/(X1-X0),(z-Z0)/(Z1-Z0)) for x,_,z in vs]; fu=[(i/(len(TH)-1),j/(len(RR)-1)) for j in range(len(RR)) for i in range(len(TH))]
enc(land('island',vs,tris,iu,isl,(1024,2048)),'land.jpg',86); enc(land('far',fv,ft,fu,fr,(2048,512)),'far.jpg',84)
fall=[[fallx(z),height(fallx(z),z)+.10,z] for z in np.linspace(-17.2,4.4,90)]
r3=lambda L:[[round(float(x),3) for x in l] for l in L]
res['_']={'island':{'p':q16(vs,48),'s':48,'uv':q16(iu,1),'i':base64.b64encode(np.array(tris,'<u2').tobytes()).decode()},'far':{'p':q16(fv,260),'s':260,'uv':q16(fu,1),'i':base64.b64encode(np.array(ft,'<u2').tobytes()).decode()},'inst':{('oak' if k=='tree' else k):r3(v) for k,v in inst.items()},'city':r3(city),'fall':r3(fall),'hubs':[h[:3] for h in hubs],'bridge':[*a0,*a1]}
json.dump(res,open(SITE+'setting.json','w'),separators=(',',':')); print('setting.json',os.path.getsize(SITE+'setting.json'))
