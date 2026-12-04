# After Effects

3840×2160, 23.976fps, **16bpc**(`ae_layers.jsx`가 8bpc면 바꾼다). 레이어 이름 규칙을 바꾸면 스크립트가 찾지 못한다(`project.json > ae > key_layer_regex`).

## 최종 합성 레이어 (v2, `full3d/tools/ae_layers.jsx`)

컴프 맨 위의 LUT 두 레이어(`references/lut.md`)는 그대로이고, 컷마다 위에서 아래로 이렇게 쌓인다. 컷에 있는 것만 만든다.

| 레이어 | 내용 | 스위치 |
|---|---|---|
| `GRAIN FG \| 컷` (+ `GRAIN FG M`) | 앞 소품의 그레인 (E04 E06 E07 E08) | 눈 = 켜기/끄기, 불투명도 50% = 인물에서 잰 세기 |
| `DOF FRAME R \| 컷` | 오른쪽 프레이밍 꽃 (E04 E06 E07) | **눈을 끄면 오른쪽 꽃이 없어진다.** 선명/흐림은 `DOF FRAME`을 따른다 |
| `FRAME3D R \| 컷` | 같은 꽃, 선명 (shy) | 표현식으로 자동 |
| `DOF FRAME \| 컷` | 카메라 앞 프레이밍 꽃, 흐림 (E04 E06 E07은 왼쪽만) | 눈을 끄면 `FRAME3D`가 선명하게 보인다 |
| `FRAME3D \| 컷` | 같은 꽃, 선명 | 표현식으로 자동 |
| `FG3D \| 컷` | 인물이 뒤로 지나가는 꽃무더기 (초점면, 선명) | |
| `COLOR \| 컷` | 인물 색: 조정 레이어(채널별 Levels + Channel Mixer), 매트 = KEY FIX | 값은 `tools/color.json` |
| `SPILL \| 컷` | 초록 번짐 보정, Linear Light, 매트 = KEY FIX | 불투명도 = 양 |
| `KEY FIX \| 클립` | 정리한 키 (`*_KEY_FIX.mov`) | 위치·크기는 `KEY`와 같아야 한다 |
| `KEY \| 클립` | 원래 키 | 눈 꺼짐 |
| `GRAIN \| 컷` (+ `GRAIN M`) | 배경 그레인, Linear Light, 밝기별 매트 | 50% = 잰 세기, 100% = 두 배 |
| `SH3D \| 컷` (+ `SH3D M`) | 인물 그림자: 조정 레이어(Levels), 루마 매트 | 불투명도 = 세기 |
| `DOF+ \| 컷` | 조절용 렌즈 흐림 (Camera Lens Blur + `Z \| 컷`) | 기본 꺼짐 |
| `DOF \| 컷` | 렌더한 렌즈 심도 배경 | 기본 켜짐, 불투명도 = 양 |
| `BG3D \| 컷` | 선명한 배경 | |
| `Z \| 컷` | 깊이 맵 (shy, 꺼짐) | |

배경·소품 레이어는 모두 **LogC Return 레이어의 복제본**이다(아래). 판을 다시 렌더하면 `ae_layers.jsx`를 다시 돌리면 된다: 소스를 다시 읽고 없는 레이어만 만든다. 이미 있는 `COLOR`/`GRAIN` 값은 작업자가 바꿨을 수 있어 다시 쓰지 않는다(스크립트의 `FORCE = true`일 때만 납품 값으로 되돌린다).

실행:

```powershell
& "C:\Program Files\Adobe\Adobe After Effects 2027\Support Files\AfterFX.exe" -r "<프로젝트>\tools\ae_layers.jsx"
```

로그는 `<프로젝트>/ae_layers_log.txt`. 실행 취소 한 번("SET layers")으로 되돌릴 수 있고 프로젝트는 저장하지 않는다.

## 확인 프레임

`<프로젝트>/ae_frames.json`에 `{"out": "ae_check/폴더", "tag": "이름", "frames": {"E07": [7, 40]}}`처럼 적고 `ae_frames.jsx`를 돌린다. 저장은 비동기라 파일이 다 쓰일 때까지 기다린 뒤 읽는다. 4K 프레임을 많이 뽑으면 AE RAM 캐시가 60GB까지 차므로 몇 장마다 캐시를 비운다.

## v1 배치 스크립트

`scripts/ae_check.jsx` → `scripts/ae_apply.jsx`는 `BG3D`/`FG3D` 두 레이어만 넣는 v1 방식이다. 새 씬에서 판만 먼저 보고 싶을 때 쓸 수 있다. 결과 프레임은 `work/ae_check`.

## 왜 LogC Return을 복제해서 넣나

배경 판은 Rec.709이고, 위의 AI Input 레이어는 아래 전부를 LogC로 보고 변환한다. 그래서 판에 **반대 변환**(컷 감마의 역 → Rec.709→LogC LUT)을 먼저 걸어 둔다. LogC Return 레이어의 효과가 정확히 그것이라, 복제해서 소스만 바꾸고 조정 레이어를 끈다.

**함정:** 복제 레이어의 `startTime`을 옮기면 감마 키프레임도 같이 밀려 컷 중간에 색이 튄다. 스크립트가 배치 뒤에 키를 원래 컴프 시간으로 다시 쓴다. 손으로 할 때도 반드시 같은 처리를 한다.

## 다른 함정

- **키 영상 파일:** AE는 불러온 .mov를 잠그고 경로별로 색인을 캐시한다. 다시 만든 키를 같은 경로에 쓰면 불투명한 검정으로 나온다. 항상 새 폴더 이름에 쓰고 `ae_layers.jsx`의 `KD`/`SPD`를 바꾼다.
- **Linear Light 중립:** 16bpc에서 127/255이다. 0.5짜리 레이어는 1/255 밝힌다. 그레인·번짐 영상은 127/255 둘레로 만든다.
- **KEY FIX 위치:** 누군가 `KEY FIX`를 옮겨 인물이 블록에 잘린 적이 있다(E01). `ae_fix_keyfix_pos.jsx`가 `KEY`와 같게 되돌린다.
- **경고창:** 잡지 않은 오류는 AE를 막는 경고창을 남긴다. 스크립트 전체를 try/catch로 감싸고 로그 파일에 쓴다.
