"""Finds and removes personal data in files that go public.
  privacy.py scan  <file or folder>... [--word W]...   exit 1 on a hit
  privacy.py scrub <in.SLDPRT> <out.SLDPRT> [--word W]...      names, paths and the author fields become filler
  privacy.py scrub <in.stl> <out.stl>                          empties the header, where programs write names and paths
Needs pillow for pictures."""
import ipaddress,argparse,json,os,re,struct,sys,zlib
from pathlib import Path
# Personal, so it stays outside the repository. PUBLISH_3D_CONFIG names another file.
CONFIG_FILE=Path(os.environ.get('PUBLISH_3D_CONFIG') or Path.home()/'.config/publish-3d-model/config.json')
if not CONFIG_FILE.is_file():raise SystemExit(f'{CONFIG_FILE} is missing: copy config.example.json there and fill it in')
CONFIG=json.loads(CONFIG_FILE.read_text(encoding='utf-8-sig'))
PICTURES={'.jpg','.jpeg','.png','.gif','.webp'}
PUBLIC=PICTURES|{'.stl','.sldprt'}
TEXT=rb'[ !#-)+-;=@-\[\]-{}~\\]'  # printable, and allowed in a path
SAFE_PATH=rb'c:\\(?:(?:windows(?:\\system32)?\\?|_[-_~]*(?:\\color\.p2m)?)(?!'+TEXT+rb'|[\x80-\xff]))'  # C:\_filler is what scrub leaves; the stock appearance keeps its name
SAFE=re.compile(r'(?i)c:\\(?:windows(?:\\system32)?\\?|_[-_~]*(?:\\color\.p2m)?)$')   # the same for a decoded string
ELSE=rb'(?<![a-z])[a-z]:/(?!/)'+TEXT+rb'{2,}/'+TEXT+rb'{3,}|(?<![\w\\)])\\\\[a-z0-9][\w.-]{1,}\\(?:[\w$. -]{2,}|(?:[\xe1-\xed][\x80-\xbf]{2}){2})|/(?:home|users)/[\w.-]{2,}|(?<![a-z])(?!'+SAFE_PATH+rb')[a-z]:[\\/][^\0-\x1f:]{0,40}?(?:[\xe1-\xed][\x80-\xbf]{2}){2}'   # D:/, a network share, other systems
PATH=rb'(?<![a-z])(?!'+SAFE_PATH+rb')[a-z]:\\'+TEXT+rb'{8,}|'+ELSE
# In UTF-16 a drive letter is no accident, so the rest may be short and may be Chinese.
PAIR=rb'(?:(?:'+TEXT+rb'|[\xa0-\xff])\x00|[\x00-\xff][\x2e-\x9f])'
WIDE_PATH=rb'(?:(?<![a-z]\x00)[a-z]\x00:\x00[\\/]\x00(?!/)|(?<![\w\\)]\x00)(?:\\\x00){2}(?:(?!\\\x00)'+PAIR+rb'){2,}\\\x00)'+PAIR+rb'{2,}'
# shortcut: a one-byte path that turns Chinese within 8 letters is not found; add its folder name with --word if one ever shows up

MAIL=rb'(?<![\w.+-])[\w.+-]+@(?:[a-z0-9-]+\.)*[a-z0-9-]{2,}\.(?:com|org|net|edu|gov|info|biz|design|studio|online|cloud|email|tech|site|store|page|name|pro|xyz|app|dev|me|io|ai|co|cc|tv|cn|tw|hk|jp|kr|sg|in|us|ca|uk|eu|de|fr|nl|se|ch|at|es|it|pl|ru|br|au|nz)(?!\w)'   # any ending would also fit names such as Sketch1@Lid.Part

# Any script, only to find: too greedy to cut with.
WIDE_ANY=rb'(?:(?<![a-z]\x00)[a-z]\x00:\x00[\\/]\x00(?!/)|(?<![\w\\)]\x00)(?:\\\x00){2}(?:(?!\\\x00)'+PAIR+rb'){2,}\\\x00)(?:[ -\xff]\x00|[\x00-\xff][\x01-\xdf]){2,}'

def strings(r):
    """SolidWorks' own strings, ff fe ff and their length: (start, end, text)."""
    i=0
    while(i:=r.find(b'\xff\xfe\xff',i))>=0 and i+4<=len(r):
        n,a=r[i+3],i+4
        if n==255:n,a=int.from_bytes(r[a:a+2],'little'),a+2
        if a+2*n<=len(r):yield a,a+2*n,r[a:a+2*n].decode('utf-16-le','replace')
        i+=3
def is_path(t):return re.match(r'(?i)(?:[a-z]:[\\/]|\\\\\w)',t) and not SAFE.match(t) and len(t)>5

