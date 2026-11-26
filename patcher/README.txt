페르시아의 왕자 시간의 모래 한글 패치 v{version} (GameCube)
=========================================================

게임큐브 북미판 Rev 1에 한국어 음성과 한글 메뉴를 적용하는 패치입니다.
본인이 보유한 디스크에서 만든 원본 이미지와 Windows 10 이상 64비트가 필요합니다.


[사용법]

  1. 원본 이미지 파일을 「패치하기.bat」 위에 끌어다 놓습니다.
     원본을 패처 폴더에 넣고 배치 파일을 두 번 클릭해도 됩니다.
  2. 작업이 끝나면 원본 옆에 파일 이름 끝에 「 (KOR)」가 붙은 이미지가 생깁니다.
  3. 결과를 Dolphin에서 엽니다.

  ISO와 GCM은 원래 확장자로 저장됩니다. 압축 이미지를 변환하면 결과는 ISO입니다.
  결과 경로를 바꾸려면 두 번째 인수로 .iso 또는 .gcm 경로를 지정합니다.
    패치하기.bat "원본.iso" "D:\Games\원본 (KOR).iso"

  필요한 여유 공간은 ISO·GCM의 경우 약 2.1GB, 압축 이미지의 경우 약 4GB입니다.
  결과 경로에 같은 이름이 있으면 중단합니다. 패치 중간 파일은 작업이 끝나면 정리됩니다.


[원본 이미지]

  게임   Prince of Persia: The Sands of Time 북미판 Rev 1
  ID     GPTE41

  패처는 파일 목록과 부트 영역, 게임 파일을 대조합니다.
  덤프의 여유 영역이 달라도 게임 파일과 배치가 같으면 적용할 수 있습니다.

  지원 형식              결과
  ------------------    ----------------------------------------------
  ISO, GCM               원본과 같은 형식
  CISO, WIA, WDF, GCZ     ISO (동봉한 Wiimms ISO Tools로 변환)
  RVZ                    ISO (DolphinTool로 변환하거나 Dolphin에서 미리 변환)
  NKit                   표준 ISO로 복원한 뒤 적용

  RVZ를 직접 넣으려면 DolphinTool.exe를 패처의 bin 폴더에 두거나 PATH에 등록합니다.
  공용 도구 폴더가 있는 현재 프로젝트에서는 DolphinTool을 자동으로 찾습니다.


[오류 메시지]

  북미판 Rev 1 원본이 필요합니다        게임 ID와 판본을 확인하세요.
  원본 파일 목록(FST)이 다릅니다        디스크 배치가 다르거나 이미 패치된 이미지인지 확인하세요.
  원본 파일 내용이 다릅니다             패처가 표시한 파일이 원본과 일치하는지 확인하세요.
  원본 이미지가 데이터 끝까지 없습니다  이미지가 잘렸는지 확인하세요.
  DolphinTool을 찾을 수 없습니다        Dolphin에서 RVZ를 ISO로 변환하거나 bin에 도구를 넣으세요.
  결과 경로에 파일이 이미 있습니다       기존 결과를 이동하거나 새 결과 경로를 지정하세요.


[실행]

  - Dolphin에서 실행을 확인했습니다.
  - 게임 설정의 언어 항목을 「한국어」로 선택하세요.


[알려진 한계]

  - 타이틀 로고와 일부 화면 그래픽의 디자인 표기는 영어입니다.


[업데이트 기록]

  v{version} (첫 공개)
    - 컷신과 게임 진행 중 대사에 한국어 음성 적용
    - 메뉴, 조작 튜토리얼, 메모리 카드 안내 한글화
    - 메뉴와 안내 문구에 넥슨 워헤이븐 Regular 서체 적용


[동봉 도구 라이선스]

  Wiimms ISO Tools 3.05a와 xdelta3 3.1.0은 GPL-2.0 라이선스를 따릅니다.
  라이선스 전문은 bin\wit-gpl-2.0.txt에 있습니다.
  Wiimms ISO Tools 소스  https://download.wiimm.de/source/wiimms-iso-tools
  xdelta3 소스  https://github.com/jmacd/xdelta-gpl/releases/tag/v3.1.0
  Cygwin 및 동봉 라이브러리 정보  https://cygwin.com/licensing.html


[제보·문의]

  문제를 제보할 때는 이미지 형식, 게임 ID와 버전, 표시된 오류 문구를 함께 적어 주세요.


[면책 조항]

  Ubisoft 및 Nintendo와 관련 없는 비공식 팬 패치입니다. 게임과 상표의 권리는 각 권리자에게 있습니다.
  본인이 보유한 디스크에서 만든 이미지에 적용하세요.

  한국어 패치 · 9클로 / 패키지 제작 · arqhive
  서체 · 넥슨 워헤이븐 Regular
  Copyright (c) 2023 by NEXON Korea. All rights reserved.
  서체 안내  https://noonnu.cc/font_page/1292
