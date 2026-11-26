from functools import lru_cache
from textmap import *
from pathlib import Path

# These byte codes were unused in the respective FONTDESC tables.
ADDED = [
    {0xfa:'페',0xfb:'셜',0xfc:'능',0xfd:'작',0xfe:'삽'},
    {0x50:'짧',0xee:'태',0x83:'읽',0xf2:'류',0xf9:'표',0xfe:'큐',
     0x9d:'국',0xa6:'켬',0xae:'끔'},
]
DUPLICATES={0xa0:0x61,0xa1:0x72,0xa2:0x69,0x9f:0x65,0xab:0x6c,0xac:0x74,
    0xba:0x73,0xbc:0x6f,0xbd:0x64,0xc0:0x63,0xd8:0x75,0xd9:0x6d,0xda:0x68,
    0xe0:0x4d,0xe2:0x41,0xe5:0x53,0xf0:0x43,0xf3:0x50,0xf6:0x79,0xfa:0x54,
    0xfb:0x67,0xfd:0x44}
SUPPLEMENT='연결입빈존빼끄졌왔두호족블록필덮쓰역쓸열닫닙'
ADDED[1].update(zip(DUPLICATES, SUPPLEMENT[:len(DUPLICATES)]))
ADDED[1].update({index:char for index,char in zip([0x16,0x17,0x18,0x19,0x1a,0x1b,0x1c,0x1d,0x1e,0x1f],SUPPLEMENT[len(DUPLICATES):])})
# Move the old secondary-bank N and space to their identical primary glyphs.
DUPLICATES.update({0x9d:0x6e,0xa6:0x20})
NEW_ALT={**ADDED[1]}
REMOVED = {0x46:'짧',0x54:'태'}

BUTTON = {
    '{버튼0}':b'0','{버튼1}':b'1','{A}':b'A','{B}':b'B','{X}':b'C',
    '{D}':b'D','{L}':b'L','{R}':b'R','{START}':b'S','{십자}':b'l','{Rumble}':b'r',
}
# Retain the engine's original display tokens for controller artwork.
BUTTON['{십자}']=bytes([0x6c])

