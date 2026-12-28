# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Created by: Neutron.py
# Instagram: @neutron.py
# GitHub: github.com/Biswajit-sahoo-code
# Original project – Please credit the creator.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# Sorry Glass Heart: renders sorry_glass_heart.mp4 (24 s, 1080x1920, 30 FPS, with sound).
# Windows 10/11, 64-bit Python 3.10+, a GPU driver with OpenGL 3.3 or newer.
#
#   py -m pip install numpy pillow opencv-python moderngl uharfbuzz freetype-py imageio-ffmpeg
#   py sorry_glass_heart.py              (full video)
#   py sorry_glass_heart.py still 3 17   (test pictures at 3 s and 17 s)
#
# Fonts are downloaded into a "fonts" folder on the first run (internet needed once).
import os,sys,math,re,io,time,tarfile,wave,subprocess,urllib.request
import numpy as np,cv2,moderngl,freetype,uharfbuzz as hb,imageio_ffmpeg
from PIL import Image,ImageDraw,ImageFont
os.chdir(os.path.dirname(os.path.abspath(__file__)))
W,H,FPS,DUR=1080,1920,30,24.0
rng=np.random.default_rng(7)

# ---- fonts (fetched once from the npm registry)
VER={'cormorant-garamond':'0.4.1','noto-nastaliq-urdu':'0.4.2','noto-sans-oriya':'0.4.2','noto-serif-bengali':'0.4.4',
'noto-serif-devanagari':'0.4.1','noto-serif-gujarati':'0.4.2','noto-serif-gurmukhi':'0.4.1','noto-serif-kannada':'0.4.2',
'noto-serif-malayalam':'0.4.3','noto-serif-tamil':'0.4.1','noto-serif-telugu':'0.4.2','noto-serif-jp':'0.4.4',
'noto-serif-kr':
'0.4.4','jetbrains-mono':'0.4.1'}
def fontfile(pkg,w='600SemiBold'):
    name=''.join({'jp':'JP','kr':'KR','jetbrains':'JetBrains'}.get(x,x.title()) for x in pkg.split('-'))
    out=os.path.join('fonts',f'{name}_{w}.ttf')
    if not os.path.exists(out):
        print('downloading font',name,flush=True);os.makedirs('fonts',exist_ok=True)
        url=f'https://registry.npmjs.org/@expo-google-fonts/{pkg}/-/{pkg}-{VER[pkg]}.tgz'
        with urllib.request.urlopen(url,timeout=120) as r: blob=r.read()
        with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
            m=next(m for m in tar.getmembers() if m.name.endswith(f'/{name}_{w}.ttf'))
            data=tar.extractfile(m).read()
        with open(out+'.part','wb') as f: f.write(data)
        os.replace(out+'.part',out)
    return out
def F(f,w='600SemiBold',s=72):
    return ImageFont.truetype(fontfile(f,w),s)

# ---- complex-script text: HarfBuzz shapes it, FreeType draws it (works the same on every system)
def shaped(text,pkg,size,lang):
    path=fontfile(pkg)
    with open(path,'rb') as f: data=f.read()
    font=hb.Font(hb.Face(data));font.scale=(size*64,size*64)
    buf=hb.Buffer();buf.add_str(text);buf.guess_segment_properties();buf.language=lang
    hb.shape(font,buf)
    face=freetype.Face(io.BytesIO(data));face.set_pixel_sizes(0,size)
    pen=0;parts=[]
    for g,p in zip(buf.glyph_infos,buf.glyph_positions):
        face.load_glyph(g.codepoint,freetype.FT_LOAD_RENDER|freetype.FT_LOAD_NO_HINTING)
        sl=face.glyph;bm=sl.bitmap
        if bm.width and bm.rows:
            a=np.array(bm.buffer,'u1').reshape(bm.rows,bm.pitch)[:,:bm.width]
            parts.append((round((pen+p.x_offset)/64)+sl.bitmap_left,-round(p.y_offset/64)-sl.bitmap_top,a))
        pen+=p.x_advance
    x0=min(x for x,y,a in parts);y0=min(y for x,y,a in parts)
    out=np.zeros((max(y+a.shape[0] for x,y,a in parts)-y0,max(x+a.shape[1] for x,y,a in parts)-x0),'u1')
    for x,y,a in parts:
        r=out[y-y0:y-y0+a.shape[0],x-x0:x-x0+a.shape[1]];np.maximum(r,a,out=r)
    return out

