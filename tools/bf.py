from pathlib import Path
import mmap,re,struct,sys,collections
sys.path.insert(0, str(Path.cwd().parent.parent / "한국어화" / "도구" / "Python" / "3.13.17" / "pydeps"))
import lzokay
BFO=0x2991f0f0
P=next(Path('.').glob('*-patched.iso'))
O=Path('work/original.iso')
MARK=b'\x99\xc0\xff\xee'
def read_bf(m):
 return {key:off for off,key in struct.iter_unpack('<II',m[BFO+0x44:BFO+0x44+1602*8])}
def blocks(m,off):
 j=BFO+off
 total=struct.unpack_from('<I',m,j)[0]
 start=j+4
 while start+8<=j+4+total:
  u,c=struct.unpack_from('<II',m,start)
  if not u: break
  if not 0<c<=u or start+8+c>j+4+total:
   raise ValueError((hex(off),start-j,total,u,c))
  yield lzokay.decompress(m[start+8:start+8+c],u)
  start+=8+c
def content(m,off): return b''.join(blocks(m,off))
if __name__=='__main__':
 work=Path('work')
 (work/'decomp').mkdir(exist_ok=True)
 with O.open('rb') as f,P.open('rb') as g,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as a,mmap.mmap(g.fileno(),0,access=mmap.ACCESS_READ) as b:
  for name,image,offset in (
   ('d-riginal-e335800.bin',a,0xe335800),
   ('d-patched-e335800.bin',b,0xe335800),
   ('d-patched-1ed6000.bin',b,0x1ed6000),
  ):
   (work/name).write_bytes(content(image,offset))
  x,y=read_bf(a),read_bf(b)
  already=set()
  for k,v in y.items():
   if v in already: continue
   ov=x[k]; length=struct.unpack_from('<I',b,BFO+v)[0]
   if v==ov and a[BFO+ov:BFO+ov+4+length]==b[BFO+v:BFO+v+4+length]: continue
   already.add(v)
   try: d=content(b,v)
   except Exception as e:
    print('error',hex(k),hex(v),e); continue
   Path(f'work/decomp/{v:08x}.bin').write_bytes(d)
   sig=[hex(m.start()) for m in re.finditer(b'FONTDESC',d)]
   pages=collections.Counter(x.decode('ascii') for x in re.findall(rb'\\[pP][0-9A-Za-z]\\',d))
   print(f'{k:08x}',f'{v:08x}',len(d),hex(length+4),sig,dict(pages))
