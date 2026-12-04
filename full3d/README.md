# full3d — 지금 쓰는 방식 (v2, 2026-12-03 밤부터)

세 세트를 **전부 Blender에서 모델링하고 Cycles 4K로 렌더**한다. AI 그림은 두 곳에만 쓴다: 노을 세트의 하늘·바다 배경 한 장, 재질 안에 들어가는 표면 스캔(벽돌, 회반죽, 기와, 돌, 바닥). 이 폴더의 스크립트는 실제 납품에 쓴 그대로이고, 로컬 경로만 환경 변수로 바꿨다.

v1(생성 이미지를 MoGe 깊이 면에 입히는 방식)은 저장소 루트의 `scripts/`에 남아 있다. 카메라 계산(`solve_block.py`), 컷 시트(`frames.py`, `sheet.py`), LUT 두 레이어(`ae_lut_layers.jsx`)는 v2에서도 그대로 쓴다.

## 프로젝트 폴더

스크립트는 모두 프로젝트 폴더 안 `tools/`에 있다고 보고 경로를 잡는다. 새 프로젝트면 이렇게 놓는다.

```
<프로젝트>/
  project.json            full3d/project.json (블록 치수, 계산된 카메라, 컷 → 판 표)
  tools/                  full3d/tools/* 전부
  out/block_solve.json    scene/block_solve.json
  out/sets/*.blend        세트 저장본 (스크립트가 만듦)
  gen/tex/                재질 맵 + 노을 배경 (Releases v2 inputs zip)
  gen/g3d/<버전>/         렌더 결과. 최종본은 gen/g3d/final, 그림자가 읽는 깊이는 gen/g3d/v5
  gen/shadow*, gen/grain  중간 결과
  AF/BG_3D/               After Effects가 읽는 판 (+ shadow/, grain/)
  AF/원본/                촬영 원본 FlareU_A-<컷>.mov        (저장소에 없음)
  AF/CorridorKey2_KEY/    키 영상 FlareU_A-<컷>_KEY.mov      (저장소에 없음)
```

환경 변수: `FFMPEG`(PATH에 없을 때), `ALEXA_LUT`(AE 기본 위치가 아닐 때), `FLAREU_GAMMA`(컷별 감마표; 기본은 `<프로젝트>/handoff/flareu-lut-logc/lut/flareu-shot-gamma.csv`, 이 저장소의 `lut/flareu-shot-gamma.csv`를 가리켜도 된다), `FLU_DEV=CPU`(GPU를 다른 작업이 쓰고 있을 때).

## 판의 종류 (`AF/BG_3D`, 3840×2160 16bit PNG)

| 판 | 내용 |
|---|---|
| `BG_<판>` | 선명한 배경 |
| `DOF_<판>` | 렌즈 심도를 넣은 배경 (AE 기본으로 켜짐) |
| `Z_<판>` | 깊이 맵. 0.5 = 초점 거리, 값 = 1 − 초점/(2·거리) |
| `FG_<판>` | 인물이 뒤로 지나가는 꽃무더기, 투명 (E04 E06 E07 E08) |
| `FR_` / `DOFFR_<판>` | 카메라 바로 앞 프레이밍 꽃, 선명 / 흐림, 투명 |
| `FRL_` `FRR_` / `DOFFRL_` `DOFFRR_` | 위 판을 x=1920에서 좌우로 나눈 것 (E04 E06 E07; E08에는 오른쪽 꽃이 없다) |

판 이름과 컷의 짝은 `project.json > shots`.

## 1. 세트 모델링과 렌더

| 스크립트 | 하는 일 |
|---|---|
| `pc.py` | 종이 공작 키트: 잘린 가장자리에 베벨이 있는 카드, 접힌 꽃잎·잎, 덤불, 재질, `render()`, `depth_map()` |
| `garden3d.py` | 종이꽃 언덕(E) 세트 + 카메라 8대 + 렌더. `blender -b --python tools/garden3d.py -- <프로젝트> <out.png> 100 256 <카메라> [변형]` |
| `ground.py` | 바닥 장식(흙 두둑, 풀, 자갈, 떨어진 꽃잎). **기본은 꺼짐**(`FLU_GROUND=1`로 켬, 12-04 리뷰) |
| `sunset3d.py` → `sunset_set.py` → `sunset_light.py` | 노을 지붕 테라스(G). `sunset_backdrop.py`가 하늘·바다 그림을 넓힌다 |
| `town3d.py` | 연필 마을(H). `town_h01_block.py`(실측 블록), `town_h01_banner.py`(리본을 캡 아래에 매달기)는 저장된 H01 세트만 고친다 |
| `plate_render.py` | 저장된 세트(`out/sets/*.blend`)의 카메라 하나를 BG/DOF/Z로 렌더 |
| `tex_prep.py` | AI 표면 스캔 → 이음매 없는 디테일 맵·높이 맵 (`gen/tex`) |