# ---- phrases
lat=('cormorant-garamond',88)
PH=[("I'm Sorry",lat,'en'),("मुझे माफ़ कर दो",('noto-serif-devanagari',72),'hi'),("আমাকে ক্ষমা করো",('noto-serif-bengali',72),'bn'),("મને માફ કરજો",('noto-serif-gujarati',72),'gu'),("ମୋତେ କ୍ଷମା କର",('noto-sans-oriya',72),'or'),("مجھے معاف کر دو",('noto-nastaliq-urdu',60),'ur'),("Forgive Me",lat,'en'),("Lo siento",lat,'es'),("Je suis désolé",lat,'fr'),("Mi dispiace",lat,'it'),("ごめんなさい",('noto-serif-jp',68),'ja'),("미안해",('noto-serif-kr',68),'ko')]
dv=('noto-serif-devanagari',72);bnf=('noto-serif-bengali',72)
PH+=[("என்னை மன்னித்துவிடு",('noto-serif-tamil',60),'ta'),("నన్ను క్షమించు",('noto-serif-telugu',64),'te'),("ನನ್ನನ್ನು ಕ್ಷಮಿಸು",('noto-serif-kannada',64),'kn'),("എന്നോട് ക്ഷമിക്കൂ",('noto-serif-malayalam',64),'ml'),("ਮੈਨੂੰ ਮਾਫ਼ ਕਰ ਦਿਓ",('noto-serif-gurmukhi',72),'pa'),("मला माफ करा",dv,'mr'),("मलाई माफ गर",dv,'ne'),("মোক ক্ষমা কৰক",bnf,'as'),
("Es tut mir leid",lat,'de'),("Desculpa",lat,'pt'),("Özür dilerim",lat,'tr'),("Прости меня",lat,'ru'),("Het spijt me",lat,'nl'),("Förlåt mig",lat,'sv'),("Przepraszam",lat,'pl'),("Maafkan aku",lat,'id'),("Xin lỗi",lat,'vi'),("Samahani",lat,'sw')]
INDIC=[i for i,x in enumerate(PH) if x[2] in ('hi','bn','gu','or','ur','ta','te','kn','ml','pa','mr','ne','as')]
NL=len({x[2] for x in PH})
# ---- atlas
AW=1024;CH=200;atlas=Image.new('L',(AW,CH*len(PH)),0);UV=[]
for i,(txt,(pkg,size),lang) in enumerate(PH):
    a=shaped(txt,pkg,size,lang);h,w=a.shape[0]+16,a.shape[1]+16
    assert w<=AW and h<=CH,(txt,w,h)
    atlas.paste(Image.fromarray(a),(8,i*CH+8))
    UV.append((0,i*CH/atlas.height,w/AW,(i*CH+h)/atlas.height,w/h,h))
# ---- heart surface
def fimp(p):
    x,y,z=p[...,0],p[...,1],p[...,2]*0.80
    x=x+0.09*np.clip(-y,0,None)**2
    return (x*x+2.25*z*z+y*y-1)**3-x*x*y**3-0.1125*z*z*y**3
TH,PHN=361,721
th=np.linspace(0,np.pi,TH);ph=np.linspace(0,2*np.pi,PHN)
T,P=np.meshgrid(th,ph,indexing='ij')
D=np.stack([np.sin(T)*np.cos(P),np.sin(T)*np.sin(P),np.cos(T)],-1)
lo=np.zeros((TH,PHN));hi=np.full((TH,PHN),2.0)
for _ in range(30):
    m=(lo+hi)/2;ins=fimp(D*m[...,None])<0;lo=np.where(ins,m,lo);hi=np.where(ins,hi,m)
gn=D@np.array([0.92,0.38,0.0])-0.05
R=lo*(1-0.035*np.exp(-(gn/0.07)**2)*np.clip(D[...,2]*2,0,1))
def surf(d):
    d=d/np.linalg.norm(d,axis=-1,keepdims=True)
    t=np.arccos(np.clip(d[...,2],-1,1))/np.pi*(TH-1);p=(np.arctan2(d[...,1],d[...,0])%(2*np.pi))/(2*np.pi)*(PHN-1)
    i=np.minimum(t.astype(int),TH-2);j=np.minimum(p.astype(int),PHN-2);a=t-i;b=p-j
    r=(R[i,j]*(1-a)*(1-b)+R[i+1,j]*a*(1-b)+R[i,j+1]*(1-a)*b+R[i+1,j+1]*a*b)
    return d*r[...,None]
def norm(v):return v/(np.linalg.norm(v,axis=-1,keepdims=True)+1e-9)
def normal(p):
    d=norm(p);a=norm(np.cross(d,np.where(np.abs(d[...,1:2])<.9,[0,1,0],[1,0,0])));b=np.cross(d,a);e=.012
    n=norm(np.cross(surf(d+a*e)-surf(d-a*e),surf(d+b*e)-surf(d-b*e)))
    return n*np.sign((n*d).sum(-1,keepdims=True))
# mesh
ms=surf(D[::2,::3]);mn=normal(ms);a,b=ms.shape[:2]
idx=np.arange(a*b).reshape(a,b)
q=np.stack([idx[:-1,:-1],idx[1:,:-1],idx[1:,1:],idx[:-1,:-1],idx[1:,1:],idx[:-1,1:]],-1).reshape(-1,3)
# area-uniform surface samples
V=ms.reshape(-1,3);tri=V[q];ar=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1);ar/=ar.sum()
def sample(n):
    k=rng.choice(len(q),n,p=ar);u=rng.random((n,2));s=np.sqrt(u[:,:1])
    t=tri[k];p=t[:,0]*(1-s)+t[:,1]*s*(1-u[:,1:])+t[:,2]*s*u[:,1:]
    return surf(p)
# cracks (same maths as shader)
SEEDS=sample(14);ORG=surf(np.array([0.05,0.25,1.0]))
def warp(p):
    x,y,z=p[...,0],p[...,1],p[...,2]
    hf=.014*np.stack([np.sin(61*y+37*z),np.sin(67*z+41*x),np.sin(71*x+43*y)],-1)
    return p+hf+.075*np.stack([np.sin(7*y+3*z),np.sin(8*z+4*x),np.sin(7.5*x+2*y)],-1)+.028*np.stack([np.sin(23*z+11*y),np.sin(21*x+13*z),np.sin(25*y+9*x)],-1)
def edge(p):
    d=np.sort(np.linalg.norm(warp(p)[:,None]-SEEDS[None],axis=2),axis=1);return d[:,1]-d[:,0]
