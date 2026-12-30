"""Turns the frames of gif.mjs into a looping GIF whose view follows the parts and ends with the finished model in the middle.
  uv run --with numpy --with pillow python scripts/gif.py <frames folder> <file.gif>"""
import subprocess,sys,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
W,H,FPS,EDGE,MAX=800,800,20,1.12,2_900_000   # Printables took 2.9 MB
def box(im):
    a=np.asarray(im).astype(int);hit=np.abs(a-a[2,2]).max(2)>10;y,x=np.where(hit.any(1))[0],np.where(hit.any(0))[0]
    return (x[0],y[0],x[-1]+1,y[-1]+1) if len(x) else None
def main(src,dst):
    shots=[Image.open(f).convert('RGB') for f in sorted(Path(src).glob('*.png'))];boxes=[box(s) for s in shots]
    while boxes and boxes[-1] is None:boxes.pop();shots.pop()          # the last frame can be blank
    assert boxes and all(boxes),'empty frame';n=len(shots);B=np.array(boxes,float)
    # Smooth outer hull: every view holds all parts, and nothing jumps.
    k=FPS//2;pad=np.pad(B,((k,k),(0,0)),'edge');lo=np.array([pad[i:i+2*k+1].min(0) for i in range(n)]);hi=np.array([pad[i:i+2*k+1].max(0) for i in range(n)])
    hull=np.c_[lo[:,:2],hi[:,2:]];hull=np.vstack([hull]+[B[-1:]]*(2*k));q=np.pad(hull,((k,k),(0,0)),'edge');view=np.array([q[i:i+2*k+1].mean(0) for i in range(len(hull))]);view[-1]=B[-1]
    with tempfile.TemporaryDirectory() as t:
        for i,v in enumerate(view):
            j=min(i,n-1);w=EDGE*max(v[2]-v[0],(v[3]-v[1])*W/H);cx,cy=(v[0]+v[2])/2,(v[1]+v[3])/2
            b=B[j];w=max(w,2*(cx-b[0]),2*(b[2]-cx),2*(cy-b[1])*W/H,2*(b[3]-cy)*W/H);h=w*H/W;a=[cx-w/2,cy-h/2,cx+w/2,cy+h/2]
            im=shots[j];p=int(max(0,-a[0],-a[1],a[2]-im.width,a[3]-im.height))+2;big=Image.new('RGB',(im.width+2*p,im.height+2*p),im.getpixel((2,2)));big.paste(im,(p,p))
            big.resize((W,H),Image.LANCZOS,box=[c+p for c in a]).save(f'{t}/{i:04d}.png')
        end=box(Image.open(f'{t}/{len(view)-1:04d}.png'));off=max(abs(end[0]+end[2]-W),abs(end[1]+end[3]-H))/2;assert off<8,f'ends {off} px off the middle'
        tries=[(800,48),(800,24),(640,32),(640,16),(520,24),(400,24)]
        run=[subprocess.Popen(['ffmpeg','-v','error','-y','-threads','2','-framerate',str(FPS),'-i',f'{t}/%04d.png','-vf',f'scale={w}:-1:flags=lanczos,tpad=stop_mode=clone:stop_duration=2.5,split[a][b];[a]palettegen=max_colors={c}:stats_mode=full[p];[b][p]paletteuse=dither=none:diff_mode=rectangle','-loop','0',f'{t}/{k}.gif']) for k,(w,c) in enumerate(tries)]
        assert not any(q.wait() for q in run),'ffmpeg failed'
        fits=[k for k in range(len(tries)) if Path(f'{t}/{k}.gif').stat().st_size<=MAX];assert fits,f'larger than {MAX} bytes in every size'
        Path(dst).write_bytes(Path(f'{t}/{fits[0]}.gif').read_bytes());print('width, colors',tries[fits[0]])
    print(dst,len(view),'frames',Path(dst).stat().st_size,'bytes, ends in the middle')
if __name__=='__main__':main(*sys.argv[1:])
