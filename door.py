# The opening film: a dark pantry's doors open and the groceries wake up as a city. Usage: door.py START END [scale%] [samples]
import bpy, math, sys, random, json, os
from math import sin, cos, pi, tau, exp
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont
A=[a for a in sys.argv[1:]]; F0,F1=int(A[0]),int(A[1]); SC=int(A[2]) if len(A)>2 else 100; SPP=int(A[3]) if len(A)>3 else 14; STEPF=int(A[4]) if len(A)>4 else 1
HERE='/root/city'; OUT=HERE+'/door/frames'; os.makedirs(OUT,exist_ok=True); os.makedirs(HERE+'/film/tex',exist_ok=True)
FPS=24; N=180   # 7.5 s
bpy.ops.wm.open_mainfile(filepath=HERE+'/pantry-city.blend')
SRC={o.name:o.data for o in bpy.data.objects}
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
S=bpy.context.scene; C=S.collection
cl=lambda x,a=0,b=1:max(a,min(b,x)); sm=lambda x:cl(x)**2*(3-2*cl(x)); ramp=lambda t,a,b:sm((t-a)/(b-a)); mix=lambda a,b,k:a+(b-a)*k
lin=lambda h:tuple((int(h[i:i+2],16)/255)**2.2 for i in(1,3,5))
# ---- materials
def mat(name,col=(.8,.8,.8),rough=.4,metal=0,emit=None,power=0,coat=0,alpha=None):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; b.inputs['Coat Weight'].default_value=coat
    if emit: b.inputs['Emission Color'].default_value=(*emit,1); b.inputs['Emission Strength'].default_value=power
    return m
def thin(name,tint=(.85,.97,1),lo=.03,hi=.75):   # thin glass: clear head on, shiny at the edges
    m=bpy.data.materials.new(name); m.use_nodes=True; t=m.node_tree; t.nodes.clear(); o=t.nodes.new('ShaderNodeOutputMaterial'); mx=t.nodes.new('ShaderNodeMixShader'); tr=t.nodes.new('ShaderNodeBsdfTransparent'); gl=t.nodes.new('ShaderNodeBsdfGlossy'); lw=t.nodes.new('ShaderNodeLayerWeight'); mr=t.nodes.new('ShaderNodeMapRange')
    tr.inputs[0].default_value=(*tint,1); gl.inputs['Roughness'].default_value=.03; lw.inputs[0].default_value=.35; mr.inputs['To Min'].default_value=lo; mr.inputs['To Max'].default_value=hi
    t.links.new(lw.outputs['Facing'],mr.inputs['Value']); t.links.new(mr.outputs[0],mx.inputs[0]); t.links.new(tr.outputs[0],mx.inputs[1]); t.links.new(gl.outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0]); return m
GLASS=thin('glass'); JARG=thin('jarglass',(.93,.98,.98),.02,.6)
def label(text,c1,c2,asp,font):
    p=f'{HERE}/film/tex/{abs(hash((text,asp)))%10**8}b.png'; H=768; W=int(H*asp); im=Image.new('RGB',(W,H),c2); d=ImageDraw.Draw(im); d.rectangle((0,0,W,90),fill=c1); d.rectangle((0,H-90,W,H),fill=c1)
    L=text.split('|'); fs=600
    while fs>60:
        f=ImageFont.truetype(f'{HERE}/film/fonts/{font}.ttf',fs)
        if max(d.textlength(l,font=f) for l in L)<W*(.62 if asp>1.5 else .86) and fs*len(L)<540: break
        fs-=12
    ink='#16363a' if sum(int(c2[i:i+2],16) for i in(1,3,5))>330 else '#fff4e0'
    for i,l in enumerate(L): d.text((W/2,H/2+(i-(len(L)-1)/2)*fs),l,font=f,fill=ink,anchor='mm')
    im.save(p); return p