reach=lambda p:8.0+1.5*np.linalg.norm(p-ORG,axis=-1)
# ---- words on surface
COL=np.array([[1.0,.72,.30],[1.0,.45,.62],[1.0,.95,.90],[1.0,.16,.14]])
def build(POOL,tiers):
    order=0
    words=[];cpts=np.zeros((0,3));crad=np.zeros(0)
    for height,count,tries,bright in tiers:
        cand=sample(tries);nn=normal(cand);got=0
        for p,n in zip(cand,nn):
            if got>=count: break
            k=POOL[order%len(POOL)];asp=UV[k][4];hh=height*(UV[k][5]/110)**.5;ww=hh*asp
            up=np.array([0,1.0,0]) if abs(n[1])<.93 else np.array([0,0,-np.sign(n[1])])
            rt=norm(np.cross(up,n));u=np.cross(n,rt)
            m=max(2,int(asp*1.4)+1);pts=p+rt*np.linspace(-ww/2+hh*.3,ww/2-hh*.3,m)[:,None];r=hh*.36
            if len(cpts) and (np.linalg.norm(cpts[None]-pts[:,None],axis=2)<(crad+r)[None]).any(): continue
            cpts=np.vstack([cpts,pts]);crad=np.concatenate([crad,np.full(m,r)])
            words.append((p,n,rt,u,ww,hh,k,bright));got+=1;order+=1
        print(height,got,file=sys.stderr)
    NX,NY=9,3
    P0=np.array([w[0] for w in words]);RT=np.array([w[2] for w in words]);U=np.array([w[3] for w in words])
    gx=np.linspace(-.5,.5,NX);gy=np.linspace(.5,-.5,NY)
    ww=np.array([w[4] for w in words]);hh=np.array([w[5] for w in words])
    g=P0[:,None,None]+RT[:,None,None]*(gx[None,None,:,None]*ww[:,None,None,None])+U[:,None,None]*(gy[None,:,None,None]*hh[:,None,None,None])
    g=surf(g);gnrm=norm(P0)  
    wn=normal(P0);g=g+wn[:,None,None]*.006
    nw=len(words)
    uvb=np.array([UV[w[6]][:4] for w in words])
    uu=uvb[:,0,None,None]+(uvb[:,2]-uvb[:,0])[:,None,None]*(gx+.5)[None,None,:]*np.ones((1,NY,1))
    vv=uvb[:,1,None,None]+(uvb[:,3]-uvb[:,1])[:,None,None]*(.5-gy)[None,:,None]*np.ones((1,1,NX))
    col=COL[rng.choice(4,nw,p=[.4,.25,.23,.12])]*np.array([w[7]*.88 for w in words])[:,None]
    nw=len(words)
    def rep(x):return np.broadcast_to(x[:,None,None],(nw,NY,NX,x.shape[1]))
    ap=4.2+3.2*rng.random(nw)
    data=np.concatenate([g,rep(wn),uu[...,None],vv[...,None],rep(col),rep(np.stack([ap,ap*0+99],1))],-1).astype('f4')
    return data,cell(P0),nw
def cell(p):
    return np.argmin(np.linalg.norm(warp(p)[:,None]-SEEDS[None],axis=2),axis=1)
NX,NY=9,3
print('building the heart, this takes a few minutes...',flush=True)
main=build(list(range(len(PH))),[(.135,70,4000,1.2),(.082,300,14000,.95),(.05,900,40000,.72),(.032,1400,40000,.5)])
indic=build(INDIC,[(.2,40,3000,1.25),(.12,90,6000,1.1),(.07,300,14000,.8)])