`garden3d.py` 스위치: `FLU_DOF=0/1`(심도), `FLU_DOFK`(초점 **뒤**만 조리개를 여는 배수), `FLU_BORDER="위,아래"`(그 행만 렌더; 초점 앞 물체가 있는 줄), `FLU_DEPTH=<Z 경로>`(깊이 맵도 저장), `FLU_GROUND`, `FLU_NOSAVE`. 변형: `bg`/`bg8`(꽃무더기·프레이밍 꽃 없이), `hero`(꽃무더기만, 투명), `frame`/`frame8`(프레이밍 꽃만), `fg`/`fg8`.

정원 판 하나를 만드는 순서 (실제로 쓴 명령):

```bash
# 선명 + 깊이
FLU_DOF=0 FLU_DEPTH=$O/Z_E01_E03.png blender -b --python tools/garden3d.py -- $R $O/BG_E01_E03.png 100 256 E01
# 초점 뒤: 조리개를 연 렌즈
FLU_DOF=1 FLU_DOFK=.67 blender -b --python tools/garden3d.py -- $R $O/DOFb_E01_E03.png 100 256 E01
# 초점 앞 물체가 있는 행만: 원래 렌즈
FLU_DOF=1 FLU_BORDER=0.46,1 blender -b --python tools/garden3d.py -- $R $O/DOFo_E01_E03.png 100 256 E01
# 깊이 맵을 따라 둘을 섞는다 -> DOF_E01_E03.png
python -X utf8 tools/dof_mix.py $O E01_E03
```

카메라 변형 짝: E01_E03←E01, E04_E06_E07←E04 `bg`, E08←E04 `bg8`, 꽃무더기 FG←E04 `hero`(E08도 같은 판), E05, E09_E12←E09, E02, E11. E10은 12-04에 확정된 판을 그대로 둔다.

렌더 설정(`pc.render`): Cycles 256spp, adaptive 0.008, OIDN(albedo+normal, accurate), 필터 1.1, View Transform **Standard**, PNG 16bit. GPU를 다른 작업과 나눠 쓰면 드라이버가 리셋된 적이 있다: `nvidia-smi`를 먼저 보고 필요하면 `FLU_DEV=CPU`(4K 한 장 10–15분).

## 2. 판 설치

렌더 폴더 → `gen/g3d/final` + `AF/BG_3D`, 깊이는 `gen/g3d/v5`에도(그림자와 `defocus.py`가 거기서 읽는다). 덮어쓰기 전에 지금 판을 `gen/g3d/prev_<날짜>`로 복사해 둔다. 프레이밍 꽃을 다시 렌더했으면 `python -X utf8 tools/frame_split.py`.

## 3. 인물 쪽 (키 · 초록 번짐 · 색 · 그레인)

| 순서 | 스크립트 | 결과 |
|---|---|---|
| 1 | `matte_patch.py` | 블록 앞에서 키가 버린 바지 조각 (G01 G05 G08) |
| 2 | `key_fix.py` | 가장자리를 정리한 두 번째 키 `AF/CorridorKey2_KEY_FINAL/*_KEY_FIX.mov` (원래 키는 그대로) |
| 2b | `key_holdfill.py` | E04 E06 E07: 촬영장의 진짜 종이꽃 모양으로 뚫린 키 구멍을 주변 인물로 채운다 → `AF/CorridorKey2_KEY_FINAL2/` (CG 꽃과 모양이 달라 꽃잎 사이로 세트가 비치거나 잘린 인물 조각이 보이던 잡티, 12-04 늦게). `--check n,n`으로 영상 없이 확인 |
| 3 | `mkzones.py` → `spill.py` / `spill_layer.py` | 초록 번짐 보정 영상 (Linear Light, 127/255 중립). 모자 색 통일도 여기서 |
| 4 | `color_fit.py` | 세트 빛에 맞춘 인물 색 → `tools/color.json` |
| 5 | `grain_measure.py` → `grain_plates.py` | 인물에서 잰 카메라 그레인을 배경용으로 다시 만든 루프 + 밝기별 매트 |

`lc.py`는 공용(프레임 읽기, AE와 같은 LUT·감마 표시 변환, LogC 곡선). **After Effects는 불러온 .mov를 잠그고 경로별로 색인을 캐시한다.** 키·번짐 영상을 다시 만들 때는 AE가 본 적 없는 새 폴더 이름에 쓰고, `ae_layers.jsx`의 `KD` / `KD2` / `SPD` / `SPD3`를 바꾼다. 같은 경로에 덮어쓰면 검게 나온다. 지금 폴더: 키 `KEY_FINAL`(E04 E06 E07은 `KEY_FINAL2`), 번짐 `SPILL_LL2`(채운 키로 만든 E04 E06 E07은 `SPILL_LL3`).