def labelmat(p):
    m=mat('lab',rough=.45); t=m.node_tree; i=t.nodes.new('ShaderNodeTexImage'); i.image=bpy.data.images.load(p); i.extension='REPEAT'; b=t.nodes['Principled BSDF']; t.links.new(i.outputs[0],b.inputs['Base Color']); t.links.new(i.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=.10; return m
STEEL=mat('steel',(.62,.64,.66),.22,1); BRASS=mat('brass',(.72,.46,.2),.25,1)
# Each building carries its own colour and, in alpha, how awake it is: 0 is plain groceries, 1 is lit up. One set of materials serves them all.
def awake(name,body,emit,power,rough=.4,vary=False):
    m=bpy.data.materials.new(name); m.use_nodes=True; t=m.node_tree; N=t.nodes; L=t.links.new; b=N['Principled BSDF']; b.inputs['Roughness'].default_value=rough; oi=N.new('ShaderNodeObjectInfo'); mu=N.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=power
    mx=N.new('ShaderNodeMix'); mx.data_type='RGBA'; L(oi.outputs['Alpha'],mx.inputs['Factor']); L(oi.outputs['Color'],mx.inputs['A']); mx.inputs['B'].default_value=(*body,1); L(mx.outputs['Result'],b.inputs['Base Color']); b.inputs['Emission Color'].default_value=(*emit,1); src=oi.outputs['Alpha']
    if vary:
        a=N.new('ShaderNodeAttribute'); a.attribute_name='col'; sp=N.new('ShaderNodeSeparateColor'); L(a.outputs['Color'],sp.inputs[0]); gt=N.new('ShaderNodeMath'); gt.operation='GREATER_THAN'; gt.inputs[1].default_value=.14; L(sp.outputs[0],gt.inputs[0])
        r=N.new('ShaderNodeMath'); r.operation='MULTIPLY_ADD'; L(sp.outputs[2],r.inputs[0]); r.inputs[1].default_value=.9; r.inputs[2].default_value=.5; k=N.new('ShaderNodeMath'); k.operation='MULTIPLY'; L(gt.outputs[0],k.inputs[0]); L(r.outputs[0],k.inputs[1]); k2=N.new('ShaderNodeMath'); k2.operation='MULTIPLY'; L(k.outputs[0],k2.inputs[0]); L(src,k2.inputs[1]); src=k2.outputs[0]
        cm=N.new('ShaderNodeMix'); cm.data_type='RGBA'; L(sp.outputs[1],cm.inputs['Factor']); cm.inputs['A'].default_value=(1,.42,.12,1); cm.inputs['B'].default_value=(1,.66,.32,1); L(cm.outputs['Result'],b.inputs['Emission Color'])
    L(src,mu.inputs[0]); L(mu.outputs[0],b.inputs['Emission Strength']); return m
WIN=awake('win',(.10,.06,.03),(1,.55,.2),8,.25,True); BEAC=awake('beac',(1,.2,.05),(1,.2,.04),11); GLOWM=awake('glow',(1,.7,.35),(1,.62,.28),6); BODY=awake('body',(0,0,0),(1,1,1),0)
for l in list(BODY.node_tree.links):
    if l.to_socket.name=='Base Color': BODY.node_tree.links.remove(l)
BODY.node_tree.links.new([n for n in BODY.node_tree.nodes if n.type=='OBJECT_INFO'][0].outputs['Color'],BODY.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
LAMPG=mat('lampg',(1,.7,.35),.4,0,(1,.62,.28),9)
def fixmat():      # keeps each face's own colour
    m=mat('fix',rough=.5); t=m.node_tree; a=t.nodes.new('ShaderNodeAttribute'); a.attribute_name='col'; g=t.nodes.new('ShaderNodeGamma'); g.inputs[1].default_value=2.0; t.links.new(a.outputs['Color'],g.inputs[0]); t.links.new(g.outputs[0],t.nodes['Principled BSDF'].inputs['Base Color']); return m
FIXM=fixmat(); CACHE={}; LABS={}
def split(kind):   # the groceries, and apart from them the mast and beacon that make them a tower
    if kind in CACHE: return CACHE[kind]
    import bmesh; me=SRC[kind]; top=max(v.co.z for v in me.vertices); out=[]
    for mast in(False,True):
        bm=bmesh.new(); bm.from_mesh(me); k=bm.faces.layers.int['kind']; bad=[f for f in bm.faces if ((f[k]==7 or (f[k]==4 and f.calc_center_median().z>top-.37)) and kind not in('can','tin','canroof'))!=mast]; bmesh.ops.delete(bm,geom=bad,context='FACES')
        z=min((v.co.z for v in bm.verts),default=0) if mast else 0
        for v in bm.verts: v.co.z-=z
        q=bpy.data.meshes.new(kind+('m' if mast else '')); bm.to_mesh(q); bm.free(); q.materials.clear(); a=q.attributes['kind'].data if len(q.polygons) else []; q.polygons.foreach_set('material_index',[a[i].value for i in range(len(q.polygons))]); q.set_sharp_from_angle(angle=.66); out.append((q,z))
    CACHE[kind]=out; return out
def fresh(me,slots):
    q=me.copy(); q.materials.clear(); [q.materials.append(m) for m in slots]; a=q.attributes['kind'].data; q.polygons.foreach_set('material_index',[a[i].value for i in range(len(q.polygons))]); return q
def labm(text,c1,c2,asp,font):
    k=(text,c1,c2,asp)
    if k not in LABS: LABS[k]=labelmat(label(text,c1,c2,asp,font))
    return LABS[k]
ALTS={}; FILL={}
def slotsfor(c1,c2,lab):
    if c2 not in ALTS: ALTS[c2]=mat('a',lin(c2),.42,coat=.3)
    if c1 not in FILL: FILL[c1]=mat('f',lin(c1),.35,0,lin(c1),.25)
    return [BODY,lab or ALTS[c2],WIN,FIXM,STEEL,ALTS[c2],JARG,BEAC,FILL[c1],FIXM,GLOWM]
def lathe(name,prof,m,seg=64,rib=None):
    v=[];f=[]
    for r,z in prof:
        for i in range(seg):
            a=i/seg*tau; q=r*(rib(a,z) if rib else 1); v.append((q*cos(a),q*sin(a),z))
    for j in range(len(prof)-1):
        for i in range(seg): f.append((j*seg+i,j*seg+(i+1)%seg,(j+1)*seg+(i+1)%seg,(j+1)*seg+i))
    me=bpy.data.meshes.new(name); me.from_pydata(v,[],f); me.materials.append(m)
    for p in me.polygons: p.use_smooth=True
    me.set_sharp_from_angle(angle=.7); o=bpy.data.objects.new(name,me); C.objects.link(o); return o
def cube(name,size,at,m,bev=.05,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=at,rotation=rot); o=bpy.context.object; o.scale=size; bpy.ops.object.transform_apply(location=False,rotation=False); b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=4; o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth=True
    o.data.set_sharp_from_angle(angle=.6); return o

def leaf(sx):      # one tall panelled door, hinged at its outer edge
    w=2.93; h=12.5; objs=[]
    e=bpy.data.objects.new('hinge',None); C.objects.link(e); e.location=(sx*2.95,-.2,0)
    def put(size,at,m,b=.03): o=cube('d',size,(-sx*at[0],at[1],at[2]),m,b); o.parent=e; return o
    put((w,.10,h),(w/2,.04,h/2),PAINTD,.01)
    for x,ww in((.21,.42),(w-.21,.42)): put((ww,.20,h),(x,0,h/2),PAINT)
    for z,hh in((.45,.9),(4.6,.5),(8.7,.5),(h-.3,.6)): put((w-.8,.196,hh),(w/2,0,z),PAINT)
    for z,hh in((2.6,3.0),(6.65,3.1),(10.4,2.45)): put((w-1.24,.12,hh),(w/2,-.02,z),PAINT,.07)
    k=lathe('knob',[(0,.34),(.10,.335),(.155,.27),(.14,.2),(.06,.15),(.055,.05),(.13,.03),(.14,0)],BRASS,32); k.rotation_euler=(pi/2,0,0); k.location=(-sx*(w-.24),-.1,6.2); k.parent=e
    for z in(1.4,6.4,11.2): q=lathe('pin',[(0,-.28),(.055,-.28),(.055,.28),(0,.28)],BRASS,16); q.location=(0,-.12,z); q.parent=e
    return e
PAINT=mat('paint',lin('#1d5450'),.32,coat=.35); PAINTD=mat('paintd',lin('#143d3b'),.4); WALL=mat('wall',lin('#33474f'),.85); TRIM=mat('trim',lin('#235e59'),.35,coat=.3)
def woodmat(name,a,b,sc,rough=.35,coat=.3):
    m=mat(name,(.1,.05,.02),rough,coat=coat); t=m.node_tree; nz=t.nodes.new('ShaderNodeTexNoise'); mp=t.nodes.new('ShaderNodeMapping'); tc=t.nodes.new('ShaderNodeTexCoord'); cr=t.nodes.new('ShaderNodeValToRGB'); mp.inputs['Scale'].default_value=sc; nz.inputs['Detail'].default_value=6; nz.inputs['Scale'].default_value=2; e=cr.color_ramp.elements; e[0].color=(*a,1); e[1].color=(*b,1); e[0].position=.32; e[1].position=.7
    L=t.links.new; L(tc.outputs['Object'],mp.inputs[0]); L(mp.outputs[0],nz.inputs['Vector']); L(nz.outputs[0],cr.inputs[0]); L(cr.outputs[0],t.nodes['Principled BSDF'].inputs['Base Color']); return m
FLOOR=woodmat('floor',(.05,.02,.01),(.17,.075,.032),(4,.35,1),.28,.4); PLANK=woodmat('plank',(.13,.05,.018),(.34,.16,.06),(.4,5,5),.4,.2); BACK=woodmat('back',(.05,.018,.008),(.14,.06,.024),(5,5,.4),.6,.1)
# ---- the room
HW,HT=2.95,12.55
for x in(-1,1): cube('wall',(9,.6,26),(x*(HW+4.5),.42,13),WALL,.01); cube('jamb',(.62,.34,HT+.3),(x*(HW+.31),-.06,(HT+.3)/2),TRIM,.05); cube('jin',(.1,1.2,HT),(x*(HW+.05),.62,HT/2),PLANK,.01)
cube('wall',(2*HW+.2,.6,12),(0,.42,HT+6),WALL,.01); cube('head',(2*HW+1.5,.36,1.5),(0,-.07,HT+.75),TRIM,.05); cube('cap',(2*HW+2.0,.62,.22),(0,-.12,HT+1.6),TRIM,.05)
for s in(-1,1):
    cube('rail',(9,.12,.22),(s*(HW+5.15),.07,4.3),TRIM,.04); cube('base',(9,.14,.7),(s*(HW+5.15),.06,.35),TRIM,.04)
    for k in range(5): cube('bat',(.16,.07,3.6),(s*(HW+1.25+k*1.05),.09,2.5),TRIM,.02)
for k in range(26): cube('board',(1.02,30,.2),((k-12.5)*1.04,-9,-.1),FLOOR,.02)
c=bpy.data.curves.new('t','FONT'); c.body='PANTRY'; c.size=.92; c.extrude=.05; c.bevel_depth=.014; c.align_x='CENTER'; c.align_y='CENTER'; c.space_character=1.12; c.font=bpy.data.fonts.load(HERE+'/film/fonts/AlfaSlabOne-Regular.ttf'); o=bpy.data.objects.new('t',c); C.objects.link(o); c.materials.append(mat('gold',(.95,.66,.30),.35,.55,(1,.62,.28),.16)); o.location=(0,-.31,HT+.75); o.rotation_euler=(pi/2,0,0)
doors=[leaf(-1),leaf(1)]
# ---- shelves. the middle one runs back a long way: that is the avenue
SZH=[.22,2.85,5.35,8.35,10.55]; DEEP=15.5
for i,z in enumerate(SZH):
    d=DEEP if i==2 else 3.0; cube('shelf',(2*HW,d,.16),(0,.12+d/2,z-.08),PLANK,.03)
    if i!=2: zt=SZH[i+1]-.16 if i<4 else HT; cube('bk',(2*HW,.1,zt-z),(0,3.05,(z+zt)/2),BACK,.01)
cube('ceil',(2*HW,DEEP,.1),(0,DEEP/2+3.0,8.24),mat('night',(.006,.02,.034),.9),.01)
STAR=mat('star',(1,.8,.5),.4,0,(1,.74,.42),7); import bmesh; star_me=bpy.data.meshes.new('star'); bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=2,radius=.022); bm.to_mesh(star_me); bm.free(); star_me.materials.append(STAR); STARS=[]
for i in range(9):          # strings of bulbs from side to side, under the painted night
    for j in range(15): u=j/14*2-1; STARS.append((u*2.75,1.6+i*1.6,7.62-.42*(1-u*u)+.02*(i%2),i))
cube('top',(2*HW,3,.1),(0,1.6,HT+.02),BACK,.01)
for x in(-1,1): cube('side',(.1,DEEP,3.1),(x*(HW+.05),DEEP/2+1,6.8),BACK,.01); cube('side',(.1,2.4,HT),(x*(HW+.06),1.9,HT/2),BACK,.01)
# the light at the end of the avenue
bpy.ops.mesh.primitive_plane_add(size=1,location=(0,DEEP+.05,6.8),rotation=(pi/2,0,0)); sun=bpy.context.object; sun.scale=(2*HW,3.2,1); sm_=bpy.data.materials.new('sun'); sm_.use_nodes=True; t=sm_.node_tree; t.nodes.clear(); o=t.nodes.new('ShaderNodeOutputMaterial'); SUNE=t.nodes.new('ShaderNodeEmission'); tc=t.nodes.new('ShaderNodeTexCoord'); gr=t.nodes.new('ShaderNodeTexGradient'); gr.gradient_type='SPHERICAL'; mp=t.nodes.new('ShaderNodeMapping'); mp.inputs['Location'].default_value=(0,.55,0); mp.inputs['Scale'].default_value=(1.5,1.5,1); cr=t.nodes.new('ShaderNodeValToRGB'); e=cr.color_ramp.elements; e[0].color=(.55,.11,.05,1); e[1].color=(1,.80,.50,1); x=e.new(.45); x.color=(1,.36,.10,1); L=t.links.new; L(tc.outputs['Object'],mp.inputs[0]); L(mp.outputs[0],gr.inputs[0]); L(gr.outputs[1],cr.inputs[0]); L(cr.outputs[0],SUNE.inputs[0]); L(SUNE.outputs[0],o.inputs[0]); sun.data.materials.append(sm_)
# ---- groceries
random.seed(11)
KIT=[('can','#d13a22','#fbeed8','Tomatoes',4),('box','#f2b32a','#c5321f','Corn|flakes',1),('jar','#ff8a3d','#fff0d8','Peach|preserves',3.3),('canister','#efe6cf','#2b6a5a','Rice',3),('slim','#1f5a78','#f7d870','Spaghetti',1),('bottle','#5a2a1a','#d9372a','Soy',2.1),('can','#1f5b55','#f6dc8c','Chickpeas',4),('sack','#f3e8d3','#c93a2b','Flour',1.07),('shaker','#e0451f','#ffd64f','Chili',2.2),('carton','#4f8a4a','#f8edd0','Broth',1),('bear','#f2a01e','#fdf0c8','Honey',1.25),('tub','#b9702e','#d9482f','Peanut|butter',3.6),
('jar','#7d2a3c','#f7e3c4','Beets',3.3),('box','#2f7f86','#fbeed8','Crackers',1),('can','#23628a','#fbe9c4','Tuna',4),('bottle','#6f7d2a','#f6eccb','Olive|oil',2.1),('shaker','#5f8a3c','#f4ead0','Oregano',2.2),('canister','#f3dcae','#8a3f1f','Oats',3),('slim','#c93a2b','#fbeed8','Linguine',1),('sack','#e9d3a6','#23628a','Sugar',1.07),('carton','#d9782f','#fff0d8','Stock',1),('jar','#caa23a','#fff4dc','Mustard',3.3),('shaker','#eba21a','#7a2b1c','Turmeric',2.2),('box','#c43f6a','#fff0d8','Muesli',1)]
WD={'can':1.05,'box':1.22,'jar':1.18,'canister':1.33,'slim':.9,'bottle':1.0,'sack':1.15,'shaker':.7,'carton':.94,'bear':1.02,'tub':1.2}
TOWN=[]   # [object, mast, base scale, wake time, x, y]
def grocer(n,x,y,z,s,wake,ry=0,stack=None):
    k,c1,c2,txt,asp=KIT[n%len(KIT)]; lab=labm(txt,c1,c2,asp,['AlfaSlabOne-Regular','LilitaOne-Regular','Chango-Regular'][n%3]); sl=slotsfor(c1,c2,lab); col=(*lin(c1),0); rows=[]
    if k=='can':
        for i in range(stack or 2): rows.append((split('can')[0][0],i*.65*s))
        m=(split('canroof')[0][0],(stack or 2)*.65*s-.02)
    else: rows.append((split(k)[0][0],0)); q,h=split(k)[1]; m=(q,h*s)
    key=(k,c1,c2); hub=bpy.data.objects.new('hub',None); C.objects.link(hub); hub.location=(x,y,z); hub.rotation_euler=(0,0,ry); parts=[]
    for i,(me,h) in enumerate([*rows,m]): o=bpy.data.objects.new(k,CACHE.setdefault((key,me.name),fresh(me,sl))); C.objects.link(o); o.parent=hub; o.location=(0,0,h); o.scale=(s,s,s); o.color=col; o.rotation_euler=(0,0,i*.2 if k=='can' else 0); parts.append(o)
    TOWN.append((hub,parts,s,wake)); return WD[k]*s
def row(z,y,ns,s,wake,room,stk=2):   # fills a shelf from side to side
    tot=sum(WD[KIT[n%24][0]]*s for n in ns); gap=(2*HW-.3-tot)/(len(ns)); x=-HW+.15+gap/2
    for n in ns: w=WD[KIT[n%24][0]]*s; q=x+w/2; grocer(n,q,y+random.uniform(-.06,.06),z,s*room.get(KIT[n%24][0],1),wake+abs(q)*.03+random.uniform(0,.22),random.uniform(-.14,.14),stk); x+=w+gap
FIT={'slim':.83,'bottle':.87}; LOWFIT={'slim':.68,'bottle':.72,'canister':.86,'box':.84,'carton':.9,'sack':.95}
W0=3.05
row(SZH[0],1.35,[0,10,11,8,2],.98,W0,FIT,2); row(SZH[0],2.45,[3,1,17,5,9],.98,W0+.05,FIT,3)
row(SZH[4],1.35,[22,6,20,12,16,14],1.0,W0+.12,LOWFIT,2); row(SZH[4],2.45,[13,3,23,17,9],1.0,W0+.18,LOWFIT,2)
row(SZH[1],1.35,[2,14,7,16,21,8],.94,W0+.52,LOWFIT,2); row(SZH[1],2.45,[4,13,15,18,3],.96,W0+.58,LOWFIT,3)
row(SZH[3],1.35,[21,19,8,0,10],1.0,W0+.66,LOWFIT,1); row(SZH[3],2.45,[1,18,5,20,13],.88,W0+.72,LOWFIT,2)
AV=[(3,15),(0,7),(1,19),(12,2),(4,20),(6,17),(23,9),(18,13),(5,1)]
for j,(a,b) in enumerate(AV):
    y=1.35+j*1.55; w=4.05+j*.22
    grocer(a,-1.42,y,SZH[2],.98,w,.5*pi*0+random.uniform(-.1,.1),3); grocer(b,1.42,y+.2,SZH[2],.98,w+.09,random.uniform(-.1,.1),3)
    if j%2==0: grocer(a+7,-2.5,y+.75,SZH[2],.95,w+.05,0,3); grocer(b+5,2.5,y+.8,SZH[2],.95,w+.12,0,3)
# street furniture that pops up out of the shelf
POPS=[]; LAMPM=SRC['lamp'].copy(); LAMPM.materials.clear(); [LAMPM.materials.append(FIXM) for _ in range(10)]; LAMPM.materials.append(LAMPG); k_=LAMPM.attributes['kind'].data; LAMPM.polygons.foreach_set('material_index',[min(10,k_[i].value) for i in range(len(LAMPM.polygons))])
def prop(me,x,y,z,s,w,rz=0): o=bpy.data.objects.new('pop',me); C.objects.link(o); o.location=(x,y,z); o.rotation_euler=(0,0,rz); POPS.append((o,s,w)); return o
TREE=SRC['tree'].copy(); TREE.materials.clear(); [TREE.materials.append(FIXM) for _ in range(11)]
for i,z in enumerate(SZH):
    w=W0+(0,.52,.95,.66,.12)[i]
    if i!=2:
        for k in range(6): x=-2.5+k; prop(LAMPM,x,.32,z,1.5,w+.08*abs(k-2.5)); (k%2==0) and prop(TREE,x+.5,.36,z,.9,w+.1+.08*abs(k-2))
    else:
        for k in range(13): y=.45+k*1.1; ww=w+k*.17; prop(LAMPM,-.72,y,z,1.55,ww); prop(LAMPM,.72,y,z,1.55,ww+.04)
for x,y,z,i in STARS: prop(star_me,x,y,z,1.5,W0+1.15+i*.14+abs(x)*.05)
# a street rolls out down the middle, slab by slab
ROAD=[]; ASPH=mat('asph',(.018,.022,.026),.38,coat=.2); DASH=mat('dash',(.9,.62,.25),.5,0,(1,.6,.2),.8); KERB=mat('kerb',(.42,.36,.29),.7)
for k in range(29):
    y=.38+k*.54; w=W0+.9+k*.06
    for size,at,m in(((1.0,.53,.012),(0,y,.006),ASPH),((.07,.53,.035),(-.55,y,.017),KERB),((.07,.53,.035),(.55,y,.017),KERB),((.028,.26,.004),(0,y,.015),DASH)): o=cube('road',size,(at[0],at[1],SZH[2]+at[2]),m,.004); ROAD.append((o,w))
CARS=[]; paints=['#d9482f','#e7a13a','#2f7f86','#fbeed8','#c43f6a','#23628a']
def carmesh(kind,c): me=SRC[kind].copy(); me.materials.clear(); b=mat('cp',lin(c),.25,coat=.6); tl=LAMPG; [me.materials.append(b) for _ in range(3)]; [me.materials.append(FIXM) for _ in range(7)]; me.materials.append(tl); k=me.attributes['kind'].data; me.polygons.foreach_set('material_index',[k[i].value for i in range(len(me.polygons))]); return me
for i in range(8):
    o=bpy.data.objects.new('car',carmesh('truck' if i==5 else 'car',paints[i%6])); C.objects.link(o); CARS.append(('av',o,.21 if i%2 else -.21,1 if i%2==0 else -1,i))
for i in(0,1,3,4):
    for q in range(2): o=bpy.data.objects.new('car',carmesh('car',paints[(i+q*3)%6])); C.objects.link(o); CARS.append((i,o,.62+q*.24,1 if q else -1,q))
# ---- light
w=S.world or bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.018,.045,.075,1); w.node_tree.nodes['Background'].inputs[1].default_value=.75
def area(at,to,size,col,p,sy=None):
    l=bpy.data.lights.new('a','AREA'); l.size=size; l.color=col; l.energy=p
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('a',l); C.objects.link(o); o.location=at; o.rotation_euler=(Vector(to)-Vector(at)).to_track_quat('-Z','Y').to_euler(); o.visible_camera=False; return o
area((-9,-9,14),(0,0,6),2.2,(.42,.66,1),1500); area((8,-7,9),(1,0,4),4,(.30,.5,.85),160)
SH=[]
for i,z in enumerate(SZH):
    zt=(SZH[i+1]-.2) if i<4 else HT-.08; SH.append(area((0,.28,zt),(0,1.6,z),5.4,(1,.66,.36),1,.25))
