import argparse
from pathlib import Path
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
import mmap
import re
import shutil
import struct
from bf import BFO, P, read_bf, content, lzokay
from textmap import decode, groups, records, m
from edit_text import explicit, polish, encode, BASE_TITLES, ADDED, DUPLICATES, REMOVED, TUTORIAL
from font_build import FONTS, FONT_KEYS, DESC_KEYS, FONT_PALETTES, ORIGINAL_PALETTE, make_record, packed
import pyxdelta

WORK=Path('work')
OUTPUT=Path('비교판')
FONT_OFFSET=0xe335800
EXPECTED_BASE='facf8183a5473c3e8b975703f0a68f2cb900f6adc8731c247c06bdf489e9bdfc'

def parse_encoded(line):
    i=0
    page=0
    temporary=None
    parsed=[]
    while i<len(line):
        if line[i]!=92:
            parsed.append((temporary if temporary is not None else page,temporary is not None,line[i]))
            temporary=None
            i+=1
        elif line[i:i+2]==b'\\n':
            parsed.append(b'\\n')
            i+=2
        else:
            end=line.find(b'\\',i+1)
            if end<0:
                parsed.append(line[i:])
                break
            token=line[i:end+1]
            if token in (b'\\P5\\',b'\\P0\\',b'\\p5\\',b'\\p0\\'):
                bank=int(token[2]==53)
                if token[1]==ord('P'): page=bank
                else: temporary=bank
            else:
                parsed.append(token)
            i=end+1
    return parsed

_MOVED={old:chr for old,chr in REMOVED.items()}
_MOVED={old:next(code for code,char in ADDED[1].items() if char==ch) for old,ch in _MOVED.items()}

def remap_old(text):
    tokens=parse_encoded(text)
    if not any(isinstance(item,tuple) and item[0]==1 and (item[2] in DUPLICATES or item[2] in _MOVED and not item[1]) for item in tokens):
        return text
    out=bytearray()
    current=0
    for item in tokens:
        if isinstance(item,bytes):
            out.extend(item)
            continue
        page,temporary,code=item
        if page and code in DUPLICATES:
            page,temporary,code=0,False,DUPLICATES[code]
        elif page and code in _MOVED and not temporary:
            code=_MOVED[code]
        if temporary:
            out.extend(b'\\p5\\' if page else b'\\p0\\')
        elif page!=current:
            out.extend(b'\\P5\\' if page else b'\\P0\\')
            current=page
        out.append(code)
    return bytes(out)

def revised_archive(data,key,korean_seen,changes):
    ar=list(records(data))
    by_pos={pos:j for j,(pos,_,_) in enumerate(ar)}
    replacements={}
    for pos,ik,sk,old_texts in groups(data):
        j=by_pos[pos]
        is_english=key>>20==0xfd1
        new_texts=[]
        for ix,raw in enumerate(old_texts):
            expected=(sk,ix,raw)
            line=decode(raw)
            known_korean=expected in korean_seen and bool(re.search(r'[가-힣]',re.sub(r'\{[^}]+\}','',line)))
            if is_english and (ix in explicit.get(sk,{}) or known_korean):
                new_line=polish(sk,ix,line)
                force_base=sk==0x0b0041d3 and ix in BASE_TITLES
                if new_line!=line or force_base:
                    try:
                        new=encode(new_line,force_base)
                    except KeyError as err:
                        raise ValueError(f'{sk:08x}/{ix} {new_line!r} missing {err}') from err
                    changes[(sk,ix,raw)]=new_line
                else:
                    new=remap_old(raw)
            else:
                new=remap_old(raw)
            new_texts.append(new)
        if new_texts==old_texts:
            continue
        offsets=[]
        strings=bytearray()
        for item in new_texts:
            offsets.append(len(strings))
            strings+=item+b'\0'
        replacements[j]=struct.pack(f'<{len(offsets)}I',*offsets)
        replacements[j+1]=bytes(strings)

    sizes={ar[j][1]:len(value) for j,value in replacements.items() if j>0}
    for j,(pos,k,v) in enumerate(ar):
        if len(v)>=12 and v[4:8]==b'.txi' and len(v)%8==4:
            maximum=struct.unpack_from('<I',v,len(v)-4)[0]
            for child,extension in struct.iter_unpack('<I4s',v[:-4]):
                if extension==b'.txs':
                    maximum=max(maximum,sizes.get(child,0))
            if maximum!=struct.unpack_from('<I',v,len(v)-4)[0]:
                replacements[j]=v[:-4]+struct.pack('<I',maximum)
    if not replacements:
        return data
    result=b''.join(make_record(k,replacements.get(j,v)) for j,(_,k,v) in enumerate(ar))
    assert len(groups(result))==len(groups(data))
    return result

