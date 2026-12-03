# LUT 두 레이어

| 레이어 | 켜짐 | 효과 순서 |
|---|---|---|
| **AI Input \| LogC to Rec.709 + Shot Match** (색감) | 켬 | Lumetri 입력 LUT `ALEXA_Default_LogC2Rec709` → Levels `Shot Match \| RGB` (컷별 감마 g) |
| **LogC Return \| AI Rec.709 to LogC** (로그 되돌림) | 끔 | Levels `Undo Shot Match \| RGB` (감마 1/g) → Apply Color LUT `FlareU_Rec709_to_LogC` |

## `lut/` 파일

| 파일 | 용도 |
|---|---|
| `FlareU_LUT_layers.aep` | **두 레이어 그대로.** 컴프 `LUT_LAYERS_E/G/H`에 들어 있다. 다른 프로젝트로 File > Import 후 복사해서 쓴다 |
| `FlareU_Rec709_to_LogC.cube` | Rec.709 → LogC, 65³ (기술 변환만의 근사 역변환, 컷 감마 제외) |
| `ALEXA_Default_LogC2Rec709.cube` (저장소에 없음) | LogC → Rec.709, 32³. AE 설치 폴더 `Support Files/Lumetri/LUTs/Technical/`에 기본 포함. Lumetri 입력 LUT 목록에서 같은 이름을 고른다 |
| `FlareU_LogC_by_shot.zip` | 컷별 감마까지 합친 Rec.709 → LogC LUT 22개, 33³. 레이어 없이 컷 하나를 바로 되돌릴 때만. 두 레이어와 **같이 쓰지 않는다** |
| `flareu-shot-gamma.csv` | 컷별 RGB 감마. 두 레이어의 키는 이 표에서 나온다 |

Apply Color LUT의 파일은 스크립트로 지정할 수 없어서 LUT가 들어 있는 `.aep`로 전달한다.

## 새 씬에 두 레이어 올리기

1. `flareu-shot-gamma.csv`에 새 컷을 추가한다.
2. 씬 컴프를 열고 `scripts/ae_lut_layers.jsx` 실행. 컴프 안의 `FlareU_A-X01.mov` 같은 레이어 이름으로 컷과 시작 시간을 찾아, 두 레이어를 맨 위에 올리고 Hold 키를 쓴다.
3. 표에 없는 컷은 감마 1로 들어가고 로그에 `NO GAMMA`로 남는다.

## 새 컷의 감마 정하기

ALEXA LUT만 건 상태에서 **피부, 중성 소품, 같은 의상** 영역을 재서 기준 컷과 맞춘다. 초록 배경 평균으로 맞추지 않는다. 채널별 감마 한 값으로 맞추고(E는 0.86–1.24, G·H의 파랑은 1.2–1.8 범위였다), 컷마다 원본 LogC / Rec.709 / 되돌린 LogC 세 프레임을 비교한다. 잘린 초록처럼 클리핑된 색은 완전히 되돌아오지 않는다.

## 확인

`qc.py` 2번이 AE 출력과 레퍼런스를 비교한다. 배경이 LUT 왕복을 거쳐 원래 색으로 나오면 1/255 안팎이다.
