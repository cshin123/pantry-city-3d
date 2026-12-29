# Pantry City's soundtrack: composed here as notes, played by a sampled orchestra (FluidR3, MIT licence), mixed to mp3.
import random, struct, subprocess, json, wave, numpy as np, sys
SR=44100; SF='/usr/share/sounds/sf2/FluidR3_GM.sf2'; FF='/tmp/bv/lib/python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2'
OUT='/root/city/site/'
class Score:
    def __init__(s): s.e=[]; s.ch={}
    def part(s,name,prog,vol=100,pan=64,rev=50,cho=0,drum=False):
        c=9 if drum else [i for i in range(16) if i!=9][len([k for k in s.ch if s.ch[k]!=9])]; s.ch[name]=c
        for b in ((0xC0|c,prog),(0xB0|c,7,vol),(0xB0|c,10,pan),(0xB0|c,91,rev),(0xB0|c,93,cho)): s.e.append((0,0,bytes(b)))
    def n(s,p,t,m,v,d): 
        c=s.ch[p]; a=max(1,round(t*1000)); s.e.append((a,2,bytes((0x90|c,int(m),max(1,min(127,int(v))))))); s.e.append((a+max(5,round(d*1000)),1,bytes((0x80|c,int(m),0))))
    def cc(s,p,t,c,v): s.e.append((max(1,round(t*1000)),1,bytes((0xB0|s.ch[p],c,int(v)))))
    def render(s,name,length,gain=.6):
        var=lambda n:(lambda o:bytes([x|(0x80 if i<len(o)-1 else 0) for i,x in enumerate(o)]))([ (n>>k)&127 for k in (21,14,7,0) if n>>k or k==0])
        tr=b'\0\xff\x51\x03'+(500000).to_bytes(3,'big'); last=0
        for t,_,b in sorted(s.e,key=lambda e:(e[0],e[1])): tr+=var(t-last)+b; last=t
        tr+=var(max(0,round(length*1000)-last))+b'\0\xff\x2f\0'[1:] if False else var(max(0,round(length*1000)-last))+b'\xff\x2f\0'
        open(name+'.mid','wb').write(b'MThd'+struct.pack('>IHHH',6,0,1,500)+b'MTrk'+struct.pack('>I',len(tr))+tr)
        subprocess.run(['fluidsynth','-ni','-g',str(gain),'-r',str(SR),'-o','synth.reverb.room-size=0.55','-o','synth.reverb.damp=0.5','-o','synth.reverb.level=0.6','-T','wav','-O','float','-F',name+'.wav',SF,name+'.mid'],check=True,capture_output=True)
        raw=subprocess.run([FF,'-v','error','-i',name+'.wav','-f','f32le','-ac','2','-'],capture_output=True,check=True).stdout
        a=np.frombuffer(raw,np.float32).reshape(-1,2).copy(); n=round(length*SR); return np.pad(a,((0,max(0,n-len(a))),(0,0)))[:n]
def lowpass(a,f,order=1):   # gentle high cut in the frequency domain
    n=len(a); F=np.fft.rfft(a,axis=0); w=np.fft.rfftfreq(n,1/SR)[:,None]; return np.fft.irfft(F/np.sqrt(1+(w/f)**(2*order)),n,axis=0).astype(np.float32)
def highpass(a,f):
    n=len(a); F=np.fft.rfft(a,axis=0); w=np.fft.rfftfreq(n,1/SR)[:,None]; return np.fft.irfft(F*(w/f)**2/np.sqrt(1+(w/f)**4),n,axis=0).astype(np.float32)
def save(a,name,kb): 
    print(name,'%.1fs peak %.2f rms %.3f'%(len(a)/SR,abs(a).max(),np.sqrt((a**2).mean())))
    subprocess.run([FF,'-v','error','-y','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-c:a','libmp3lame','-b:a',f'{kb}k',OUT+name],input=a.astype('<f4').tobytes(),check=True)
R=random.Random(1885)

