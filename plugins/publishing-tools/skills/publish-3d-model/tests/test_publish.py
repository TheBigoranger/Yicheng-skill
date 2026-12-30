"""Runs `release.py site` for real, but against a local bare repository and a stand-in for the Raspberry Pi. No network.
  uv run <same packages as release.py> python tests/test_publish.py <good release>/Printables      (a copy whose site has no remote)"""
import json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
import release
D=Path(sys.argv[1]).resolve();S=D/'build/site';real=release.sh;git=lambda *a,d=S:real('git',*a,cwd=d).stdout.strip()
if git('remote'):sys.exit('use a copy of the release whose site has no remote')
bash=str(Path(git('--exec-path')).parents[2]/'bin/bash.exe') if os.name=='nt' else 'bash'   # not the bash of WSL
T=Path(tempfile.mkdtemp());origin=(T/'origin.git').as_posix();pi=(T/'pi').as_posix();base=git('rev-parse','HEAD');url='https://www.printables.com/model/1-a'
real('git','clone','-q','--bare',str(S),origin);real('git','update-ref','refs/heads/main',base,cwd=origin);real('git','symbolic-ref','HEAD','refs/heads/main',cwd=origin)
real('git','clone','-q','-c','core.autocrlf=false',origin,pi)
# tmux of the Pi: runs what is typed and shows it
(T/'tmux').write_text(f'#!/bin/bash\ncase $1 in display) echo ${{PANE:-bash}};; send-keys) eval "$4" > "{T.as_posix()}/screen" 2>&1;; capture-pane) cat "{T.as_posix()}/screen";; esac\n',newline='\n');os.chmod(T/'tmux',0o755)
release.CONFIG.update(pi={'host':'pi','dir':pi,'tmux':'deploy'});env={**os.environ};served=lambda:real('git','rev-parse','main',cwd=origin).stdout.strip()
def sh(*a,**k):
    if a[0]=='ssh':return subprocess.run([bash,'-c',f'export PATH="$(cygpath "{T.as_posix()}" 2>/dev/null || echo "{T.as_posix()}"):$PATH"; clear(){{ :; }}; {a[-1]}'],capture_output=True,text=True,env=env)
    if a[0]=='node' and str(a[1]).endswith('pages.mjs'):return subprocess.CompletedProcess(a,0,'pages skipped','')
    return real(*a,**k)
release.sh=sh
def online(path):   # what the live site would serve from the pushed commit
    if path.endswith('/'):d=release.Release(D).data();return STALE or ' '.join(v[l]['description'] for v in d.values() for l in('en','zh')).encode()+url.encode()+(S/'dist'/path/'index.html').read_bytes()
    return subprocess.run(['git','show',f'main:public/{path}'],cwd=origin,capture_output=True).stdout
STALE=b'';release.online=online;R=release.Release
def expect(name,ok):print('ok    ' if ok else 'FAILED',name);bad.append(name) if not ok else None
def stops(f,word):
    try:r=f();return bool(r) and word in str(word)
    except SystemExit as x:return word in str(x)
