import argparse
from textmap import *
from PIL import Image,ImageDraw,ImageFont
from fontTools.ttLib import TTFont
from io import BytesIO
import numpy as np
from glyph_ocr import ALPHA,DATA
from bf import lzokay
from edit_text import ADDED, REMOVED
from collections import Counter

WIDTH=20
PALETTE=np.array([0,105,135,187,226,254])
FONTS={
    'GraceSerif':('GraceSerif-Regular.woff2','우아한 세리프'),
    'MuseumClassic':('MuseumClassic-M.woff','박물관문화재단클래식 M'),
    'SungkokSerif':('KMU80SungkokSerif.woff2','국민대학교 성곡 세리프'),
    'Warhaven':('WarhavenR.woff2','넥슨 워헤이븐 Regular'),
}

def load_font(path,size):
    data=BytesIO()
    with TTFont(path) as font:
        font.flavor=None
        font.save(data)
    data.seek(0)
    return ImageFont.truetype(data,size)

def korean_glyph(font,char,width=WIDTH):
    canvas=Image.new('L',(width,24))
    l,t,r,b=font.getbbox(char,anchor='ls')
    work=Image.new('L',(max(1,r-l),max(1,b-t)))
    ImageDraw.Draw(work).text((-l,-t),char,font=font,fill=255,anchor='ls')
    if work.width>width-2:
        work=work.resize((width-2,work.height),Image.Resampling.LANCZOS)
    if work.height>21:
        work=work.resize((work.width,21),Image.Resampling.LANCZOS)
    y=min(24-work.height,max(1,21+t))
    canvas.paste(work,((width-work.width)//2,y))
    alpha=np.asarray(canvas).astype('int16')
    return np.abs(alpha[...,None]-PALETTE).argmin(axis=2).astype('uint8')

def place(images,width,height,background,gap=1):
    # Tall glyphs first, with a blank pixel between neighboring UV rectangles.
    ns=np.full((height,width),background,np.uint8)
    free = [(0,0,width+gap,height+gap)]
    puts = {}
    for code,im in sorted(images.items(),key=lambda kv:(-kv[1].size,-max(kv[1].shape),kv[0])):
        h,w=im.shape
        rw,rh=w+gap,h+gap
        options = [(min(fw-rw,fh-rh),max(fw-rw,fh-rh),y,x)
                   for x,y,fw,fh in free if fw>=rw and fh>=rh]
        if not options:
            raise ValueError(f'Texture overflow {width}x{height} at {code:02x}')
        _,_,y,x=min(options)
        remaining=[]
        for fx,fy,fw,fh in free:
            ex,ey=fx+fw,fy+fh
            if x>=ex or x+rw<=fx or y>=ey or y+rh<=fy:
                remaining.append((fx,fy,fw,fh))
                continue
            if fx<x: remaining.append((fx,fy,x-fx,fh))
            if x+rw<ex: remaining.append((x+rw,fy,ex-x-rw,fh))
            if fy<y: remaining.append((fx,fy,fw,y-fy))
            if y+rh<ey: remaining.append((fx,y+rh,fw,ey-y-rh))
        free=[]
        for i,(fx,fy,fw,fh) in enumerate(remaining):
            if any(a<=fx and b<=fy and a+c>=fx+fw and b+d>=fy+fh and
                   (i>j or (a,b,c,d)!=(fx,fy,fw,fh))
                   for j,(a,b,c,d) in enumerate(remaining) if i!=j):
                continue
            free.append((fx,fy,fw,fh))
        ns[y:y+h,x:x+w]=im
        puts[code]=(x,y,x+w,y+h)
    return ns,puts

FONT_KEYS=(0x0b0041bb,0x0b00450a)
DESC_KEYS=(0x0b0041bc,0x0b004512)
ORIGINAL_PALETTE=0x1b02fcad
FONT_PALETTES=(0x1b7ff1d0,0x1b7ff1d1)
BUTTON_CODES={ord(c) for c in '01ABCDFLRSTlr'}

def make_record(key,data):
    return struct.pack('<III',len(data),0xeeffc099,key)+data

def font_chunk(font):
    original_records=dict((k,v) for _,k,v in records(Path('work/d-riginal-e335800.bin').read_bytes()))
    original_secondary=original_records[FONT_KEYS[1]]
    original_secondary_pixels=np.frombuffer(original_secondary[60:],np.uint8).reshape(256,256)
    original_button_metrics={
        c:tuple(round(x*256) for x in rect)
        for c,*rect in struct.iter_unpack('<Iffff',original_records[DESC_KEYS[1]][12:-4])
    }
    untouched_palette=original_records[0x1b01d0ab]
    old_font_palette=next(v for _,k,v in records(DATA) if k==ORIGINAL_PALETTE)
    glyphs=[]
    previews=[]
    patch={}
    for i,(font_key,desc_key,palette_key) in enumerate(zip(FONT_KEYS,DESC_KEYS,FONT_PALETTES)):
        original,entries=read_atlas(i)
        h,w=original.shape
        imgs={}
        for code,(pos,l,t,r,b) in entries.items():
            ch=ADDED[i].get(code,m[i].get(code,''))
            existing=original[t:b,l:r]
            imgs[code]=korean_glyph(font,ch)[::-1] if re.fullmatch('[가-힣]',ch) else existing
        for code,ch in ADDED[i].items():
            if code not in imgs: imgs[code]=korean_glyph(font,ch)[::-1]
        palette=np.frombuffer(old_font_palette[4:],np.uint8).reshape(256,4).copy()
        transparent_index=0
        if i==1:
            w,h=512,416
            palette=np.frombuffer(untouched_palette[4:],np.uint8).reshape(256,4).copy()
            buttons={}
            for code in BUTTON_CODES:
                l,t,r,b=original_button_metrics[code]
                buttons[code]=original_secondary_pixels[t:b,l:r]
            used=set(int(c) for arr in buttons.values() for c in np.unique(arr))
            lookup=np.array([c for c in range(255,-1,-1) if c not in used][:16],np.uint8)
            assert len(lookup)==16
            palette[lookup]=np.frombuffer(old_font_palette[4:68],np.uint8).reshape(16,4)
            imgs={code:lookup[im] for code,im in imgs.items()}
            imgs.update(buttons)
            transparent_index=int(lookup[0])
        atlas,rects=place(imgs,w,h,transparent_index,1)
        elements=bytearray(b'FONTDESC'+struct.pack('<I',1))
        for code,(l,t,r,b) in sorted(rects.items()):
            elements+=struct.pack('<Iffff',code,l/w,t/h,r/w,b/h)
        elements+=b'\xff'*4
        patch[desc_key]=bytes(elements)
        for code,img in imgs.items():
            assert rects[code][2]-rects[code][0]==img.shape[1]
        assert all(np.count_nonzero(imgs[c] != transparent_index)
                   for c in imgs if re.fullmatch('[가-힣]',ADDED[i].get(c,m[i].get(c,''))) and c not in BUTTON_CODES)
        if i:
            encoded=atlas.tobytes()
        else:
            pairs=atlas.reshape(-1,2)
            encoded=((pairs[:,0]<<4)|pairs[:,1]).tobytes()
        patch[font_key]=(w,h,encoded,palette_key,i)
        patch[palette_key]=struct.pack('<I',palette_key)+palette.tobytes()
        previews.append((atlas,palette))
        glyphs.append((imgs,palette))

    out=bytearray()
    for _,key,value in records(DATA):
        if key in {0x1b01d0ab,0x0b004805,0x8d00ef2d}:
            value=original_records[key] if key==0x1b01d0ab or len(value)>60 else next(v for _,k,v in records(Path('work/d-riginal-e335800.bin').read_bytes()) if k==key)
        if key==ORIGINAL_PALETTE:
            out+=make_record(key,original_records[key])
            for k in FONT_PALETTES: out+=make_record(k,patch[k])
            continue
        if key in DESC_KEYS:
            value=patch[key]
        elif key in FONT_KEYS:
            w,h,encoded,palette_key,i=patch[key]
            head=bytearray(value[:60])
            if i: head[8:60]=original_records[key][8:60]
            struct.pack_into('<HH',head,12,w,h)
            struct.pack_into('<II',head,44,w,h)
            struct.pack_into('<I',head,56,palette_key)
            value=bytes(head)+(encoded if len(value)>60 else b'')
        out+=make_record(key,value)
    return bytes(out),previews,glyphs

def packed(data):
    result=bytearray()
    for start in range(0,len(data),0x20000):
        sub=data[start:start+0x20000]
        enc=lzokay.compress(sub)
        assert lzokay.decompress(enc,len(sub))==sub
        result+=struct.pack('<II',len(sub),len(enc))+enc
    return bytes(result)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--font',choices=FONTS)
    args=parser.parse_args()
    for variant in ([args.font] if args.font else FONTS):
        file,title=FONTS[variant]
        font=load_font(Path('fonts',file),22)
        data,previews,glyphs=font_chunk(font)
        output=packed(data)
        print(variant,len(output)+4,hex(len(output)+4),flush=True)
        Path(f'work/{variant}-font.bin').write_bytes(data)
        for i,(a,pal) in enumerate(previews):
            Image.fromarray(pal[a[::-1]]).save(f'work/{variant}-atlas-{i}.png')