def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def write_span(mm,off,size,data):
    assert len(data)<=size-4,(hex(off),hex(size),hex(len(data)+4))
    mm[BFO+off:BFO+off+size]=struct.pack('<I',size-4)+data+bytes(size-4-len(data))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--font',choices=FONTS)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    parser.add_argument('--patch-source',type=Path,default=P)
    args=parser.parse_args()
    OUTPUT=args.output
    if sha256(P)!=EXPECTED_BASE: raise ValueError('Original Korean ISO checksum differs')
    OUTPUT.mkdir(exist_ok=True)
    work_files={int(f.stem,16):f for f in (WORK/'decomp').glob('*.bin')}
    korean_seen={(int(x['resource'],16),x['index'],bytes.fromhex(x['data']))
                 for x in json.loads((WORK/'korean.json').read_text(encoding='utf8'))}
    changes={}
    shared={}
    raws={}
    with P.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as source:
        bf=read_bf(source)
        owners=defaultdict(list)
        for key,offset in bf.items(): owners[offset].append(key)
        for off,file in work_files.items():
            raw=file.read_bytes()
            if off==FONT_OFFSET or not groups(raw): continue
            new=revised_archive(raw,owners[off][0],korean_seen,changes)
            if new==raw: continue
            size=struct.unpack_from('<I',source,BFO+off)[0]+4
            enc=packed(new)
            if len(enc)+4>size:
                print(f'OVERFLOW {off:08x} {size} < {len(enc)+4}',flush=True)
            shared[off]=(size,enc)
            raws[off]=new
        capacity=min(p for p in owners if p>FONT_OFFSET)-FONT_OFFSET
    print('Translated or corrected',len(changes),'deck copies',len(shared),'font capacity',hex(capacity),flush=True)
    any_overflow=any(len(v)+4>size for size,v in shared.values())
    if any_overflow:
        raise ValueError('Text archives exceed existing file slots')
    with (OUTPUT/'교정 내역.tsv').open('w',encoding='utf-8-sig',newline='') as f:
        print('문자열 ID\t번호\t기존\t변경',file=f)
        for (k,i,raw),after in sorted(changes.items()):
            before=decode(raw).replace('\r','').replace('\n','↵').replace('\t',' ')
            if before!=after:
                print(f'{k:08x}\t{i}\t{before}\t{after}',file=f)
    for font_name in ([args.font] if args.font else FONTS):
        iso=WORK/f'PopSoT-Korean-{font_name}.iso'
        delta=WORK/f'PopSoT-Korean-{font_name}.xdelta'
        if iso.exists() or delta.exists():
            raise FileExistsError(f'Build outputs already exist for {font_name}')
        shutil.copyfile(P,iso)
        font=(WORK/f'{font_name}-font.bin').read_bytes()
        z=packed(font)
        size=(len(z)+4+0x7ff)&~0x7ff
        assert size<=capacity
        all_edits={**shared,FONT_OFFSET:(size,z)}
        with iso.open('r+b') as fh,mmap.mmap(fh.fileno(),0) as mm:
            size_table=BFO+bf[0x0d00c9b6]
            positions={k:p for p in range(size_table+4,size_table+0x3800,8)
                       if (k:=struct.unpack_from('<I',mm,p)[0])}
            for off,(slot,enc) in all_edits.items():
                write_span(mm,off,slot,enc)
                for key in owners[off]:
                    assert key in positions,hex(key)
                    struct.pack_into('<I',mm,positions[key]+4,len(enc)+4)
            assert content(mm,FONT_OFFSET)==font
            for off,expected in raws.items(): assert content(mm,off)==expected
        if not pyxdelta.run(str(args.patch_source),str(iso),str(delta)):
            raise RuntimeError('xdelta encode failed')
        verify=WORK/f'verify-{font_name}.iso'
        if not pyxdelta.decode(str(args.patch_source),str(delta),str(verify)):
            raise RuntimeError('xdelta decode failed')
        digest=sha256(iso)
        assert digest==sha256(verify)
        verify.unlink()
        print(font_name,'verified',iso.stat().st_size,delta.stat().st_size,digest,flush=True)
        iso.replace(OUTPUT/iso.name)
        delta.replace(OUTPUT/delta.name)