bad=[];files=('approval.json','preview.json','ledger.json');clear=lambda:[(D/'build'/f).unlink(missing_ok=True) for f in files]
stamps={f:(D/'build'/f).read_bytes() for f in(*files,'site-test.json') if (D/'build'/f).exists()}
en=S/'src/data/3Dmodels.ts';keep=en.read_bytes();J=D/'release.json';plan=J.read_bytes()
try:
    git('remote','add','origin',origin);clear();J.write_text(json.dumps({**json.loads(plan),'printables':None}),encoding='utf-8')   # a model without a listing
    pend=keep.decode();r=R(D);old=[l['url'] for v in r.data().values() for l in v['en']['modelLinks'] if 'printables.com' in l['url']][0]
    en.write_bytes(pend.replace(old,release.PENDING).encode())
    expect('no yes, no push',stops(R(D).push,'NOT APPROVED') and served()==base)
    x=R(D);x.store('site-test.json',{'state':x.site_state(),'failed':[]});x.store('preview.json',x.shown());x.approve('可以')
    expect('no push before the listing is live',stops(x.push,'Printables first') and served()==base)
    x.live(url)
    stl=next((S/'public/3Dmodels').glob('F401*.STL'),None) or next(f for f in (S/f for f in x.changed()) if f.suffix.lower()=='.stl');good=stl.read_bytes();test=R.test
    def sly(s):stl.write_bytes(b'10.0.0.37'+good[9:]);return 0   # a build step that changes an approved file
    R.test=sly;expect('a file that the tests changed is not pushed',stops(R(D).push,'not what he saw') and served()==base);R.test=test;stl.write_bytes(good);git('reset','-q');en.write_bytes(pend.replace(old,release.PENDING).encode())
    stl.write_bytes(good+b' ');git('add','-A');git('-c','user.name=a','-c','user.email=a@example.com','commit','-qm',x.r['site']['commit']);x.note(commit=git('rev-parse','HEAD'))
    expect('a commit that he did not see is not pushed, whatever the ledger says',stops(R(D).push,'not what he saw') and served()==base)
    git('reset','-q','--soft',base);git('reset','-q');stl.write_bytes(good);L=x.load('ledger.json');L.pop('commit');x.store('ledger.json',L)
    x=R(D);out=x.push();new=x.load('ledger.json').get('commit')
    expect('pushed, one commit on top',served()==new!=base and git('rev-parse',new+'~1')==base)
    expect('the address is filled in',release.PENDING not in en.read_text(encoding='utf-8') and url in en.read_text(encoding='utf-8'))
    expect('the Raspberry Pi has the same commit',not out and git('rev-parse','HEAD',d=pi)==new)
    y=R(D);STALE=y.english().encode()+url.encode()+' '.join(v['zh']['description'] for v in y.data().values()).encode();release.range=lambda *a:range(2);release.time.sleep=lambda t:None
    expect('an old page with the same words is not taken for the new one',stops(y.push,'still shows the old data'));STALE=b'';del release.range
    (D/'build/approval.json').rename(D/'build/a');expect('no yes, no push, even with a commit in the ledger',stops(R(D).push,'NOT APPROVED'));(D/'build/a').rename(D/'build/approval.json')
    y=R(D);y.push();expect('a second run changes nothing',served()==new and y.load('ledger.json')['commit']==new)
    # someone else pushes while the Pi waits: it must get the commit he approved, not the newer one
    real('git','reset','-q','--hard',base,cwd=pi);other=(T/'other').as_posix();real('git','clone','-q',origin,other);(Path(other)/'x.txt').write_text('x');git('add','-A',d=other);git('-c','user.name=a','-c','user.email=a@example.com','commit','-qm','x',d=other);git('push','-q','origin','HEAD:main',d=other)
    real_push=release.sh;release.sh=lambda *a,**k:subprocess.CompletedProcess(a,0,'','') if a[:2]==('git','push') else real_push(*a,**k)
    y=R(D);y.push();expect('the Pi gets the approved commit, and the newer one is reported',git('rev-parse','HEAD',d=pi)==new and any('someone pushed' in b for _,b in y.bad));release.sh=real_push;real('git','update-ref','refs/heads/main',new,cwd=origin)
    (Path(pi)/'README.md').write_text('changed');y=R(D);y.push();expect('uncommitted changes on the Pi are reported',any('DIRTY' in b for _,b in y.bad));git('checkout','--','README.md',d=pi)
    env['PANE']='sudo';y=R(D);y.push();expect('a missing session is reported',any('NO SESSION' in b for _,b in y.bad))
finally:
    git('reset','-q','--soft',base);git('reset','-q');en.write_bytes(keep);J.write_bytes(plan);git('remote','remove','origin');clear();[(D/'build'/f).write_bytes(b) for f,b in stamps.items()];shutil.rmtree(T,ignore_errors=True)
print(len(bad),'failed');sys.exit(bool(bad))
