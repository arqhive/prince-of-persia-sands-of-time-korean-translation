from pathlib import Path
import re,struct,json,collections
from glyph_ocr import read_atlas, ALPHA
from PIL import Image,ImageDraw
d=Path('work/d-patched-1ed6000.bin').read_bytes()
def records(d):
 p=0
 while p!=len(d):
  size,magic,key=struct.unpack_from('<III',d,p)
  if magic!=0xeeffc099 or p+12+size>len(d): raise ValueError((p,magic,size,len(d)))
  yield p,key,d[p+12:p+12+size]
  p+=12+size
def groups(d):
 rs=list(records(d)); keys={}
 for p,k,v in rs:
  if len(v)>=8 and v[4:8] in (b'.txi', b'.txg'):
   for child,ext in struct.iter_unpack('<I4s',v[:len(v)//8*8]):
    if ext in [b'.txs',b'.txi',b'.txg']: keys[child]=ext
 found=[]
 for (p,k,v),(q,l,w) in zip(rs,rs[1:]):
  if keys.get(k)!=b'.txi' or keys.get(l)!=b'.txs' or len(v)%4: continue
  offs=[x[0] for x in struct.iter_unpack('<I',v)]
  if offs[0]!=0 or offs[-1]>=len(w): continue
  offs.append(len(w))
  found.append((p,k,l,[w[i:j-1] for i,j in zip(offs,offs[1:])]))
 return found
ocr=json.loads(Path('work/ocr.json').read_text(encoding='utf8'))
m=[{int(k,16):v['matches'][0][0] for k,v in res.items()} for res in ocr]
custom=[{},{}]
for b in range(32,127):
 if b not in m[0] or not '가'<=m[0][b]<='힣' or b in b'%4AFLMamu':
  custom[0][b]=chr(b) if b not in b'abcdefghijklmnopqrstuvwxyz' else chr(b).upper()
custom[0].update({0x28:'롤',0x5a:'던',0x5d:'된',0x71:'들',0xa0:'돌',0xbf:'원',0xd3:'정',0xe2:'창',0xe4:'탕',0x87:'명',0x99:'봉',0x9b:'불',0xbb:'왕',0xc4:'비',0xc5:'의',0xea:'완'})
custom[1].update({0x20:'너',0x26:'&',0x2d:'숩',0x2f:'실',0x50:'킬',0x30:'{버튼0}',0x31:'{버튼1}',0x35:'U',0x41:'{A}',0x42:'{B}',0x43:'{X}',0x44:'{D}',0x4a:'J',0x4b:'찍',0x4c:'{L}',0x4d:'W',0x52:'{R}',0x53:'{START}',0x55:'둥',0x56:'탱',0x5a:'Z',0x5b:'V',0x5f:'N',0x60:'름',0x6a:'j',0x6c:'{십자}',0x71:'q',0x72:'{Rumble}',0x74:'향',0x7a:'z',0x7b:'느',0x81:'p',0x83:'셜',0x8d:'흔',0x98:'은',0x9a:'플',0x9f:'e',0xa0:'a',0xa1:'r',0xa2:'i',0xa6:' ',0xaa:'움',0xab:'l',0xac:'t',0xb6:'B',0xb7:'깁',0xb8:'뗐',0xc5:'른',0xf2:'능',0xb9:'할',0xba:'s',0xbc:'o',0xbd:'d',0xbf:'액',0xc0:'c',0xc2:'독',0xc9:'É',0xce:'K',0xd5:'(',0xd7:'Y',0xd8:'u',0xd9:'m',0xda:'h',0xdb:'/',0xe0:'M',0xe2:'A',0xe5:'S',0xe7:'Ç',0xe8:'È',0xe9:'É',0xeb:'Ê',0xed:'W',0xee:'Î',0xef:'Ï',0xf0:'C',0xf1:'H',0xf3:'P',0xf4:'Ö',0xf6:'y',0xfa:'T',0xfb:'g',0xfc:'Ü',0xfd:'D'})
for a in range(2): m[a].update(custom[a])
def decode(s):
 out=[]; i=0; page=0; temporary=-1
 while i<len(s):
  if s[i]==92 and s[i:i+4] in (b'\\P5\\',b'\\P0\\',b'\\p5\\',b'\\p0\\'):
   if s[i+1]==80: page=int(s[i+2]==53)
   else: temporary=int(s[i+2]==53)
   i+=4
  elif s[i]==92 and s[i:i+2]==b'\\n':
   out.append('↵');i+=2
  elif s[i]==92:
   k=s.find(b'\\',i+1)
   if k<0: out.append(s[i:].decode('latin1')); break
   out.append(s[i:k+1].decode('latin1')); i=k+1
  else:
   p=temporary if temporary!=-1 else page
   out.append(m[p].get(s[i],chr(s[i]) if s[i]<127 else f'⟦{s[i]:02x}⟧'))
   temporary=-1;i+=1
 return ''.join(out)
if __name__=='__main__':
 for p,k,l,g in groups(d):
  print(f'=== {p:x} {k:x} {l:x} {len(g)}')
  for i,s in enumerate(g): print(i,decode(s))