# ---------- the song: 32 bars, 80 beats a minute, loops without a seam ----------
BEAT=60/80; BAR=BEAT*4; N=32; L=BAR*N
CH={'F':[41,57,60,64,67],'G13':[43,53,57,59,64],'E':[40,55,59,62,67],'Am':[45,55,59,60,64],'Dm':[38,53,57,60,64],'Gs':[43,53,57,60,62],'C':[36,52,55,59,62],'A7':[45,55,61,64,70],'Bb':[46,57,60,62,65]}
FORM=['F','G13','E','Am','F','G13','E','A7','Dm','Gs','C','A7','Dm','Bb','C','C']*2
# a written melody, two answering phrases (beat, midi, length)
A=[(0,76,1.5),(1.5,79,.5),(2,81,1.5),(4,79,1),(5,76,.5),(5.5,74,2),(8,74,1.5),(9.5,76,.5),(10,79,1.5),(12,76,2.5)]
A2=[(0,76,1.5),(1.5,79,.5),(2,84,1.5),(4,83,1),(5,79,.5),(5.5,76,2),(8,79,1),(9,76,.5),(9.5,74,1.5),(12,73,1.5),(14,76,1.5)]
B=[(0,81,1),(1,79,.5),(1.5,77,1.5),(3,76,.5),(4,74,2.5),(8,76,1),(9,79,.5),(9.5,83,1.5),(12,81,1),(13,79,.5),(13.5,76,2)]
B2=[(0,77,1),(1,81,.5),(1.5,84,1.5),(3.5,81,.5),(4,82,1.5),(6,81,1),(8,79,3),(12,76,.5),(12.5,79,.5),(13,84,2.5)]
# A real trumpet, note by note from recordings (tonejs-instruments, CC BY 3.0), played low and soft from across the room
TP={57:'A3',58:'As3',60:'C3',63:'Ds4',65:'F4',67:'G4',74:'D5'}
def trumpet(phrases,length):
    out=np.zeros(round(length*SR),np.float32); w={}
    for m,f in TP.items():
        v=wave.open('/root/tp_in/package/'+f+'.wav'); a=np.frombuffer(v.readframes(-1),np.int16).reshape(-1,v.getnchannels()).mean(1)/32768; w[m]=a
    for t,m,d,v in phrases:
        k=min(w,key=lambda q:abs(q-m)); a=w[k]; rate=2**((m-k)/12); n=round((d+.16)*SR); x=np.interp(np.arange(n)*rate,np.arange(len(a)),a,right=0)
        e=np.minimum(1,np.arange(n)/(.045*SR)); e*=np.minimum(1,(n-np.arange(n))/(.16*SR)); swell=.8+.2*np.sin(np.pi*np.arange(n)/n); i=round(t*SR); x=x*np.sin(e*np.pi/2)**2*swell*v/np.sqrt((x**2).mean()); m_=min(n,len(out)-i); out[i:i+m_]+=x[:m_]
    d=lowpass(highpass(out[:,None],150),1900)[:,0]; q=np.random.default_rng(5); n=round(2.2*SR); t=np.arange(n)/SR; ir=lowpass(q.standard_normal((n,2))*np.exp(-t*3)[:,None],2200); ir/=np.sqrt((ir**2).sum(0)); N=len(d)+n
    F=np.fft.rfft(d,N); wet=np.stack([np.fft.irfft(F*np.fft.rfft(ir[:,c],N),N)[:len(d)] for c in(0,1)],1); return (np.stack([d*.92,d*1.06],1)*.62+wet*.55).astype(np.float32)