rng=np.random.default_rng(11)
COUNT=main[2]+indic[2]
gi=np.arange(NX*NY).reshape(NY,NX)
one=np.stack([gi[:-1,:-1],gi[1:,:-1],gi[1:,1:],gi[:-1,:-1],gi[1:,1:],gi[:-1,1:]],-1).reshape(-1)
# ---- GL
ctx=moderngl.create_standalone_context(require=330)
ms_fbo=ctx.framebuffer([ctx.renderbuffer((W,H),4,samples=4,dtype='f2')],ctx.depth_renderbuffer((W,H),samples=4))
res=ctx.framebuffer([ctx.renderbuffer((W,H),4,dtype='f2')])
tex=ctx.texture(atlas.size,1,atlas.tobytes());tex.build_mipmaps();tex.filter=(moderngl.LINEAR_MIPMAP_LINEAR,moderngl.LINEAR);tex.anisotropy=8.0
SEED_GL=','.join('vec3(%f,%f,%f)'%tuple(s) for s in SEEDS)
hp=ctx.program(vertex_shader='''#version 330
in vec3 p,n;uniform mat4 mvp;uniform float sc;uniform mat3 Rm;uniform vec3 C,Tr;out vec3 o,nn,wpos;
void main(){o=p;nn=Rm*n;wpos=(Rm*(p-C)+C+Tr)*sc;gl_Position=mvp*vec4(wpos,1);}''',fragment_shader='''#version 330
in vec3 o,nn,wpos;out vec4 c;uniform int cid;uniform float gk,broke;uniform vec3 eye;uniform float t,body,sc,back,beat;
const vec3 S[14]=vec3[14]('''+SEED_GL+''');
const vec3 ORG=vec3(%f,%f,%f);
float box(vec3 r,vec3 d,float a,float b){d=normalize(d);vec3 x=normalize(cross(vec3(0,1,0),d)),y=cross(d,x);
 float u=dot(r,x),v=dot(r,y);return step(0.,dot(r,d))*smoothstep(a,a*.4,abs(u))*smoothstep(b,b*.4,abs(v));}
void main(){
 vec3 N=normalize(nn),V=normalize(eye-wpos);if(back>.5)N=-N;
 float nv=clamp(dot(N,V),0.,1.),fr=pow(1.-nv,3.);vec3 rf=reflect(-V,N),tr=refract(-V,N,.68);
 vec3 q=o+tr*.45;
 float sw=sin(q.x*5.+sin(q.y*4.+t*.7)*2.)*sin(q.y*6.-t*.5+sin(q.z*5.)*2.);
 float core=exp(-dot(q-vec3(0,.05,0),q-vec3(0,.05,0))*2.6);
 vec3 col=vec3(.10,.002,.012)+vec3(.55,.015,.045)*core*(.7+1.2*beat)+vec3(.16,.004,.03)*pow(abs(sw),3.);
 col+=vec3(.9,.04,.10)*fr*.7+vec3(1.,.35,.45)*pow(fr,3.)*.8;
 float env=box(rf,vec3(-.8,.7,.7),.22,.55)*1.1+box(rf,vec3(.9,.25,.5),.07,.8)*.9+box(rf,vec3(.1,1,.2),.6,.25)*.7;
 vec3 refl=vec3(1.,.82,.78)*env*(.25+.75*fr)+vec3(1.,.6,.35)*box(tr,vec3(.5,-.5,-.7),.3,.5)*.18;
 vec3 L=normalize(vec3(-.45,.6,.65));refl+=vec3(1.,.9,.85)*pow(max(dot(rf,L),0.),140.)*1.6;
 float a=mix(.62,.92,fr);
 if(back>.5){col*=.55;refl*=.12;a=.55;}
 // kintsugi
 vec3 p=o;
 p+=.014*sin(vec3(61.*o.y+37.*o.z,67.*o.z+41.*o.x,71.*o.x+43.*o.y))+.075*sin(vec3(7.*o.y+3.*o.z,8.*o.z+4.*o.x,7.5*o.x+2.*o.y))+.028*sin(vec3(23.*o.z+11.*o.y,21.*o.x+13.*o.z,25.*o.y+9.*o.x));
 float d1=9.,d2=9.;int id=0;for(int i=0;i<14;i++){float d=distance(p,S[i]);if(d<d1){d2=d1;d1=d;id=i;}else if(d<d2)d2=d;}if(id!=cid)discard;
 float e=d2-d1,age=t-(7.6+1.1*distance(o,ORG));
 float w=.012+.007*sin(o.x*13.+o.y*17.)+.022*broke;float aa=fwidth(e)+.001;
 float line=1.-smoothstep(w-aa,w+aa,e);
 float open_=0.,fill=smoothstep(0.,.5,age);
 vec3 gold=vec3(.85,.52,.14)*(.55+.45*sin(o.x*31.+o.y*19.-t*3.)*.5+.3)+vec3(1.,.85,.5)*(env*1.3+pow(max(dot(rf,L),0.),30.)*1.5+fr*.5);
 gold+=vec3(3.,1.6,.5)*exp(-max(age,0.)*1.6)*fill;
 float k=back>.5?.3:1.;
 col=mix(col,vec3(.004),line*open_*(1.-fill));
 vec3 pm=col*a+refl;
 pm=mix(pm,gold*k,line*fill);
 pm+=vec3(1.,.45,.1)*exp(-e/.04)*fill*(.09+.6*exp(-max(age,0.)*1.2))*k;
 pm+=vec3(1.,.6,.3)*line*open_*(1.-fill)*.25;
 a=mix(a,1.,line*fill*k);
 pm+=vec3(.9,.12,.3)*exp(-e/.03)*(1.-fill)*broke*.7;
 // dissolve in
 float h=(o.y+1.1)/2.4+.07*sin(o.x*9.)*sin(o.z*11.+o.y*5.);
 float vis=smoothstep(h-.08,h+.02,body*1.3-.1);
 float rim=vis*(1.-vis)*4.;
 c=vec4(pm*vis+vec3(1.,.25,.2)*rim*.5,a*vis);}'''%tuple(ORG))
wp=ctx.program(vertex_shader='''#version 330
in vec3 p,n;in vec2 uv;in vec3 col;in vec2 ex;uniform mat4 mvp;uniform float sc,t,fade;uniform mat3 Rm;uniform vec3 C,Tr;uniform vec3 eye;out vec2 v;out vec3 cc,o;out float f;
void main(){v=uv;o=p;vec3 q=(Rm*(p-C)+C+Tr)*sc;vec3 V=normalize(eye-q);f=dot(Rm*n,V);
 float ap=smoothstep(ex.x,ex.x+.7,t);float born=exp(-pow((t-ex.x-.35)*3.,2.));float fl=t>ex.y?exp(-(t-ex.y)*1.8)*smoothstep(ex.y,ex.y+.2,t):0.;
 cc=col*(ap*(.9+.12*sin(t*2.+p.x*9.+p.y*7.))+born*1.2+fl*1.6)+vec3(1.,.7,.3)*fl*.5;cc*=fade;
 gl_Position=mvp*vec4(q,1);}''',fragment_shader='''#version 330
in vec2 v;in vec3 cc,o;in float f;uniform sampler2D a;uniform float back;uniform int cid;out vec4 c;
const vec3 S[14]=vec3[14]('''+SEED_GL+''');
void main(){vec3 p=o;p+=.014*sin(vec3(61.*o.y+37.*o.z,67.*o.z+41.*o.x,71.*o.x+43.*o.y))+.075*sin(vec3(7.*o.y+3.*o.z,8.*o.z+4.*o.x,7.5*o.x+2.*o.y))+.028*sin(vec3(23.*o.z+11.*o.y,21.*o.x+13.*o.z,25.*o.y+9.*o.x));
 float best=9.;int id=0;for(int i=0;i<14;i++){float d=distance(p,S[i]);if(d<best){best=d;id=i;}}if(id!=cid)discard;
 float s=back>.5?-f:f;if(s<0.)discard;float m=texture(a,v).r;if(m<.01)discard;
 float k=smoothstep(0.,.45,s)*(back>.5?.2:1.);m*=k;c=vec4(cc*m,m*.92);}''')