ACCESS_WARNING = '↵메모리 카드를 빼거나 전원을 끄지 마세요.'
NO_DATA = '↵기존 저장 데이터가 사라집니다.'
ROOM = '메모리 카드 A에 빈 공간이 부족합니다.↵저장하려면 파일 1개와 빈 블록 %d개가 필요합니다.'
memory = {
    2:'예',3:'아니요',4:'취소',5:'저장하지 않고 계속하기',6:'초기화',7:'재시도',
    8:'메모리 카드 관리↵(저장하지 않은 데이터는 사라집니다.)',9:'파일 삭제',
    10:'메모리 카드 A에 접근하고 있습니다.'+ACCESS_WARNING,
    11:'사용 중에 메모리 카드 A가 빠졌습니다.',
    12:'메모리 카드 A에서 불러오고 있습니다.'+ACCESS_WARNING,
    13:'메모리 카드 A에 저장하고 있습니다.'+ACCESS_WARNING,
    14:'메모리 카드 A가 손상되어 초기화해야 합니다.'+NO_DATA,
    15:'메모리 카드 A의 게임 파일이 손상되어 삭제해야 합니다.'+NO_DATA,
    16:'메모리 카드 A를 찾을 수 없습니다.',
    17:'메모리 카드 A에 저장된 게임이 없습니다.',
    19:'불러왔습니다.↵',
    20:'초기화하면 기존 저장 데이터가 모두 사라집니다.↵초기화하시겠습니까?',
    21:'메모리 카드 A를 초기화하고 있습니다.'+ACCESS_WARNING,
    22:'메모리 카드 A는 이 게임의 저장 파일과 호환되지 않습니다.',
    23:'메모리 카드 A가 손상되어 사용할 수 없습니다.',
    24:ROOM,
    25:'A에 다른 장치가 연결되어 있습니다.↵메모리 카드를 꽂아 주세요.',
    26:'게임을 종료하고 메모리 카드를 관리하시겠습니까?',
    27:'이 저장 파일을 삭제하시겠습니까?',
    28:'저장 파일을 덮어쓰시겠습니까?',
    29:'초기화가 완료되었습니다.↵',
    30:'메모리 카드 A가 다른 지역용으로 초기화되어 있습니다.',
    31:ROOM+'↵기존 저장 파일을 불러와 덮어쓸 수 있습니다.',
    32:'이 저장 데이터를 삭제하시겠습니까?',
}
explicit={
    0x0b004120:{7:'START 버튼을 눌러 게임으로 돌아가세요.',11:'아니요',13:'게임큐브 컨트롤러가 연결되지 않았습니다.↵↵컨트롤러를 포트 1에 꽂아 주십시오.'},
    0x0b0041ce:{
        31:'끔',32:'켬',33:'진동',34:'전투 카메라 전환 빈도',36:'적음',39:'한국어',
        48:'컨트롤 스틱 또는 방향 키를 사용해서↵화면을 이동하세요.',49:'{B}: 초기화',
    },
    0x0b0041d3:{
        1:'START(시작) 버튼을 누르세요.',7:'스페셜',8:'스페셜 맵 불러오기',
        9:'START(시작) 버튼을 누르세요.',10:'스페셜 기능',14:'제작 과정',17:'제작진',18:'제작 과정...',
    },
    0x0b00463c:{
        0:'가장자리까지 달려가 {A}를 눌러↵점프하세요.',
        1:'{A}를 너무 일찍 눌렀어요. 다시 해 보세요.',
        3:'{Rumble}을 누르면 1인칭 시점이 됩니다.↵{십자}를 누르면 전경 시점이 됩니다.',
        8:'{R}에서 손을 너무 일찍 뗐어요.↵다시 해 보세요.',
        12:'{A}를 누르면 난간으로 기어 올라갑니다.',
        14:'컨트롤 스틱으로 기둥을 기어 올라가세요.',
        18:'{X}를 누르면 장애물을 부숩니다.',
        19:'여러 적과의 전투:↵{X}를 누른 채 컨트롤 스틱을 움직여↵적을 공격하세요.',
        22:'컨트롤 스틱은 왕자를 조종하는 데 사용됩니다.↵C 스틱은 카메라를 조종하는 데 사용됩니다.',
    },
    0x0b0046cc:{2:'기둥에서 다른 기둥으로 빠르게 점프하려면:↵컨트롤 스틱을 다음 기둥 쪽으로 기울인 뒤↵{A}를 누르세요.'},
    0x0b004f7e:{9:'"들어가는 길을 찾아보겠어."'},
    0x84000138:{
        0:'난간으로 기어 올라가려면 {A}를 누르세요.↵떨어지려면 {B}를 누르세요.',
        7:'1인칭 시점:↵C 스틱으로 둘러보세요.↵기존 시점으로 돌아가려면 {Rumble}을 누르세요.',
        8:'전경 시점:↵C 스틱으로 확대하거나 축소하세요.↵기존 시점으로 돌아가려면 {십자}를 누르세요.',
        12:'16번 회수↵첫 번째 파워 탱크 생성',
        14:'단검(파워 탱크) 사용:↵{L}을 누르면 슬로 모션에 들어갑니다.↵{D}를 누르면 적이 얼어 버립니다.',
        17:'단검 사용: {R}을 누른 상태에서↵{L}을 누르면 모든 적이 얼어 버립니다.↵(모든 파워 탱크가 소비됩니다.)',
        21:'슬로 모션:↵적의 움직임이 느려져 유리해집니다.',
    },
    0x84000140:{
        7:'벽을 차려면:↵컨트롤 스틱을 벽 쪽으로 기울이세요.↵{A} + {X}를 누르면 공격합니다.↵{A} + {A}를 누르면 뛰어넘습니다.',
        13:'컨트롤 스틱으로 로프를 기어 올라가거나↵로프에 매달려 돌 수 있습니다.↵{R}을 누르고 있으면 흔듭니다.↵{A}를 누르면 로프에서 점프합니다.',
    },
    0xb2000019:memory,
    0xb200001d:{
        2:'컨트롤 스틱',3:'C 스틱',
        8:'{A}: 선택',9:'{X}: 돌아가기',10:'{A}: 확인',11:'진동',13:'{B}: 삭제',
        14:'디스크 덮개가 열려 있습니다.↵계속하려면 덮개를 닫아 주세요.',
        15:'페르시아의 왕자 게임 디스크를 넣어 주세요.',
        16:'페르시아의 왕자 게임 디스크가 아닙니다.↵올바른 디스크를 넣어 주세요.',
        17:'게임 디스크를 읽을 수 없습니다.↵게임기 사용 설명서를 확인하세요.',
        18:'오류가 발생했습니다. 전원을 끄고↵게임기 사용 설명서를 확인하세요.',
        19:'프로그레시브 모드로 표시하시겠습니까?',
        20:'프로그레시브 모드가 설정되었습니다.↵계속하려면 {A}를 누르세요.',
        21:'인터레이스 모드가 설정되었습니다.↵계속하려면 {A}를 누르세요.',
    },
}
BASE_TITLES = {7,10,14,17,18}
TUTORIAL = {0x0b00463c,0x0b0046cc,0x0b0046cf,0x84000138,0x84000140}