def words(extra=()):
    for w in extra:
        if len(w)<4 and w.isascii():raise SystemExit(f'"{w}" is too short to search for in binary files: give the full name, and look at the author fields of the project files yourself')
    machine=[os.environ.get('USERNAME',''),os.environ.get('COMPUTERNAME',''),Path.home().name]
    return sorted({w.lower() for w in [*CONFIG['private_words'],*machine,*extra] if len(w)>3 or len(w)>1 and not w.isascii()},key=len,reverse=True)

def patterns(extra=()):
    out=[]
    for w in words(extra):
        kinds={w,w.upper(),w.title()} if not w.isascii() else {w}   # re.I does not know É in bytes
        one,two=(b'(?:'+b'|'.join(re.escape(k.encode(c)) for k in sorted(kinds))+b')' for c in('utf-8','utf-16-le'))
        if len(w)<7 and w.isascii():   # a short name can be part of a longer word: polyurethane
            head=w[0].upper()   # but EthanVise and MyEthan are his name
            def edge(c):
                k=lambda t:re.escape(t.encode(c));n=b'\0' if c!='utf-8' else b''
                return rb'(?:(?<![A-Za-z]'+n+rb')(?i:'+k(w)+rb')|(?<=[a-z]'+n+rb')'+k(head)+rb'(?i:'+k(w[1:])+rb'))(?![a-z]'+n+rb')'
            out+=[(w,re.compile(edge('utf-8'))),(w,re.compile(edge('utf-16-le'),re.S))];continue
        out+=[(w,re.compile(one,re.I)),(w,re.compile(two,re.I|re.S))]
    return out

# Free text that a person fills in. SolidWorks' own fields (units, dates, file name) stay; everything else goes.
FIELD=rb'(<property [^>]*name="(?!"|SW_|SW-(?!Author|Keywords|Comments|Title|Subject|Last Saved By)|V_World|Component Type"|IsCPRe)[^"]+"[^>]*>(?:<vt:\w+>)?|<(?:dc|cp):(?:creator|title|subject|description|lastModifiedBy|keywords|category)>)([^<]+)'

