# 로컬 빌드와 검증

아래 명령은 저장소 루트에서 PowerShell로 실행합니다. 빌드 도구는 Python 3.13 64비트 환경에서 검증했습니다.

## 입력 준비

| 경로 | 용도 |
| --- | --- |
| `work/original.iso` | 북미판 Rev 1(`GPTE41`) 원본 ISO. RVZ를 가지고 있으면 Dolphin에서 ISO로 변환합니다. |
| 루트의 `*-patched.iso` | 9클로 한글 패치 v1.1이 적용된 기반 ISO. 파일은 하나만 두며 SHA-256은 `FACF8183A5473C3E8B975703F0A68F2CB900F6ADC8731C247C06BDF489E9BDFC`입니다. |
| `work/Pretendard-Regular.ttf` | 기존 한글 글리프 판독에 사용하는 글꼴 |
| `fonts/WarhavenR.woff2` | 새 글리프를 렌더링하는 넥슨 워헤이븐 Regular |

공용 Python을 사용하는 경우 다음 변수로 실행 파일을 지정합니다.

```powershell
$projectPython = '..\..\한국어화\도구\Python\3.13.17\python.exe'
```

새로 환경을 준비하려면 프로젝트 안에 가상 환경을 만듭니다.

```powershell
New-Item -ItemType Directory -Path 'work/tmp' -Force | Out-Null
$projectTemp = (Resolve-Path -LiteralPath 'work/tmp').Path
$env:TEMP = $projectTemp
$env:TMP = $projectTemp
$env:TMPDIR = $projectTemp
python -m venv .venv
$projectPython = '.\.venv\Scripts\python.exe'
& $projectPython -m pip install --no-cache-dir -r requirements.txt
```

## ISO 빌드

`work/`에 준비된 추출 자료와 글꼴 결과가 있으면 마지막 두 명령으로 ISO를 다시 만들고 검증할 수 있습니다.

```powershell
& $projectPython -B -X utf8 tools/bf.py
& $projectPython -B -X utf8 tools/glyph_ocr.py
& $projectPython -B -X utf8 tools/korean.py
& $projectPython -B -X utf8 tools/font_build.py --font Warhaven
& $projectPython -B -X utf8 tools/build.py --font Warhaven --output build --patch-source work/original.iso
& $projectPython -B -X utf8 tools/verify_assets.py build
```

문구와 교정 규칙은 [`tools/edit_text.py`](../tools/edit_text.py)에 있습니다. 빌드 폴더에는 ISO와 xdelta, 교정 내역 TSV가 생성됩니다.

## 배포 ZIP 빌드

xdelta3 3.1.0 실행 파일은 공용 `한국어화/도구/xdelta3/3.1.0/`을 사용합니다. Wiimms ISO Tools와 동봉 DLL 및 라이선스는 공용 `한국어화/도구/Wiimms ISO Tools/3.05a-r8638/`의 파일을 사용합니다.

```powershell
& $projectPython -B -X utf8 tools/build_disc_patcher.py build/patcher --image build/PopSoT-Korean-Warhaven.iso
```

배포용 ZIP과 적용 안내는 `build/patcher/`에 생성됩니다. 적용한 ISO를 빌드 ISO와 대조할 때는 `Get-FileHash -Algorithm SHA256`으로 두 파일의 해시를 비교합니다.