## 4. 그림자

`shadow_extract.py`(촬영본 ÷ 같은 카메라의 빈 판 → 실제 접촉 그림자) → `shadow_mask.py`, `lit_pass.py`(세트 blend에서 블록·바닥 범위, 키 라이트가 닿는 곳) → `shadow_cast.py`(세트 키 라이트 방향으로 인물 실루엣을 투사) → `shadow_finish.py`(4K 매트 `AF/BG_3D/shadow/<컷>/SH_<컷>_####.png` + `offsets.json`, `--colour`로 `levels.json`).

`shadow_finish.py`는 매트를 판의 렌즈로 픽셀마다 흐린다(`defocus.py`). 매트는 선명한 깊이에서 그리지만 AE에서는 흐린 DOF 판 위에 얹히기 때문이다. 이것 없이는 흐린 바닥에 풀잎·잎 가장자리가 선명한 밝은 선으로 비쳤다(E10). 판이 바뀌면 그 컷의 `shadow_cast.py`와 `shadow_finish.py`를 다시 돌린다. 그림자 컷: E01–E10, E12, G01, G05, G08, H01.

## 5. After Effects

| 스크립트 | 하는 일 |
|---|---|
| `ae_layers.jsx` | 최종 합성 레이어 전부를 만들고 고친다. 몇 번을 돌려도 같고, 실행 취소 한 번("SET layers"), **저장하지 않는다.** 프로젝트를 16bpc로 바꾼다 |
| `ae_frames.jsx` | `<프로젝트>/ae_frames.json`에 적은 프레임을 4K로 저장 (읽기 전용). `saveFrameToPng`는 비동기라 파일이 생길 때까지 기다린다 |
| `ae_fix_keyfix_pos.jsx` | `KEY FIX` 레이어의 위치·크기를 아래 `KEY` 레이어와 같게 되돌린다 |
| `deliver_sheets.py`, `make_examples.py` | 리뷰 시트, 이 저장소의 `examples/` |

레이어 구성과 스위치는 `references/after-effects.md`. 실행: `AfterFX.exe -r <프로젝트>\tools\ae_layers.jsx` (열린 프로젝트에서). 오류를 잡지 않은 스크립트는 AE를 막는 경고창을 남기므로 모든 스크립트를 try/catch로 감싼다.

## 보조 스크립트

| 스크립트 | 하는 일 |
|---|---|
| `pick.py` | 렌더 그림의 점 아래에 세트의 어느 물체가 있는지 (`blender -b x.blend --python tools/pick.py -- W H x,y ...`) |
| `patches.py`, `gridcrop.py`, `to_jpg.py` | 레퍼런스와 렌더의 점 색 비교, 격자 확대, JPEG 사본 |
| `weeds_layer.py`, `ae_weeds.jsx` | 잡초를 따로 켜고 끄는 레이어 (잡초 있는 판 − 없는 판). 12-04 리뷰에서 잡초를 다 빼서 지금은 쓰지 않는다. `BGnw_`/`DOFnw_` 판이 없으면 `ae_layers.jsx`는 보통 판을 쓴다 |
| `checks/rimfit.py` (+ `capproj.py`) | H01: 키의 잘린 선과 CG 블록 구멍 테두리 맞추기 (`town_h01_block.py`의 값) |
| `checks/hat2.py` | 두 모자의 색 측정 (`spill.py`의 모자 색 통일 값) |
| `checks/zchk.py`, `checks/zgrid.py` | 번짐 보존 구역(모자, 민트, 분홍)을 키 위에 그려 확인, 키프레임 자리 잡기용 격자 |
| `checks/purple.py` | 번짐 보정이 옷·피부를 보라/자홍으로 미는 곳을 컷마다 센다 |
| `checks/qcomp.py`, `checks/orig.py` | 번짐 뺀 키를 판 위에 빠르게 합성 / 원본(컴프 LUT)과 AE 결과를 나란히 |

`checks/`의 스크립트는 인물이 보이는 확인 이미지를 만든다. 결과물은 저장소나 외부에 올리지 않는다.

## 이 폴더에 없는 것

- 판, 세트 `.blend`, 재질 맵: Releases.
- 그림자 매트, 키·번짐 영상, 확인 시트: 촬영본에서 나온 것이라 올리지 않는다.
- 같은 스크립트의 이전 버전(`*_prev*`, `*_v1`)과 그때그때 쓴 짧은 확인 스크립트. 바뀐 내용은 git 기록과 `references/pitfalls.md`에 있다.