pp=ctx.program(vertex_shader='''#version 330
in vec3 p;in vec4 col;in float size;uniform mat4 mvp;uniform float focus;out vec4 cc;
void main(){gl_Position=mvp*vec4(p,1);float w=max(gl_Position.w,.3);float blur=abs(w-focus)*7.;
 float s=size*2300./w+blur;gl_PointSize=clamp(s,1.5,60.);cc=col*vec4(vec3(1),clamp(pow((size*2300./w+1.)/(s+1.),1.3),.12,1.));}''',
fragment_shader='''#version 330
in vec4 cc;out vec4 c;void main(){float r=length(gl_PointCoord-.5)*2.;float a=max(1.-r*r,0.);c=vec4(cc.rgb*a*a*cc.a,0.);}''')
vbo=ctx.buffer(np.concatenate([V,mn.reshape(-1,3)],1).astype('f4').tobytes())
vc=cell(V);NS=len(SEEDS)
hvs=[ctx.vertex_array(hp,[(vbo,'3f 3f','p','n')],ctx.buffer(q[(vc[q]==i).any(1)].astype('i4').tobytes())) for i in range(NS)]
def wvaos(layer):
    data,_,nw=layer;out=[];cells=cell(data[...,:3].reshape(-1,3).astype('f8')).reshape(nw,-1)
    for i in range(NS):
        m=np.where((cells==i).any(1))[0]
        if len(m)==0: out.append(None);continue
        ix=(one[None]+np.arange(len(m))[:,None]*NX*NY).astype('i4')
        out.append(ctx.vertex_array(wp,[(ctx.buffer(data[m].tobytes()),'3f 3f 2f 3f 2f','p','n','uv','col','ex')],ctx.buffer(ix.tobytes())))
    return out
W1,W2=wvaos(main),wvaos(indic)
CEN=SEEDS*.85
AX=norm(rng.normal(size=(NS,3)));ANG=rng.uniform(.35,.95,NS);OFF=norm(SEEDS)*rng.uniform(.24,.5,(NS,1))
def rod(a,th):
    K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]])
    return np.eye(3)+math.sin(th)*K+(1-math.cos(th))*K@K
def shards(t):
    k=1-ss(9.6,12.8,t)
    k*=1+.06*math.sin(t*1.3)
    Rs=[rod(AX[i],k*(ANG[i]+.18*math.sin(t*.7+i))) for i in range(NS)]
    Ts=[k*(OFF[i]+.04*np.array([math.sin(t+i),math.cos(t*.8+i*2),0])) for i in range(NS)]
    return k,Rs,Ts
# ---- particles
NP=16000
tgt=sample(NP)
# bias a third toward the silhouette outline
ang=np.linspace(0,2*np.pi,5000);ol=surf(np.stack([np.cos(ang),np.sin(ang),0*ang],1))
tgt[:5000]=ol+rng.normal(0,.008,(5000,3))
start=norm(rng.normal(size=(NP,3)))*rng.uniform(1.8,5,(NP,1));start[:,2]*=.6
t0=np.where(np.arange(NP)<5000,.7+rng.random(NP)*.35,1.5+rng.random(NP)*2.2)
pc=COL[rng.choice(4,NP,p=[.2,.25,.05,.5])];ps=rng.uniform(.004,.011,NP)
dust=rng.uniform(-3.5,3.5,(700,3));dust[:,1]*=1.8
cand=sample(40000);em=cand[edge(cand)<.025][:1400];emn=normal(em);ne=len(em)
eph=rng.random(ne)*6.28;erad=rng.uniform(1.35,1.9,ne);etl=rng.uniform(-.7,.8,ne)
def ss(a,b,x):
    x=np.clip((x-a)/(b-a),0,1);return x*x*(3-2*x)
BEATS=[.6,2.6,4.6,6.6,8.6,12.9,15.2,17.4,20.4,23.0]
def beat(t):
    v=0
    for b in BEATS:
        d=t-b
        if d>0: v+=math.exp(-((d-.1)/.08)**2)+.6*math.exp(-((d-.38)/.09)**2)
    return v
def particles(t,sc):
    k=1-ss(9.6,12.8,t)
    n=len(dust);p=dust+np.array([0,.04,0])*t
    tw=.55+.45*np.sin(t*5+eph*7)
    gp=(em+emn*(.03+.5*k*((eph/6.28)[:,None])))*sc
    al=ss(8,10,t)*tw
    return (np.vstack([p,gp]),np.vstack([np.tile([.8,.4,.35,.35],(n,1)),np.c_[np.tile([2.0,1.15,.4],(ne,1)),al*.8]]),
            np.r_[np.full(n,.008),np.full(ne,.01)])