AVL=[area((0,y,8.1),(0,y,5),1.6,(1,.60,.30),1) for y in(4,8,12)]
leak=area((0,-.42,6.2),(0,-6,.2),12.2,(1,.58,.26),1,.05); leak.rotation_euler=(pi/2+.0,0,0); leak.data.size=.05; leak.data.size_y=12.2
bpy.ops.mesh.primitive_plane_add(size=1,location=(0,.10,6.27),rotation=(pi/2,0,0)); seam=bpy.context.object; seam.scale=(.5,12.5,1); sm2=bpy.data.materials.new('seam'); sm2.use_nodes=True; t=sm2.node_tree; t.nodes.clear(); o=t.nodes.new('ShaderNodeOutputMaterial'); mx=t.nodes.new('ShaderNodeMixShader'); tr=t.nodes.new('ShaderNodeBsdfTransparent'); em=t.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value=(1,.55,.22,1); t.links.new(tr.outputs[0],mx.inputs[1]); t.links.new(em.outputs[0],mx.inputs[2]); t.links.new(mx.outputs[0],o.inputs[0]); seam.data.materials.append(sm2)
cam=bpy.data.cameras.new('c'); cam.lens_unit='FOV'; cam.sensor_fit='HORIZONTAL'; cam.clip_start=.02; co=bpy.data.objects.new('c',cam); C.objects.link(co); S.camera=co
# ---- choreography
pop=lambda u:0 if u<=0 else 1-exp(-u*8)*cos(u*17)
def k(o,path,f): o.keyframe_insert(path,frame=f)
def spline(t,keys):   # smooth path through (time, values)
    n=len(keys); i=max(0,min(n-2,max((j for j in range(n) if keys[j][0]<=t),default=0))); t0,a=keys[i]; t1,b=keys[i+1]; u=cl((t-t0)/(t1-t0)); d=t1-t0
    def tan(j):
        if j<=0 or j>=n-1: return [0]*len(a) if j<=0 else [(p-q)/(keys[j][0]-keys[j-1][0]) for p,q in zip(keys[j][1],keys[j-1][1])]
        return [(p-q)/(keys[j+1][0]-keys[j-1][0]) for p,q in zip(keys[j+1][1],keys[j-1][1])]
    m0,m1=tan(i),tan(i+1); h=lambda p,q,mp,mq:(2*u**3-3*u*u+1)*p+(u**3-2*u*u+u)*d*mp+(3*u*u-2*u**3)*q+(u**3-u*u)*d*mq
    return [h(p,q,mp,mq) for p,q,mp,mq in zip(a,b,m0,m1)]
