---
name: flareu-bg3d
description: 그린스크린 컷의 배경을 레퍼런스 이미지와 같은 룩의 3D 세트로 만들어 촬영 카메라에 맞춰 렌더하고, LogC 컴프 안의 After Effects 레이어로 넣는다. 새 씬의 배경 제작, 기존 배경 교체·보정, 컷별 앵글 추가, LUT 두 레이어 설치, 룩 검수를 할 때 사용한다.
---

# FlareU BG3D 작업 순서

완성 예제는 `scene/scene.json`이다. 새 씬은 프로젝트 폴더(예: `SC_X/`)에 `templates/scene.json`을 복사해 시작한다. 모든 스크립트의 첫 인자는 그 폴더다.

```
프로젝트 폴더/
  scene.json        설정 (이 파일만 고친다)
  ref/              레퍼런스 원본 (인물 포함, 외부로 내보내지 않음)
  gen/in, gen/out   생성 모델 입력(인물 없음) / 결과 4K
  gen/src           컷별 평면 4K 소스 (스크립트가 만듦)
  gen/final         Cycles 렌더 결과
  work/             카메라 계산, 깊이, .blend, 로그, 검수 프레임
  AF/BG_3D          After Effects가 읽는 배경
```

`BLENDER`, `MOGE_REPO`, `MOGE_WEIGHTS` 환경 변수를 잡고 `python scripts/check_env.py`로 확인한다.

## 1. 컷 파악

`blender -b --python scripts/frames.py -- <원본 폴더> <출력 폴더> 640` → 컷마다 첫·중간·끝 프레임 시트. 고정 카메라인지, 어떤 컷이 같은 앵글인지 묶는다. 같은 앵글끼리 배경 하나를 공유한다.

## 2. 레퍼런스와 겹쳐 보기 (가장 중요)

레퍼런스를 각 컷의 첫·끝 프레임과 50%로 겹친다: `blender -b --python scripts/sheet.py -- out.png 2 960 ref.png+frame.png`. 인물·소품이 겹치는 컷을 찾으면 그 컷은 **레퍼런스 픽셀을 그대로** 쓴다. 나머지 컷만 다시 구성한다.

## 3. 카메라

초록 블록이 보이는 컷은 모서리 9점을 `measure.py` 격자로 재서 `scene.json > block`에 적고 `python scripts/solve_block.py <폴더>`. rms 8px 이하면 통과. 블록이 없는 컷은 벽 마커나 소품으로 배율·위치를 잡는다 → `references/camera.md`.

## 4. 인물 없는 입력 만들기

`ref_clean.py <폴더> masks` → 확인 이미지 보고 빠진 모자 등은 `extra_polygons`, 앞에 있어야 할 소품은 `keep_polygons` → `jsx`(Photoshop 내용 인식 채우기) → `compose`. 거칠어도 된다. 다음 단계가 고친다.

## 5. 이미지 생성 (Seedream 5.5, 4K, 16:9, opaque)

`references/generate.md`의 프롬프트 틀을 쓴다. 세트마다 최소 두 장: **full**(레퍼런스에서 인물만 지운 완전한 그림), **empty**(앞쪽 소품·블록까지 지운 그림). 필요하면 옆으로 넓힌 그림(21:9), 가까운 앵글 그림. `gen/out/`에 넣는다.

## 6. 소스 만들기

```
python scripts/depth.py <폴더>          # 전경 매트에 쓸 깊이
python scripts/plates_src.py <폴더>     # 정합 + 레퍼런스 빛 복원 + 컷별 재구성 + 전경 매트
python scripts/block_picture.py <폴더>  # 블록이 있는 컷만
python scripts/depth.py <폴더>          # 컷별 깊이
```

`difference to the reference`가 2/255 이하, `CHECK` 표시가 없어야 한다.

## 7. 3D · Cycles

시험: `blender -b --python scripts/set3d.py -- <폴더> 64 "*" 50 <시험 폴더>`
최종: `blender -b --python scripts/set3d.py -- <폴더> 256` → 4K 16bit PNG + `work/sets/*.blend`

## 8. After Effects

`gen/final/*.png`와 `gen/src/FG_*.png`를 `AF/BG_3D`로 복사한다. 새 씬 컴프면 먼저 `ae_lut_layers.jsx`로 **LUT 두 레이어**를 올린다. `ae_check.jsx` → 로그 확인 → `ae_apply.jsx`.

## 9. 검수

`python scripts/qc.py <폴더>` + 확대 확인. 기준은 `references/qc.md`. 실패하면 원인이 있는 단계만 다시 한다.
