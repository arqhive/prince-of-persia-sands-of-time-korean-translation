from pathlib import Path
import sys,mmap,struct,collections,hashlib
sys.path.insert(0, str(Path.cwd().parent.parent / "한국어화" / "도구" / "Python" / "3.13.17" / "pydeps"))
from bf import BFO,P,read_bf,content
from textmap import groups,records
from edit_text import encode,BASE_TITLES
from font_build import DESC_KEYS, FONT_KEYS,FONT_PALETTES
OUT=Path(sys.argv[1]) if len(sys.argv)>1 else Path('비교판')
orig = dict((key,data) for _,key,data in records(Path('work/d-riginal-e335800.bin').read_bytes()))
with P.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as base:
 for p in sorted(OUT.glob('*.iso')):
  with p.open('rb') as g,mmap.mmap(g.fileno(),0,access=mmap.ACCESS_READ) as mm:
   y=read_bf(mm)
   assert y==read_bf(base)
   assert mm[:BFO]==base[:BFO]
   end=BFO+0x0e59c000
   for pos in range(end,len(mm),0x1000000):
    assert mm[pos:pos+0x1000000]==base[pos:pos+0x1000000]
   offsets=sorted(set(y.values()))+[0x0e59c000]
   for pos,next_ in zip(offsets,offsets[1:]):
    assert pos+4+struct.unpack_from('<I',mm,BFO+pos)[0]<=next_
   z={key:data for _,key,data in records(content(mm,y[0xff021e8e]))}
   assert z[0x1b01d0ab]==orig[0x1b01d0ab] and z[0x1b02fcad]==orig[0x1b02fcad]
   for i,(k,d) in enumerate(zip(FONT_KEYS,DESC_KEYS)):
    w,h=struct.unpack_from('<HH',z[k],12)
    assert struct.unpack_from('<I',z[k],56)[0]==FONT_PALETTES[i]
    glyphs={key:(round((r-l)*w),round((b-t)*h)) for key,l,t,r,b in struct.iter_unpack('<Iffff',z[d][12:-4])}
    if i==1:
     assert glyphs[0x46]==(192,126) and glyphs[0x54]==(192,90)
    print(p.stem,i,w,h,len(glyphs),'correct')
   intro={k:v for _,_,k,v in groups(content(mm,y[0xfd1e0164]))}
   for ix in BASE_TITLES:
    assert b'\\P' not in intro[0x0b0041d3][ix]
   save=next(v for _,_,k,v in groups(content(mm,y[0xfd110085])) if k==0xb2000019)
   assert save[24].count(b'%d')==save[31].count(b'%d')==1
   print(p.stem,'bounds, logo and triggers verified')