#          time   camera x,y,z          looks at x,y,z      width of view
PATH=[(0.0,(.9,-12.6,4.4, 0,0,6.7, 40)),(1.45,(.35,-11.0,4.9, 0,0,6.7, 40)),(3.0,(-.35,-7.9,5.7, 0,.5,6.35, 42)),(4.35,(-.25,-4.9,6.55, 0,2.5,6.35, 46)),(5.3,(.05,-1.7,6.75, 0,7,6.35, 50)),(6.4,(.10,4.2,6.35, 0,14,6.45, 56)),(7.5,(0,12.6,6.3, 0,20,6.6, 62))]
TH=[]
for f in range(max(-1,F0-2),min(N+2,F1+3)):
    t=f/FPS
    a=1.95*ramp(t,1.42,3.25); a+=.05*exp(-max(0,t-3.1)*3)*sin((t-3.1)*7)*(t>3.1); crack=.012+.02*ramp(t,.2,1.2)
    for s,d in zip((-1,1),doors): d.rotation_euler=(0,0,s*(a*(1 if s<0 else 1.03)+crack)); k(d,'rotation_euler',f)
    br=ramp(t,.15,1.3)*(.82+.18*sin(t*9)*sin(t*5.3)); op=ramp(t,1.45,2.5)
    mx.inputs[0].default_value=1-ramp(t,1.42,1.75); mx.inputs[0].keyframe_insert('default_value',frame=f); em.inputs[1].default_value=.6+7*br; em.inputs[1].keyframe_insert('default_value',frame=f)
    leak.data.energy=8+45*br+420*op-120*ramp(t,3.6,5); k(leak.data,'energy',f); leak.data.size=mix(.05,4.6,ramp(t,1.45,3.0)); k(leak.data,'size',f)
    up=ramp(t,1.35,2.7); dn=1-.74*ramp(t,3.1,4.7)
    for l in SH: l.data.energy=4+165*up*dn; k(l.data,'energy',f)
    for l in AVL: l.data.energy=3+30*up; k(l.data,'energy',f)
    SUNE.inputs[1].default_value=.9+.9*up+2.2*ramp(t,4.6,6.4)+7*ramp(t,6.5,7.4); SUNE.inputs[1].keyframe_insert('default_value',frame=f)
    for hub,parts,s,wk in TOWN:
        u=t-wk; q=.13*exp(-u*5.5)*sin(u*17) if u>0 else 0; hub.scale=(1-q*.5,1-q*.5,1+q); k(hub,'scale',f); al=0 if u<=0 else (1 if u>.30 or int(u*30)%2==0 else .25)
        for o in parts: o.color=(*o.color[:3],al); k(o,'color',f)
        m=parts[-1]; m.scale=(s*max(.001,min(1,pop(u))),)*2+(s*max(.001,pop(u-.05)),); k(m,'scale',f); m.hide_render=u<=0; k(m,'hide_render',f)
    for o,s,wk in POPS: v=pop(t-wk); o.scale=(s*max(.001,v),)*3; k(o,'scale',f); o.hide_render=t<=wk; k(o,'hide_render',f)
    for o,wk in ROAD: v=pop(t-wk); o.scale=(max(.001,v),1,1); k(o,'scale',f); o.hide_render=t<=wk; k(o,'hide_render',f)
    for kind,o,lane,dr,i in CARS:
        if kind=='av': wk=4.5+i*.12; y=(2+i*1.7) + dr*(t-wk)*1.1; o.location=(lane,y,SZH[2]+.003); o.rotation_euler=(0,0,dr*pi/2); s=1.75
        else: wk=W0+(0,.52,0,.66,.12)[kind]+.25; x=(-dr*2.4*(1 if i else .6)+dr*(t-wk)*.8); o.location=(cl(x,-2.7,2.7),lane,SZH[kind]+.003); o.rotation_euler=(0,0,0 if dr>0 else pi); s=1.55
        o.scale=(s*max(.001,min(1.1,pop(t-wk))),)*3; o.hide_render=t<=wk; [k(o,p,f) for p in('location','rotation_euler','scale','hide_render')]
    c=spline(t,PATH); p=Vector(c[:3]); look=Vector(c[3:6]); p.x+=.03*sin(t*1.7); p.z+=.02*sin(t*2.3); q=(look-p).to_track_quat('-Z','Y')
    co.rotation_mode='QUATERNION'; co.location=p; co.rotation_quaternion=q; k(co,'location',f); k(co,'rotation_quaternion',f); cam.angle=math.radians(c[6]); k(cam,'lens',f)