def polish(key,i,line):
    chosen=explicit.get(key,{}).get(i,line)
    chosen=chosen.replace('왼쪽 스틱','컨트롤 스틱').replace('오른쪽 스틱','C 스틱')
    if key in TUTORIAL:
        chosen='↵'.join(s.strip() for s in chosen.split('↵'))
        chosen=chosen.replace('기어올라','기어 올라').replace('조종하는데','조종하는 데').replace('그 다음','그다음')
        chosen=re.sub(r'(맙니다|니다|세요|어요|돼요|할까요)(?=↵|$)',r'\1.',chosen)
    return re.sub(r' +↵', '↵', chosen)

def maps():
    base={ch:code for code,ch in m[0].items() if re.fullmatch('[가-힣]',ch)}
    alt={ch:code for code,ch in m[1].items() if re.fullmatch('[가-힣]',ch) and code not in REMOVED and code not in ADDED[1]}
    for index,d in enumerate((base,alt)):
        d.update({ch:code for code,ch in ADDED[index].items()})
    for ch in ' !"%()-+,.0123456789:;?ACDEFGILMOPRST':
        if m[0].get(ord(ch))==ch or ch==' ':
            base[ch]=ord(ch)
    base.update({ch:ord(ch) for ch in ' !"%-.0123456789:;?ACDEFGILMOPRST'})
    alt.update({'(':0xd5,')':0x2c,'+':0x37,'/':0xdb,'&':0x26})
    return base,alt

def encode(line,base_only=False):
    base,alt=maps()
    out=bytearray()
    tokens=re.findall(r'\{[^}]+\}|%d|\\[^\\]+\\|.',line)
    current=0
    for token in tokens:
        if token in base: page=0; value=bytes([base[token]])
        elif token in alt and not base_only: page=1; value=bytes([alt[token]])
        else:
            page=0
            if token in BUTTON: value=b'\\p5\\'+BUTTON[token]
            elif token=='%d': value=b'%d'
            elif token=='↵': value=b'\\n'
            elif token.startswith('\\'): value=token.encode('latin1')
            elif token in {'B','H','N','U','V','Y'}: value=token.lower().encode()
            elif token in {'K','Q','W','X','Z'} and not base_only: page=1; value=bytes([{'K':0x9c,'Q':0x51,'W':0xed,'X':0x78,'Z':0x5a}[token]])
            else: raise KeyError(token)
        if page!=current: out.extend(b'\\P5\\' if page else b'\\P0\\'); current=page
        out.extend(value)
    return bytes(out)

if __name__=='__main__':
    for k,lines in explicit.items():
        for i,line in lines.items():
            missing=[]
            for tok in re.findall(r'\{[^}]+\}|%d|.',line):
                try: encode(tok,k==0xb0041d3 and i in BASE_TITLES)
                except KeyError: missing.append(tok)
            if missing: print(hex(k),i,''.join(missing),line)