# ---- floating words (become halo)
NF=110
fk=rng.integers(0,len(PH),NF);fk[:len(PH)]=range(len(PH))
src=sample(NF);srcn=normal(src);src[:,2]=np.abs(src[:,2])*np.sign(rng.random(NF)-.2);srcn=normal(src)
lift=15.3+rng.random(NF)*4
ha=np.arange(NF)/NF*2*np.pi;rng.shuffle(ha)
fcol=COL[rng.choice(4,NF,p=[.45,.3,.25,0])]
fh=rng.uniform(.045,.075,NF)
quad=np.array([0,1,2,0,2,3]);corn=np.array([[-.5,.5],[-.5,-.5],[.5,-.5],[.5,.5]])
fbuf=ctx.buffer(reserve=NF*4*13*4);fib=ctx.buffer((quad[None]+4*np.arange(NF)[:,None]).astype('i4').tobytes())
fv=ctx.vertex_array(wp,[(fbuf,'3f 3f 2f 3f 2f','p','n','uv','col','ex')],fib)
def floaters(t,eye,rt,up):
    go=ss(lift,lift+3.0,t);gather=ss(20.8+rng2,23.6+rng2,t)
    out=src+srcn*(go*(.35+.5*((ha*7)%1)))[:,None]+np.array([0,1,0])*(go*.25)[:,None]
    a=ha+(t-21)*.16
    ring=np.stack([1.42*np.cos(a),.08+1.55*np.sin(a)*.98+.05*np.sin(5*a),.25*np.sin(a*3)-.1],1)
    ring[:,0]*=.93+.14*((ha*13)%1)
    p=out*(1-gather[:,None])+ring*gather[:,None]
    al=ss(lift,lift+.6,t)*(1-.25*go*(1-gather))
    d=np.zeros((NF,4,13),'f4')
    for i in range(NF):
        u=UV[fk[i]];h=fh[i]*(u[5]/110)**.5;w=h*u[4]
        d[i,:,:3]=p[i]+rt*corn[:,0:1]*w+up*corn[:,1:]*h
        d[i,:,3:6]=norm(eye-p[i])
        d[i,:,6]=np.where(corn[:,0]<0,u[0],u[2]);d[i,:,7]=np.where(corn[:,1]>0,u[1],u[3])
        d[i,:,8:11]=fcol[i]*al[i]*(1.1+.9*go[i]*(1-gather[i]));d[i,:,11]=-9;d[i,:,12]=99
    fbuf.write(d.tobytes())
rng2=rng.random(NF)*.8
# ---- camera
def key(t,ks):
    xs,ys=zip(*ks);i=max(0,min(len(xs)-2,np.searchsorted(xs,t,'right')-1))
    f=ss(xs[i],xs[i+1],t);return ys[i]*(1-f)+ys[i+1]*f
def camera(t):
    dist=key(t,[(0,9.5),(5,8.8),(9.5,8.8),(13,7.2),(14.2,7.2),(16,3.9),(18.6,3.6),(20.4,7.8),(24,8.2)])
    az=math.radians(key(t,[(0,-24),(5,12),(10,-14),(13,0),(14.2,0),(18.8,14),(20.6,0),(24,-4)]))
    el=math.radians(key(t,[(0,8),(6,-5),(12,3),(16,5),(20,0),(24,0)]))
    tg=np.array([0,key(t,[(0,-.18),(14.2,-.18),(16,.05),(18.6,.05),(20.4,-.2)]),0])
    eye=tg+dist*np.array([math.sin(az)*math.cos(el),math.sin(el),math.cos(az)*math.cos(el)])
    f=norm(tg-eye);r=norm(np.cross(f,[0,1,0]));u=np.cross(r,f)
    view=np.eye(4);view[0,:3]=r;view[1,:3]=u;view[2,:3]=-f;view[:3,3]=-view[:3,:3]@eye
    fy=1/math.tan(math.radians(37)/2);n_,fa=.3,40
    pr=np.array([[fy*H/W,0,0,0],[0,fy,0,0],[0,0,(fa+n_)/(n_-fa),2*fa*n_/(n_-fa)],[0,0,-1,0]])
    return (pr@view).astype('f4'),eye,r,u,dist
