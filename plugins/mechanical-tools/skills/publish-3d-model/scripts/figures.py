"""Helpers for the pictures of a listing: sizes to measure, parts on the bed, assembly steps. Import them from a small script per project:

  import sys; sys.path.insert(0, r'<skill>/scripts'); from figures import *
  m = load('Base.stl'); im, d = sheet('What to measure', 'mm')
  on = panel(im, (60,140), (1100,900), [(m, TEAL)], eye=FRONT)         # on(x,y,z) gives the place on the sheet
  dim(d, on(0,0,0), on(56,0,0), 'BoardL 56 mm', off=70); save(im, 'measure.jpg')

Needs `uv run --with pyvista --with trimesh --with scipy --with pillow`. Letters are 44 px or more on a 2000 px sheet, so that they can be read on a phone."""
import numpy as np,pyvista as pv,trimesh as tm
from PIL import Image,ImageDraw,ImageFont
pv.OFF_SCREEN=True
INK,TEAL,GREY,RED,PAPER='#213848','#1A7678','#96A0A8','#B3401F','#F9FAF8'
COLORS=['#42546A','#1A7678','#DF882B','#7A8F55','#8C5A78']
ISO,FRONT,TOP=(-.55,-.72,.5),(0,-1,0),(0,-.0001,1)
def load(p):return tm.load(p)
def moved(m,by=(0,0,0),turn=None):
    """A copy, turned by (degrees, axis) and then moved."""
    m=m.copy()
    if turn:m.apply_transform(tm.transformations.rotation_matrix(np.radians(turn[0]),turn[1]))
    m.apply_translation(by);return m
def font(s,b=False):return ImageFont.truetype('C:/Windows/Fonts/segoeui'+('b' if b else '')+'.ttf',s)
def text(d,x,y,s,size=46,bold=False,fill=INK,anchor='lm'):
    assert size>=44,'too small for a phone';d.text((x,y),s,font=font(size,bold),fill=fill,anchor=anchor)
def sheet(title,note='',size=(2000,1500)):
    im=Image.new('RGB',size,PAPER);d=ImageDraw.Draw(im);text(d,60,76,title,64,True,TEAL)
    if note:text(d,size[0]-60,76,note,44,fill=INK,anchor='rm')
    return im,d
def panel(im,at,wh,parts,eye=ISO,scale=None,center=None):
    """Draws [(mesh, color), …] with parallel projection. Returns the function from model mm to sheet px."""
    pts=np.vstack([m.vertices for m,_ in parts]);z=np.array(eye,float);z/=np.linalg.norm(z);x=np.cross([0,0,1],z);x/=np.linalg.norm(x);M=np.array([x,np.cross(z,x),z])
    q=pts@M.T;c=(q.min(0)+q.max(0))/2 if center is None else M@np.array(center,float);span=(q.max(0)-q.min(0))[:2]
    scale=scale or .86*min(wh[0]/span[0],wh[1]/span[1]);f=c@M;far=np.ptp(pts,0).max()*4+10
    p=pv.Plotter(off_screen=True,window_size=[w*2 for w in wh]);p.set_background(PAPER)
    for m,col in parts:
        s=pv.wrap(m);p.add_mesh(s,color=col,ambient=.35,diffuse=.7,smooth_shading=False)
        e=s.extract_feature_edges(30,boundary_edges=False,manifold_edges=False,non_manifold_edges=False)
        if e.n_points:p.add_mesh(e,color=INK,line_width=2)
    p.enable_parallel_projection();p.camera.focal_point=f;p.camera.position=f+z*far;p.camera.up=M[1];p.camera.parallel_scale=wh[1]/2/scale;p.camera.clipping_range=(.1,far*3)
    im.paste(Image.fromarray(p.screenshot(return_img=True)).resize(wh,Image.LANCZOS),at);p.close()
    def on(*v):w=M@np.array(v,float)-c;return at[0]+wh[0]/2+w[0]*scale,at[1]+wh[1]/2-w[1]*scale
    on.scale=scale;return on
def head(d,tip,u,size=26):
    n=np.array([-u[1],u[0]]);d.polygon([tuple(tip),tuple(tip-u*size+n*size*.45),tuple(tip-u*size-n*size*.45)],fill=RED)
def dim(d,a,b,label,off=70,at=None):
    """Size line between two sheet points, off px to the right-hand side of a to b. Short ones get their arrows from outside."""
    a,b=np.array(a,float),np.array(b,float);u=(b-a)/np.linalg.norm(b-a);n=np.array([-u[1],u[0]])*np.sign(off or 1);p,q=a+n*abs(off),b+n*abs(off)
    for s,e in((a,p),(b,q)):d.line((*s,*(e+n*12)),fill=RED,width=3)
    if np.linalg.norm(q-p)<80:
        for tip,s in((p,-1),(q,1)):d.line((*(tip+s*u*62),*tip),fill=RED,width=6);head(d,tip,-s*u)
    else:d.line((*p,*q),fill=RED,width=6);head(d,q,u);head(d,p,-u)
    x,y=(p+q)/2+n*50 if at is None else at;side=abs(n[0])>.5
    text(d,x,y,label,54,True,RED,('lm' if n[0]>0 else 'rm') if side else 'mm')
def arrow(d,*pts):
    """The way a part goes in, through these sheet points."""
    pts=[np.array(p,float) for p in pts];u=(pts[-1]-pts[-2])/np.linalg.norm(pts[-1]-pts[-2]);d.line([tuple(p) for p in pts[:-1]]+[tuple(pts[-1]-u*30)],fill=RED,width=10,joint='curve');head(d,pts[-1],u,44)
def step(d,n,x,y,s):d.ellipse((x,y-35,x+70,y+35),fill=TEAL);text(d,x+35,y-2,str(n),46,True,'white','mm');text(d,x+90,y,s,44,True)
def bed(parts,gap=12):
    """[(mesh as it is in the file, name)] side by side on z=0. Returns meshes for panel() and the middle of the front edge of each."""
    out,labels,x=[],[],0
    for i,(m,name) in enumerate(parts):
        lo,hi=m.bounds;q=moved(m,(x-lo[0],-(lo[1]+hi[1])/2,-lo[2]));out.append((q,COLORS[i%5]));labels.append((name,((x+x+hi[0]-lo[0])/2,q.bounds[0][1],0)));x+=hi[0]-lo[0]+gap
    return out,labels
def save(im,name):im.save(name,quality=92,optimize=True);print(name,im.size)
