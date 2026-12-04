# 인물 그림자 심기

그린스크린에서 뽑은 인물은 세트 위에 그림자가 없다. 두 가지 그림자를 합쳐 AE에서 배경을 어둡게 한다. 그림자 컷 15개: E01–E10, E12, G01, G05, G08, H01.

| 그림자 | 어디서 오나 | 스크립트 |
|---|---|---|
| **접촉 그림자** (발밑, 블록 위) | 촬영본에 실제로 진 그림자. 고정 카메라라 같은 카메라의 빈 프레임으로 나누면 그림자만 남는다(인물 자리는 뺀다) | `shadow_extract.py` |
| **던진 그림자** (세트 위로 길게) | 세트의 키 라이트 방향으로, 인물 실루엣(키의 알파)을 인물 거리에 세운 카드로 보고 세트 픽셀마다 빛 쪽으로 광선을 쏜다. 반그림자는 거리에 따라 커진다 | `shadow_cast.py` |

## 순서

```
python -X utf8 -I tools/shadow_extract.py <프로젝트> [컷 ...]       # gen/shadow/<컷>/s_####.png (960x540)
blender -b out/sets/<세트>.blend --python tools/shadow_mask.py -- <프로젝트> <이름> <블록 컬렉션> <바닥 컬렉션>
blender -b out/sets/<세트>.blend --python tools/lit_pass.py -- <프로젝트> <이름> <카메라>     # 키 라이트가 닿는 곳
python -X utf8 -I tools/shadow_cast.py <프로젝트> [컷 ...]          # gen/shadow_cast/<컷>/c_####.png
python -X utf8 -I tools/shadow_finish.py <프로젝트> [컷 ...]        # AF/BG_3D/shadow/<컷>/SH_<컷>_####.png (4K)
python -X utf8 -I tools/shadow_finish.py <프로젝트> <컷 ...> --colour   # 세기 → AF/BG_3D/shadow/levels.json
```

그다음 `ae_layers.jsx`가 컷마다 `SH3D | 컷`(조정 레이어, Levels)과 `SH3D M | 컷`(매트 시퀀스, 루마 매트)을 만든다.

## `shadow_finish.py`가 하는 일

1. 접촉 그림자는 **세트에 바닥이나 블록이 있는 곳에만** 남긴다(`shadow_mask.py`의 범위). 컷마다: 받는 면, 전체 그림자 값, 무시할 약한 값, 발 띠 범위 (`CFG`).
2. 던진 그림자를 960×540에서 4K로 올리며 꽃잎·잎·블록 외곽에서 자른다(깊이로 안내하는 양방향 필터).
3. 둘을 합쳐 **판의 렌즈로 픽셀마다 흐린다**(`defocus.py`). 매트는 선명한 깊이에서 그리지만 AE에서는 흐린 `DOF` 판 위에 얹히기 때문이다. 이것을 빼면 흐린 바닥에 풀잎 모양 밝은 선이 보인다(E10에서 발견).
4. `--colour`: 그림자가 남기는 빛(선형 R G B)을 **LogC Levels 값**으로 바꾼다. AE에서 그림자 레이어는 LogC 위(AI Input 아래)에서 작동하기 때문이다. 방법과 같은 계산을 하는 독립 스크립트는 LUT 저장소 [flareu-lut-logc](https://github.com/actorgunmin-cmd/flareu-lut-logc)의 `references/composite-in-logc.md`, `scripts/logc_levels.py`.

그림자가 남기는 빛은 3D 세트가 스스로 드리운 그림자에서 쟀다: 분홍 바닥 .615 .645 .685, 블록 .60 .61 .64, 마을 .50 .49 .52, 노을 테라스 .38 .36 .42, E10 .64 .64 .66.

## AE에서 조절

- **세기 = `SH3D | 컷`의 불투명도.** 끄기 = 눈.
- 매트(`SH3D M`)는 흰색 = 그림자 전체.
- 검은 단색을 불투명도로 얹어 그림자를 만들지 않는다. LogC 위에서 그것은 빛을 곱하는 것이 아니라 코드 값을 0 쪽으로 섞는 것이라, 세트가 스스로 드리운 그림자와 색·농도가 맞지 않는다.

## 다시 만들 때

- 판을 다시 렌더한 컷: 깊이가 바뀌므로 `shadow_cast.py` → `shadow_finish.py` → `--colour`. 깊이는 `gen/g3d/v5/Z_*.png`에서 읽으니 새 깊이를 거기에도 넣는다.
- 키를 다시 만든 컷: 실루엣이 바뀌므로 `shadow_cast.py`부터.
- 덮어쓰기 전에 `AF/BG_3D/shadow/<컷>`을 복사해 둔다.

## 저장소에 없는 것

그림자 매트는 촬영본에서 뽑은 것이라 올리지 않는다. 위 스크립트로 프로젝트 안에서 다시 만든다.