yy,xx=np.mgrid[0:H//4,0:W//4].astype('f4')*4
def render(i):
    t=i/FPS;mvp,eye,rt,up,dist=camera(t);b=beat(t)
    sc=1+.028*b*ss(12,13,t)
    ms_fbo.use();ctx.clear(0,0,0,0,depth=1.0)
    ctx.enable(moderngl.BLEND);ctx.blend_func=(moderngl.ONE,moderngl.ONE_MINUS_SRC_ALPHA)
    k,Rs,Ts=shards(t)
    for pr in (hp,wp):
        pr['mvp'].write(mvp.T.tobytes());pr['sc'].value=float(sc);pr['eye'].value=tuple(eye)
    hp['t'].value=float(t);wp['t'].value=float(t)
    hp['body'].value=float(.75+.25*ss(0,1.5,t));hp['beat'].value=float(b);hp['broke'].value=float(min(k,1));tex.use(0)
    order=np.argsort([-np.linalg.norm(CEN[i]+Ts[i]-eye) for i in range(NS)])
    z=ss(14.4,16,t)*(1-ss(18.8,20.2,t))
    def place(pr,i):
        pr['Rm'].write(Rs[i].T.astype('f4').tobytes());pr['C'].value=tuple(CEN[i]);pr['Tr'].value=tuple(Ts[i])
    def words_(i,back):
        wp['back'].value=back;wp['cid'].value=int(i);place(wp,i);ms_fbo.depth_mask=False
        for layer,f in ((W1,1-z*.93),(W2,z)):
            if layer[i] is not None and f>0: wp['fade'].value=float(f);layer[i].render()
        ms_fbo.depth_mask=True
    ctx.enable(moderngl.DEPTH_TEST|moderngl.CULL_FACE);ctx.depth_func='<='
    for back,face in ((1,'front'),(0,'back')):
        for i in order:
            ctx.enable(moderngl.CULL_FACE);ctx.cull_face=face;hp['back'].value=back;hp['cid'].value=int(i);place(hp,i);hvs[i].render()
            ctx.disable(moderngl.CULL_FACE);words_(i,back)
    p,c,s=particles(t,sc)
    buf=ctx.buffer(np.c_[p,c,s].astype('f4').tobytes());va=ctx.vertex_array(pp,[(buf,'3f 4f 1f','p','col','size')])
    pp['mvp'].write(mvp.T.tobytes());pp['focus'].value=float(dist-.5)
    ctx.enable(moderngl.PROGRAM_POINT_SIZE);ctx.blend_func=(moderngl.ONE,moderngl.ONE);ms_fbo.depth_mask=False
    va.render(moderngl.POINTS);ms_fbo.depth_mask=True;va.release();buf.release()
    ctx.copy_framebuffer(res,ms_fbo)
    img=np.frombuffer(res.read(components=3,dtype='f2'),'f2').reshape(H,W,3)[::-1].astype('f4')
    # bloom + volumetric haze
    q4=cv2.resize(img,(W//4,H//4),interpolation=cv2.INTER_AREA)
    br=np.maximum(q4-.38,0)
    glow=cv2.GaussianBlur(br,(0,0),3)*.6+cv2.GaussianBlur(br,(0,0),14)*.55
    low=cv2.resize(q4,(W//16,H//16),interpolation=cv2.INTER_AREA)
    glow+=cv2.resize(cv2.GaussianBlur(low,(0,0),9),(W//4,H//4))*.28
    # projected centre
    cl=mvp@np.array([0,.06,0,1]);cx=(cl[0]/cl[3]*.5+.5)*W;cy=(.5-cl[1]/cl[3]*.5)*H
    r=np.hypot(xx-cx,yy-cy)
    for t_,col,amp,sp in [(12.85,(1,.62,.3),1.4,560),(23.0,(1,.3,.3),.6,520)]:
        d=t-t_
        if 0<d<2:
            ring=np.exp(-((r-sp*d)/(14+50*d))**2)*amp*math.exp(-d*1.6)
            glow+=(ring[...,None]*np.array(col)).astype('f4')
    img+=cv2.resize(glow.astype('f4'),(W,H))
    img*=1+.1*b*ss(12,13,t)+.25*math.exp(-((t-12.9)/.35)**2)
    img=np.where(img<.75,img,.75+.25*(1-np.exp(-(img-.75)/.35)))
    img*=1-ss(23.55,23.97,t)
    img+=(rng.random((H,W,1),dtype='f4')-.5)/255*1.5*(1-ss(23.6,23.9,t))
    return (np.clip(img,0,1)*255+.5).astype('u1')
# ---- title, captions and typing code window
MONO=fontfile('jetbrains-mono','400Regular')
fc=ImageFont.truetype(MONO,25);fs=ImageFont.truetype(MONO,20)
ft=F('cormorant-garamond',s=72);fq=F('cormorant-garamond','500Medium_Italic',44);fh=F('cormorant-garamond',s=32)
CODE='''// sorry glass heart
BEGIN apology

  heart   <- shattered_glass(pieces: 14)
  words   <- "I'm sorry" IN 29 languages
  counter <- 0

  FOR EACH word IN words DO
      engrave word ON heart.surface
      counter <- counter + 1
  END FOR

  FOR EACH crack IN heart DO
      pour liquid_gold INTO crack
      glow(crack, warm)
  END FOR

  WHILE heart.is_broken DO
      move pieces CLOSER
      forgive(a_little_more)
  END WHILE

  heartbeat(once)
  shockwave(colour: gold)

  ZOOM INTO words
  READ EACH apology SLOWLY

  IF apology.is_sincere THEN
      heart <- healed_with_gold
  END IF

END apology'''
LINES=CODE.split('\n');TOTAL=len(CODE)
KW={'BEGIN','END','FOR','EACH','IN','DO','WHILE','IF','THEN','ZOOM','INTO','READ','ON'}
def toks(line):
    if line.strip().startswith('//'): return [(line,(106,153,85))]
    out=[]
    for m in re.finditer(r'"[^"]*"?|\w+\'?\w*|<-|\s+|.',line):
        s=m.group();c=(212,212,212)
        if s[0]=='"': c=(206,145,120)
        elif s in KW: c=(197,134,192)
        elif s=='<-': c=(86,156,214)
        elif s.isdigit(): c=(181,206,168)
        elif line[m.end():m.end()+1]=='(': c=(220,220,170)
        elif s.isidentifier(): c=(156,220,254)
        out.append((s,c))
    return out
X0,Y0,X1,Y1=24,1368,1056,1890
def editor(d,t):
    d.rounded_rectangle((X0,Y0,X1,Y1),18,fill=(30,30,30),outline=(70,60,62),width=2)
    for i,c in enumerate([(255,95,86),(255,189,46),(39,201,63)]): d.ellipse((X0+20+i*28,Y0+15,X0+36+i*28,Y0+31),fill=c)
    d.text((540,Y0+23),'sorry_glass_heart — Visual Studio Code',font=fs,fill=(170,170,170),anchor='mm')
    d.rectangle((X0+2,Y0+46,X1-2,Y0+86),fill=(37,37,38));d.rectangle((X0+2,Y0+46,X0+330,Y0+86),fill=(30,30,30))
    d.rectangle((X0+2,Y0+46,X0+330,Y0+49),fill=(215,60,80))
    d.text((X0+24,Y0+67),'sorry_heart.pseudo',font=fs,fill=(235,235,235),anchor='lm')
    n=int(TOTAL*min(max((t-.4)/21.0,0),1))
    typed=CODE[:n].split('\n');cur=len(typed)-1
    first=max(0,cur-10)
    for row,i in enumerate(range(first,len(typed))):
        y=Y0+100+row*35
        if i==cur: d.rectangle((X0+2,y-3,X1-2,y+31),fill=(42,42,44))
        d.text((X0+58,y),str(i+1),font=fc,fill=(133,133,133),anchor='ra')
        x=X0+80
        # colour from the full line, so words keep one colour while being typed
        left=len(typed[i])
        for s,c in toks(LINES[i]):
            if left<=0: break
            part=s[:left];left-=len(s);d.text((x,y),part,font=fc,fill=c);x+=d.textlength(part,font=fc)
        if i==cur and (n<TOTAL or int(t*2)%2==0): d.rectangle((x+1,y+1,x+4,y+28),fill=(240,240,240))
    d.rectangle((X0+2,Y1-34,X1-2,Y1-12),fill=(122,30,48));d.rounded_rectangle((X0+2,Y1-34,X1-2,Y1-2),16,fill=(122,30,48))
    d.text((X0+20,Y1-18),'● typing' if n<TOTAL else '✓ healed',font=fs,fill=(255,235,230),anchor='lm')
    d.text((X1-20,Y1-18),f'Ln {cur+1}, Col {len(typed[-1])+1}   Pseudocode',font=fs,fill=(255,235,230),anchor='rm')
def fade(t,a,z): return float(ss(a,a+.6,t)*(1-ss(z-.5,z,t)))
TOPSHADE=(1-.85*np.clip((230-np.arange(1920))/110,0,1)).astype('f4')[:,None,None]
TOPSHADE=TOPSHADE*(1-.72*np.clip((np.arange(1920)-1150)/110,0,1)).astype('f4')[:,None,None]
def compose(i):
    t=i/FPS;raw=render(i)
    im=np.zeros_like(raw);im[:-80]=raw[80:]
    im=Image.fromarray((im*TOPSHADE).astype('u1'))
    o=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(o)
    d.text((540,88),'Sorry Glass Heart',font=ft,fill=(255,224,170,255),anchor='mm',stroke_width=1,stroke_fill=(120,30,40,255))
    k=float(ss(0,13,t))
    d.text((540,150),f'{int(COUNT*k):,} apologies  ·  {int(round(NL*k))} languages',font=fh,fill=(215,165,120,255),anchor='mm')
    for a,z,lines in [(.3,8.4,["I said “I’m sorry” in every","language I could find…"]),(8.4,19.6,["…until every crack","turned to gold."]),(19.8,30,["An apology won’t erase the crack.","It can fill it with gold."])]:
        al=int(255*fade(t,a,z))
        for j,l in enumerate(lines):
            if al: d.text((540,1262+j*52),l,font=fq,fill=(255,235,210,al),anchor='mm',stroke_width=3,stroke_fill=(20,0,4,al))
    al=int(255*fade(t,21.2,30))
    if al: d.text((540,1198),'Comment “SORRY”',font=fh,fill=(255,235,210,al),anchor='mm')
    editor(d,t)
    im.paste(o,(0,0),o)
    out=np.array(im,'f4')*float(1-ss(23.55,23.97,t))
    return out.astype('u1')

# ---- sound
def soundtrack():
    sr=44100;t=np.arange(24*sr)/sr;x=np.zeros_like(t)
    def env(a,b,f=1.5): return np.clip((t-a)/f,0,1)*np.clip((b-t)/f,0,1)
    for a,b,ch in [(0,8.5,[110,164.8,261.6]),(7.5,15.5,[87.3,174.6,220,329.6]),(14,20.5,[130.8,196,329.6,392]),(19.5,24,[110,220,277.2,329.6])]:
        for f in ch:
            x+=env(a,b)*.035*(np.sin(2*np.pi*f*t)+np.sin(2*np.pi*f*1.004*t)+.25*np.sin(4*np.pi*f*t))
    for b in [.6,2.6,4.6,6.6,8.6,12.9,15.2,17.4,20.4,23.0]:
        for o,g in [(.1,.55),(.38,.35)]:
            d=np.clip(t-b-o+.04,0,None);x+=g*np.sin(2*np.pi*(48*d+1.2*(1-np.exp(-d*25))))*np.exp(-d*14)*(d>0)
    for b,f in [(0.5,659),(8.3,784),(12.9,988),(14.5,698),(20.1,659)]:
        d=np.clip(t-b,0,None);x+=.06*(np.sin(2*np.pi*f*d)+.4*np.sin(2*np.pi*f*2.01*d))*np.exp(-d*1.6)*np.clip(d*80,0,1)
    x*=np.clip((24-t)/1.0,0,1);x=x/np.abs(x).max()*.85
    w=wave.open('audio.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes((x*32767).astype('<i2').tobytes());w.close()
# ---- run
if len(sys.argv)>1 and sys.argv[1]=='still':
    for x in sys.argv[2:]: Image.fromarray(compose(int(float(x)*FPS))).save(f'still_{x}.png')
else:
    soundtrack()
    ff=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','audio.wav',
        '-c:v','libx264','-preset','medium','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart','sorry_glass_heart.mp4'],stdin=subprocess.PIPE)
    n=int(DUR*FPS);start=time.time()
    for i in range(n):
        ff.stdin.write(compose(i).tobytes())
        if i%30==0: print(f'frame {i}/{n}  ({time.time()-start:.0f} s)',flush=True)
    ff.stdin.close()
    if ff.wait()!=0: sys.exit('ffmpeg failed')
    os.remove('audio.wav')
    print('done: sorry_glass_heart.mp4')