SOLO=[(12,[(.5,69,2.2),(2.75,67,.6),(3.4,65,2.4),(6.5,67,.55),(7.05,69,1.0),(8.1,67,3.4)]),(28,[(.5,72,1.4),(2,69,.9),(3,67,2.6),(6.5,69,.5),(7.05,72,.95),(8.1,67,3.6)])]
def song():
    s=Score(); s.part('rhodes',4,92,58,45,25); s.part('bass',32,104,64,12); s.part('vibes',11,84,82,70); s.part('guitar',24,78,40,55); s.part('strings',49,48,64,80); s.part('kit',0,84,64,30,drum=True); s.part('flute',73,62,74,80); s.part('bells',10,46,90,90)
    for rep in range(2):
        for b in range(N):
            c=CH[FORM[b]]; t=(rep*N+b)*BAR; h=lambda:R.uniform(0,.014); up=c[1:]; e=BEAT/2; sw=e*.16; low=b in(0,1,16,17)
            for i,m in enumerate(up): s.n('rhodes',t+i*.016+h(),m,54+R.randint(-4,4),BEAT*2.3); s.n('rhodes',t+BEAT*2.5+sw+i*.012+h(),m,44+R.randint(-4,4),BEAT*1.2)
            s.n('bass',t+h(),c[0]-0 if c[0]>=40 else c[0],82,BEAT*1.35); s.n('bass',t+BEAT*1.5+sw,c[0]+(12 if c[0]<40 else 7),58,BEAT*.4); s.n('bass',t+BEAT*2.5+sw,c[0],74,BEAT*1.0)
            nx=CH[FORM[(b+1)%N]][0]
            if b%2: s.n('bass',t+BEAT*3.5+sw,nx+(1 if R.random()<.5 else -1),56,BEAT*.4)
            for m in (c[2],c[4]): s.n('strings',t,m+(12 if m<60 else 0),44 if b<16 else 54,BAR*1.02)
            arp=[up[0],up[2],up[1],up[3],up[2],up[3]+0,up[1],up[2]]
            if b>=8:
                for i,m in enumerate(arp):
                    if i in(0,1,3,4,6,7): s.n('guitar',t+i*e+(sw if i%2 else 0)+h(),m+12 if m<57 else m,42+R.randint(-5,6)-(6 if i%2 else 0),e*1.7)
            if not low:
                s.n('kit',t,36,62,.2); s.n('kit',t+BEAT*2.5+sw,36,50,.2)
                if b%2: s.n('kit',t+BEAT*1.75,36,34,.2)
                for q in(1,3): s.n('kit',t+BEAT*q+.004,37,46,.1)
                for i in range(8): s.n('kit',t+i*e+(sw if i%2 else 0),42,(20 if i%2 else 27),.05)
            if b in(8,24): s.n('kit',t,51,34,1)
        for start,ph,who in((0,A,'vibes'),(4,A2,'vibes'),(8,B,'vibes'),(12,[],'vibes'),(16,A,'flute'),(20,A2,'flute'),(24,B,'vibes'),(28,[],'vibes')):
            for bt,m,d in ph:
                t=(rep*N+start)*BAR+bt*BEAT+(BEAT*.08 if bt%1 else 0); s.n(who,t+R.uniform(0,.012),m,58+R.randint(-5,7),d*BEAT*1.05)
                if start in(24,28) and bt%2==0: s.n('bells',t,m+12,44,1)
    a=s.render('song',2*L+.5,.5); i=round(.1*SR); n0=round(L*SR); band=a; tp=trumpet([((rep*N+b)*BAR+bt*BEAT,m,d*BEAT,.0145*(.94 if k%2 else 1)) for rep in range(2) for b,ph in SOLO for k,(bt,m,d) in enumerate(ph)],2*L+.5); j=slice(n0+round(12.2*BAR*SR),n0+round(14.8*BAR*SR)); print('trumpet against band, rms',round(float(np.sqrt((tp[j]**2).mean())/np.sqrt((band[j]**2).mean())),2)); a=a+tp[:len(a)]; a=a[n0-i:2*n0+i]; a=lowpass(highpass(a,38),7500); return np.tanh(a*(.8/abs(a).max())*1.1)/1.1

