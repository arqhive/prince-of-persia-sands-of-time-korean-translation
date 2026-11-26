from pathlib import Path
import re,struct,numpy as np,json
from PIL import Image, ImageDraw,ImageFont
DIR=Path('work')
DATA=(DIR/'d-patched-e335800.bin').read_bytes()
ALPHA=np.frombuffer(DATA[0xa30:0xa30+1024],np.uint8).reshape(-1,4)[:,3]

def read_atlas(index):
 d=DATA
 i=[m.start() for m in re.finditer(b'FONTDESC',d)][index]
 end=i+struct.unpack_from('<I',d,i-12)[0]
 texoff=[0xe34,0x12dc0][index]
 w,h=struct.unpack_from('<HH',d,texoff+20)
 src=np.frombuffer(d[texoff+68:i-12],np.uint8)
 n=np.column_stack((src>>4,src&15)).reshape(h,w)
 entries={}
 for pos in range(i+12,end-4,20):
  c,l,t,r,b=struct.unpack_from('<Iffff',d,pos)
  entries[c]=(pos,round(l*w),round(t*h),round(r*w),round(b*h))
 return n,entries

def glyph_image(f,ch):
 bbox=f.getbbox(ch)
 if not bbox: return None
 im=Image.new('L',(bbox[2]-bbox[0],bbox[3]-bbox[1]))
 if im.width<=0 or im.height<=0: return None
 ImageDraw.Draw(im).text((-bbox[0],-bbox[1]),ch,font=f,fill=255)
 return im

def norm(im):
 bbox=im.getbbox()
 if not bbox: return None,None
 raw=im.crop(bbox)
 return np.asarray(raw.resize((18,18),Image.Resampling.BILINEAR),np.float32).ravel()/255,raw.size

if __name__=='__main__':
 samples=[]
 for idx in range(2):
  n,entries=read_atlas(idx)
  for c,(pos,l,t,r,b) in entries.items():
   im=Image.fromarray(ALPHA[n[t:b,l:r][::-1]])
   vec,sz=norm(im)
   if sz and c!=32: samples.append((idx,c,vec,sz))
 X=np.array([x[2] for x in samples]); WS=np.log(np.array([x[3] for x in samples]))
 chars=[chr(i) for i in list(range(33,256))+list(range(0xAC00,0xD7A4))+[0x2026,0x3001,0x3002,0x300c,0x300d,0x2018,0x2019,0x201c,0x201d,0x1100,0x25a0,0x2715,0x2192]]
 top=[{} for _ in samples]
 for px in (13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30):
  font=ImageFont.truetype(str(DIR/'Pretendard-Regular.ttf'),px)
  rows=[]
  for ch in chars:
   im=glyph_image(font,ch)
   if im is None: continue
   v,s=norm(im)
   if s: rows.append((ch,v,s))
  Y=np.array([row[1] for row in rows]); sizes=np.log(np.array([row[2] for row in rows]))
  d2=((X**2).sum(1)[:,None]+(Y**2).sum(1)[None,:]-2*(X@Y.T))/324
  d2+=.15*((WS[:,None,:]-sizes[None,:,:])**2).sum(2)
  small=np.argpartition(d2,kth=5,axis=1)[:,:5]
  for i,indices in enumerate(small):
   for j in indices:
    c=rows[j][0]; score=float(d2[i,j]); old=top[i].get(c,(99,0))
    if score<old[0]: top[i][c]=(score,px)
  print(px,flush=True)
 ret=[{} for _ in range(2)]
 for (at,key,_,size),choices in zip(samples,top):
  ret[at][f'{key:02x}']={'size':size,'matches':sorted(choices.items(),key=lambda t:t[1])[:5]}
 (DIR/'ocr.json').write_text(json.dumps(ret,ensure_ascii=False,indent=2),encoding='utf8')
