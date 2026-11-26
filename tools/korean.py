from textmap import *
from bf import read_bf, blocks, P, O, mmap
alllang={}
with O.open('rb') as f,P.open('rb') as g,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as a,mmap.mmap(g.fileno(),0,access=mmap.ACCESS_READ) as b:
 x,y=read_bf(a),read_bf(b)
 handled=set()
 for k,o in y.items():
  file=Path(f'work/decomp/{o:08x}.bin')
  if not file.exists() or o in handled: continue
  handled.add(o)
  data=groups(file.read_bytes())
  if not data: continue
  from_old={l:ss for _,_,l,ss in groups(b''.join(blocks(a,x[k])))}
  for _,_,l,ss in data:
   for i,s in enumerate(ss):
    line=decode(s)
    old=from_old.get(l,[])
    if not s or not re.search(r'[가-힣]',re.sub(r'\{[^}]+\}','',line)) or (i<len(old) and s==old[i]): continue
    tag=(l,i,s)
    if tag not in alllang:
     alllang[tag]={'resource':f'{l:08x}','index':i,'data':s.hex(),'text':line,'en':old[i].decode('latin1') if i<len(old) else '', 'chunks':[]}
    alllang[tag]['chunks'].append(f'{o:08x}')
z=sorted(alllang.values(),key=lambda a:(a['resource'],a['index'],a['text']))
Path('work/korean.json').write_text(json.dumps(z,ensure_ascii=False,indent=2),encoding='utf8')
with Path('work/korean.txt').open('w',encoding='utf8') as f:
 for i,x in enumerate(z):
  print(f'{i:03d} {x["resource"]}/{x["index"]} ({len(x["chunks"])}) {x["text"]}',file=f)
print(len(z),collections.Counter(x['resource'] for x in z))