HOME_NETS=[ipaddress.ip_network(n) for n in('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]

def hits(data,extra=()):
    """(what, sample) for names, absolute paths and private network addresses, in one byte and two byte text."""
    found={}
    for what,p in patterns(extra):
        if m:=p.search(data):found.setdefault(what,m.group().replace(b'\0',b''))
    for t in(data,data[::2],data[1::2]):
        if m:=re.search(MAIL,t,re.I):found.setdefault('mail address',m.group())
        if m:=re.search(CONFIG['printer_words'].encode(),t,re.I):found.setdefault('printer',m.group())
    for m in re.finditer(PATH,data,re.I):found.setdefault('absolute path',m.group())
    for half in(data[::2],data[1::2]):   # two byte text, with either alignment
        if m:=re.search(ELSE,half,re.I):found.setdefault('absolute path',m.group())
    own={a:t for a,_,t in strings(data)};at,p=0,re.compile(WIDE_ANY,re.I|re.S)
    while m:=p.search(data,at):
        at=m.start()+6;t=own.get(m.start(),m.group().decode('utf-16-le','replace'))   # +6: another path may follow a safe one
        if not SAFE.match(t):found.setdefault('absolute path',t.encode('utf-8','replace'))
    for p in (rb'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?!\.?\d)',rb'(?:(?:\d\0){1,3}\.\0){3}(?:\d\0){1,3}'):   # one byte, two byte text
        for m in re.finditer(p,data):
            t=m.group().replace(b'\0',b'')
            try:a=ipaddress.ip_address(t.decode())
            except ValueError:continue
            if any(a in n for n in HOME_NETS):found.setdefault('network address',t)
    return [(k,v[:90].decode('utf-8','replace')) for k,v in found.items()]

def first_name(r):
    """Where the log keeps the name of the document when it was new: list of logins, "Created", name."""
    if not(b'moLogs_c' in r and (m:=re.search(rb'StringArray(..)',r,re.S))):return []
    s=list(strings(r[m.end():]))[int.from_bytes(m[1],'little'):];s=[(a+m.end(),e+m.end()) for a,e,t in s if t]
    return s[1:2]

def logins(datas):
    """Everybody who ever saved the part: SolidWorks keeps a list of them and repeats each name as a string of its own."""
    text=rb'\xff\xfe\xff([\x01-\xfe])';found=set()
    for r in datas:
        def read(i,n=1):
            for _ in range(n):
                m=re.compile(text,re.S).match(r,i)
                if not m:return
                i=m.end()+2*m[1][0];found.add(r[m.end():i].decode('utf-16-le','replace'))
        for m in re.finditer(rb'uiUserModelEnv_c',r):read(m.end())
        if b'moLogs_c' in r:
            for m in re.finditer(rb'StringArray(..)',r,re.S):read(m.end(),int.from_bytes(m[1],'little'))
        for m in re.finditer(rb'(?:<\w+:lastModifiedBy>|"SW-Last Saved By"[^>]*><vt:lpstr>)([^<]+)',r):found.add(m[1].decode('utf-8','replace'))
        for m in re.finditer(rb'(?i)\\\0u\0s\0e\0r\0s\0\\\0((?:(?!\\\0)..){1,40}?)\\\0',r,re.S):found.add(m[1].decode('utf-16-le','replace'))
    return sorted(n for n in found if n.strip('-_~'))

def whole(names):
    """Patterns for a name that is a whole string: safe for names of two letters as well."""
    return [q for n in names for q in(rb'(?<=>)'+re.escape(n.encode())+rb'(?=<)',rb'(?<=\xff\xfe\xff'+re.escape(bytes([len(n.encode('utf-16-le'))//2]))+rb')'+re.escape(n.encode('utf-16-le')))]

def inflate(b):
    """Every complete deflate stream: try each offset, skip past a stream once it ends."""
    i=0
    while i<len(b)-2:
        d=zlib.decompressobj(-15)
        try:
            fed=min(400,len(b)-i);r=d.decompress(b[i:i+400])
            if not d.eof:fed=len(b)-i;r+=d.decompress(b[i+400:])
        except zlib.error:i+=1;continue
        if d.eof and len(r)>2:yield i,r
        # A short one may be chance, so look inside it as well.
        i+=fed-len(d.unused_data) if d.eof and len(r)>60 else 1

def scan(path,extra=()):
    """List of problems in one public file."""
    path=Path(path);b=path.read_bytes();bad=[];ext=path.suffix.lower()
    def look(where,data):bad.extend(f'{path.name}{where}: {what} "{text}"' for what,text in hits(data,extra))
    look(' (file name)',re.sub(r'(?<=[a-z])(?=[A-Z])',' ',path.name).encode()+b' '+path.name.encode());look('',b)
    if ext not in PUBLIC|{'.md'}:bad.append(f'{path.name}: {ext or "no extension"} does not go public; only STL, SLDPRT and pictures do')
    if ext=='.stl':
        if len(b)!=84+50*int.from_bytes(b[80:84],'little'):bad.append(f'{path.name}: not a plain binary STL; export it again as binary')
        elif b[:80].strip(b'\0 '):bad.append(f'{path.name}: the header says {b[:80]!r}; empty it with privacy.py scrub')
    if ext=='.sldprt':
        look(' (nibble-swapped)',bytes(((c<<4)|(c>>4))&255 for c in b));n=0
        for i,r in inflate(b):
            n+=len(r)>60;look(f' (stream at {i})',r)
            bad.extend(f'{path.name}: the first name of the document, "{t}", is left; clean it with scrub' for t in(r[a:e].decode('utf-16-le','replace') for a,e in first_name(r)) if t.strip('-_~'))
            if b'moCusPropStringElem_c' in r:bad.append(f'{path.name}: custom properties are left')
            bad.extend(f'{path.name}: author field "{m[2].decode("utf-8","replace")}"' for m in re.finditer(FIELD,r) if m[2].strip(b'-_~'))
        bad.extend(f'{path.name}: "{x}" saved this part once and is still in it; clean it with scrub' for x in logins(r for _,r in inflate(b)))
        if n<10:bad.append(f'{path.name}: only {n} compressed streams found, the format may have changed')
    if ext in PICTURES:
        from PIL import Image
        im=Image.open(path);keep={'jfif','jfif_version','jfif_unit','jfif_density','dpi','loop','duration','version','background','transparency','extension','progressive','progression','gamma','srgb','aspect','interlace','timestamp','icc_profile'}
        for k in ('EXIF',)*bool(im.getexif())+tuple(k for k in im.info if k.lower() not in keep):bad.append(f'{path.name}: metadata {k}')
    return bad

def streams(b):
    """SolidWorks streams: (offset, packed size, data), where the header before them names both sizes."""
    i=0
    while i<len(b)-4:
        d=zlib.decompressobj(-15)
        try:r=d.decompress(b[i:])
        except zlib.error:i+=1;continue
        n=len(b)-i-len(d.unused_data);h=b[max(0,i-300):i]
        if d.eof and len(r)>8 and n>8 and struct.pack('<II',n,len(r)) in h:yield i,n,r;i+=n
        else:i+=1

def repack(r,n):
    """Deflates r to exactly n bytes, filled up with empty blocks of 5 and 6 bytes."""
    for level in range(9,0,-1):
        for mem in range(9,0,-1):
            for strategy in range(5):
                c=zlib.compressobj(level,8,-15,mem,strategy);d=c.compress(r)+c.flush();gap=n-len(d)
                for k in range(5):
                    if gap>=6*k and (gap-6*k)%5==0:return b'\x02\0\0\0\xff\xff'*k+b'\0\0\0\xff\xff'*((gap-6*k)//5)+d

def clean(r,extra=(),seed=0,who=()):
    """Same length: names, and absolute paths with their file names, become filler that no name consists of. Another seed gives other filler."""
    def fill(n):return bytes(b'-_~'[(seed*(i+1)*(i+3)>>2)%3] for i in range(n)) if seed else b'-'*n
    def two(t):return b''.join(bytes([c,0]) for c in t)
    def path(t):cut=t.rfind(b'\\') if t.lower().endswith(b'\\color.p2m') else 0;cut=cut if cut>4 else len(t);return b'C:\\_'+fill(cut-4)+t[cut:]
    def wide(m):
        t=m.group()
        if m.string is r and m.start() in own:return t
        if re.match(SAFE_PATH,t[::2],re.I):return t[:6]+re.sub(WIDE_PATH,wide,t[6:],flags=re.I|re.S)   # another path may follow
        cut=next((i for i in range(len(t)-2,0,-2) if t[i:i+2]==b'\\\0'),0);return two(b'C:\\_'+fill(cut//2-4))+t[cut:] if cut>8 else two(b'C:\\_'+fill(len(t)//2-4))
    for a,e,t in list(strings(r)):   # whole strings, so any script
        if is_path(t):
            cut=max(t.rfind('\\'),t.rfind('/')) if t.lower().endswith('\\color.p2m') else 0;tail=t[cut:].encode('utf-16-le') if 4<cut else b''
            r=r[:a]+two(b'C:\\_'+fill((e-a-len(tail))//2-4))+tail+r[e:]
    for a,e in first_name(r):r=r[:a]+two(fill((e-a)//2))+r[e:]
    r=re.sub(rb'(?:'+PATH+rb')(?:'+TEXT+rb'|[\xc2-\xf4][\x80-\xbf]+)*',lambda m:path(m.group()),r,flags=re.I);own={a for a,_,_ in strings(r)}
    r=re.sub(WIDE_PATH,wide,r,flags=re.I|re.S)
    r=re.sub(FIELD,lambda m:m[1]+fill(len(m[2])),r)
    for k,p in enumerate(whole(who)):r=re.sub(p,lambda m:two(fill(len(m.group())//2)) if k%2 else fill(len(m.group())),r)
    for k,(what,p) in enumerate(patterns(extra)):  # one byte and two byte patterns take turns
        r=p.sub(lambda m:two(fill(len(m.group())//2)) if k%2 else fill(len(m.group())),r)
    return r

def scrub(src,dst,extra=()):
    old=Path(src).read_bytes()
    if Path(src).suffix.lower()=='.stl':
        if len(old)!=84+50*int.from_bytes(old[80:84],'little'):raise SystemExit(f'{src} is not a plain binary STL; export it again as binary')
        Path(dst).write_bytes(bytes(80)+old[80:]);return
    b=bytearray(old);n=0;left=set()
    all=list(streams(old));who=logins(r for _,_,r in all)
    for i,size,r in all:
        x=clean(r,extra,0,who);left|={t for _,_,t in strings(x) if t.isprintable() and any(len(w)>2 and re.search(r'(?<![^\W_])'+re.escape(w)+r'(?![^\W_])',t,re.I) for w in who)}
        if x==r:continue
        for seed in range(40):
            x=clean(r,extra,seed,who);assert len(x)==len(r);d=repack(x,size)
            if d:break
        else:raise SystemExit(f'cannot repack the stream at {i} to {size} bytes')
        assert zlib.decompressobj(-15).decompress(d)==x
        b[i:i+size]=d;was,now=(struct.pack('<III',zlib.crc32(q),size,len(q)) for q in(r,x));q=-1;fields=0
        while(q:=old.find(was,q+1))>=0:b[q:q+12]=now;fields+=1
        assert fields,f'no checksum found for the stream at {i}';n+=1
    Path(dst).write_bytes(b);print(f'{n} streams cleaned')
    if left:print(f'LOOK: names of people who saved this part earlier are still in {sorted(left)}; rename those features if a person is meant')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('do',choices=['scan','scrub']);a.add_argument('paths',nargs='+');a.add_argument('--word',action='append',default=[]);o=a.parse_args()
    if o.do=='scrub':scrub(*o.paths,extra=o.word);o.paths=o.paths[1:]
    files=[f for p in map(Path,o.paths) for f in (sorted(q for q in p.iterdir() if q.is_file()) if p.is_dir() else [p])]
    bad=[x for f in files for x in scan(f,o.word)];print(*bad,sep='\n');print(f'{len(files)} files, {len(bad)} problems');sys.exit(bool(bad))