# ---------- effects ----------
def effects():
    s=Score()
    for nm,p,v,r in(('marimba',12,110,40),('glock',9,84,75),('vibes',11,104,70),('harp',46,112,65),('pizz',45,112,50),('timp',47,120,50),('kal',108,112,50),('box',10,100,70),('horn',60,100,60),('steel',114,84,45),('clap',126,90,60),('wood',115,96,30),('tom',117,110,35)): s.part(nm,p,v,64,r)
    s.part('kit',0,96,64,35,drum=True); at={}; t=.25
    def fx(name,length,notes):
        nonlocal t
        at[name]=[round(t,4),length]
        for p,o,m,v,d in notes: s.n(p,t+o,m,v,d)
        t+=length+.12
    fx('glass',1.4,[('glock',0,84,70,.5),('box',.0,91,46,.5)]); fx('metal',1.0,[('steel',0,79,64,.3),('kal',0,79,80,.4)]); fx('paper',.7,[('marimba',0,60,84,.2),('marimba',.07,64,62,.2)])
    fx('shake',.6,[('kit',i*.085,70,[70,46,62,40][i],.05) for i in range(4)]+[('kal',0,72,56,.2)]); fx('pour',1.2,[('harp',i*.045,m,60+i*3,.4) for i,m in enumerate((60,64,67,69,72,76,79,81))]); fx('pop',.7,[('kal',0,67,80,.1),('kal',.06,79,96,.3)])
    fx('gone',1.6,[('pizz',i*.095,m,88,.2) for i,m in enumerate((72,67,64,60))]+[('timp',.42,41,84,.8)]); fx('build',1.7,[('marimba',i*.07,m,84+i*4,.3) for i,m in enumerate((60,64,67,72,76,79))]+[('glock',.44,84,78,.8),('vibes',.44,76,70,.9)])
    fx('open',.6,[('marimba',0,67,56,.2),('marimba',.055,74,62,.2)]); fx('close',.6,[('marimba',0,74,54,.2),('marimba',.055,67,56,.2)]); fx('tick',.35,[('kal',0,84,48,.06)])
    for i,m in enumerate((64,67,69,72,76,79)): fx(f'ding{i}',1.5,[('vibes',0,m+5,82,.8),('glock',.0,m+17,44,.6)])
    fx('road',1.9,[('harp',i*.085,m,70+i*2,.6) for i,m in enumerate((60,62,64,67,69,72,74,76,79,81,84))]); fx('cook',2.6,[('harp',i*.06,m,82,1.8) for i,m in enumerate((48,55,60,64,67,71,74,79))]+[('vibes',.5,m,66,1.8) for m in(64,71,74)]+[('glock',.55+i*.09,m,54,.5) for i,m in enumerate((84,88,91,95))])
    fx('ask',1.0,[('box',0,72,76,.4),('box',.12,79,76,.6)]); fx('answer',1.4,[('box',0,79,80,.4),('box',.1,84,84,.6),('vibes',.1,72,56,.8)]); fx('oops',.9,[('pizz',0,57,92,.2),('pizz',.16,52,92,.3)])
    fx('steal',1.6,[('pizz',i*.08,m,80,.1) for i,m in enumerate((60,63,66,69,72,75,78))]+[('glock',.6+i*.08,m,66,.5) for i,m in enumerate((84,88,91,96))]); fx('back',1.3,[('harp',i*.05,m,80,.3) for i,m in enumerate((84,79,76,72,67,64,60))]+[('tom',.42,50,92,.4),('steel',.42,64,70,.4)])
    fx('horn',1.3,[('horn',0,m,92,.12) for m in(63,67,70)]+[('horn',.22,m,100,.45) for m in(63,67,70)]); fx('crowd',2.4,[('clap',0,64,88,1.6),('glock',.1,79,50,.5),('glock',.22,84,54,.8)]); fx('tennis',.35,[('wood',0,64,82,.06),('tom',0,64,70,.08)]); fx('rise',.9,[('marimba',0,72,92,.4),('glock',.004,84,40,.4)])
    a=s.render('fx',t+.3,.9); a=lowpass(a,9000)
    for k,(b,l) in at.items():   # level every effect alike, fade its end
        i,j=round(b*SR),round((b+l)*SR); q=a[i:j]; pk=abs(q).max(); want={'tick':.14,'open':.2,'close':.18,'shake':.26,'tennis':.42,'crowd':.34,'rise':.3}.get(k,.42); q*=want/max(pk,1e-4); f=min(len(q),round(.09*SR)); q[-f:]*=np.linspace(1,0,f)[:,None]; a[j:j+round(.12*SR)]=0; print(k,'%.3f'%pk,end=' ')
    a[:round(.245*SR)]=0; first=np.argmax(abs(a[:,0])>.01)/SR; return a,at,first