# ---- render
R=S.render; R.engine='CYCLES'; cy=S.cycles; cy.device='CPU'; cy.samples=SPP; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.08; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.denoising_prefilter='ACCURATE'; cy.max_bounces=3; cy.diffuse_bounces=2; cy.glossy_bounces=3; cy.transparent_max_bounces=14; cy.caustics_reflective=False; cy.caustics_refractive=False; cy.sample_clamp_indirect=4; cy.use_light_tree=True
R.use_persistent_data=True; R.resolution_x=1080; R.resolution_y=2328; R.resolution_percentage=SC; R.fps=FPS; R.use_motion_blur=True; R.motion_blur_shutter=.2; S.frame_start=F0; S.frame_end=F1; S.frame_step=STEPF
S.view_settings.view_transform='AgX'; 
try: S.view_settings.look='AgX - Punchy'
except Exception as e: print(e)
S.view_settings.exposure=.35
R.image_settings.file_format='PNG'; R.image_settings.color_mode='RGB'; R.image_settings.compression=15; R.filepath=OUT+('/t' if SC<100 else '/f'); R.threads_mode='FIXED'; R.threads=int(os.environ.get('TH','4'))
if os.environ.get('SAVE'): bpy.ops.wm.save_as_mainfile(filepath=HERE+'/pantry-city-opening.blend',compress=True)
else: bpy.ops.render.render(animation=True)