# ---------- the film, on its own clock ----------
def film():     # the pantry door: a hush, the latch, light, then every package wakes on its own note
    s=Score()
    for nm,p,v,pan,r in(('ep',4,96,58,45),('vibes',11,84,76,65),('kal',108,92,42,55),('marimba',12,92,80,50),('glock',9,60,88,75),('harp',46,96,54,65),('str',48,92,64,75),('warm',89,70,64,75),('bass',32,104,64,20),('wood',115,76,64,35),('tom',116,96,64,45),('choir',52,54,64,80)): s.part(nm,p,v,pan,r)
    s.part('kit',48,72,64,60,drum=True)
    for m in(41,53,60): s.n('warm',.05,m,50,3.2)
    for t,m in((.35,84),(.72,88),(.98,81),(1.2,91)): s.n('glock',t,m,34,.5); s.n('kal',t+.02,m-12,36,.4)
    s.n('wood',1.42,64,70,.1); s.n('wood',1.50,55,58,.1); s.n('tom',1.47,43,60,.5)
    for i,m in enumerate((53,57,60,64,67,69,72,76,79,81,84,88)): s.n('harp',1.62+i*.105,m,46+i*2,1.2)
    for i,m in enumerate((53,60,64,67)): s.n('str',1.6+i*.2,m,52+i*4,1.55-i*.2)
    # chords: Fmaj9, Em7, Dm9, G13, home to Cmaj9 as the light arrives
    for t,l,b,ch in((3.05,1.1,41,(57,60,64,67)),(4.15,1.0,40,(55,59,62,67)),(5.15,1.05,38,(53,57,60,64)),(6.2,1.2,43,(53,57,59,64)),(7.42,2.6,36,(52,55,59,62,67))):
        s.n('bass',t,b,88,l*.9)
        for k,m in enumerate(ch): s.n('ep',t+k*.014,m,66,l); s.n('str',t,m+12 if k else m,48,l); (t>5) and s.n('choir',t,m,44,l)
    wake=[(3.05+i*.075,'marimba',m) for i,m in enumerate((60,64,67,69,72))]+[(3.45+i*.07,'kal',m) for i,m in enumerate((67,69,72,76,79))]+[(3.78+i*.07,'vibes',m) for i,m in enumerate((72,76,79,81))]+[(4.05+j*.22,('kal','marimba','vibes')[j%3],m) for j,m in enumerate((71,74,76,79,77,81,84,83,86,88,86,91))]+[(4.16+j*.22,'glock',m) for j,m in enumerate((83,86,88,91,89,93,91,95,93,96))]
    for i,(t,p,m) in enumerate(wake): s.n(p,t,m,54+(i%3)*6 if p!='glock' else 34,.4)
    for t in(3.05,4.15,5.15,6.2): s.n('kit',t,36,58,.3)
    for t in(3.6,4.65,5.7,6.75): s.n('kit',t,37,34,.1)
    for i,m in enumerate((67,71,74,76,79,83,86,88)): s.n('harp',6.62+i*.1,m,58+i*2,.9)
    s.n('kit',7.42,49,46,3); s.n('tom',7.42,38,62,1.2)
    for i,m in enumerate((76,79,83,86,91)): s.n('vibes',7.5+i*.12,m,56,1.6)
    D=10.6; a=s.render('film',D,.5); a/=abs(a).max(); t=np.arange(round(D*SR))/SR
    # air moving as the doors swing, and again as we fly into the light: soft low noise, no hiss
    q=np.random.default_rng(3).standard_normal((len(t),2)).astype(np.float32); air=lowpass(highpass(q,90),520); air/=abs(air).max(); air*=(np.interp(t,[1.45,2.3,3.2],[0,.16,0])+np.interp(t,[5.4,7.3,8.0],[0,.22,0]))[:,None].astype(np.float32); a=a[:len(t)]+air
    a=lowpass(a,8500); a[-SR:]*=np.linspace(1,0,SR)[:,None]; a*=.95/abs(a).max(); return np.tanh(a)*.92
a=song(); save(a,'music.mp3',128); np.save('song.npy',a)
a,at,first=effects(); print(); save(a,'fx.mp3',112); json.dump({'first':round(float(first),4),'at':at,'pad':.1,'loop':round(L,5)},open('fx.json','w')); print(open('fx.json').read())
a=film(); save(a,'film.mp3',160); np.save('film.npy',a)
