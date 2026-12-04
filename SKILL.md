---
name: flareu-bg3d
description: 그린스크린 컷의 배경을 레퍼런스 이미지와 같은 룩의 풀 3D 종이 세트로 모델링해 촬영 카메라에 맞춰 Cycles로 렌더하고, LogC 컴프 안의 After Effects 최종 합성 레이어(심도, 그림자, 키 정리, 번짐, 색, 그레인)로 넣는다. 새 씬의 배경 제작, 기존 배경 교체·보정, 컷별 앵글 추가, LUT 두 레이어 설치, 리뷰 반영과 룩 검수를 할 때 사용한다.
---

# FlareU BG3D 작업 순서 (v2)

스크립트와 명령의 상세는 `full3d/README.md`, 정해진 값과 이유는 `references/full3d.md`. 프로젝트 폴더에 `full3d/project.json`과 `full3d/tools/`를 놓고 시작한다(새 씬이면 `project.json`의 블록·카메라·컷 표를 새로 채운다). 모든 Python 스크립트의 첫 인자는 그 폴더다.

## 1. 컷 파악

`blender -b --python scripts/frames.py -- <원본 폴더> <출력 폴더> 640` → 컷마다 첫·중간·끝 프레임 시트. 고정 카메라인지, 어떤 컷이 같은 앵글인지 묶는다. 같은 앵글끼리 판 하나를 공유한다(`project.json > shots`).

## 2. 레퍼런스와 겹쳐 보기 (가장 중요)

레퍼런스를 각 컷의 첫·끝 프레임과 50%로 겹친다: `blender -b --python scripts/sheet.py -- out.png 2 960 ref.png+frame.png`. 레퍼런스가 어느 컷의 어느 프레임 위에 만들어졌는지 찾는다. 그 컷의 카메라가 곧 레퍼런스의 카메라이고, 세트는 그 레퍼런스의 픽셀 공간에서 짓는다.

## 3. 카메라

초록 블록이 보이는 컷은 모서리 9점을 `scripts/measure.py` 격자로 재서 `python scripts/solve_block.py <폴더>`. rms 8px 이하면 통과. 블록이 없는 컷은 벽 마커나 소품으로 배율·위치를 잡고 **추정**이라고 적는다 → `references/camera.md`. 결과는 `project.json > cameras`와 `out/block_solve.json`.

## 4. 세트 모델링

`pc.py` 키트(베벨 있는 카드, 접힌 꽃잎·잎, 덤불, 종이 재질)로 세트 스크립트를 쓴다. 예제는 `garden3d.py`(E), `sunset3d.py`(G), `town3d.py`(H). 블록은 실측 치수, 해·구름은 세트에 하나씩, 카메라마다 거슬리는 것은 그 카메라에서만 숨긴다. AI 그림은 먼 하늘·바다와 재질 스캔(`tex_prep.py`)에만 쓴다. 시험 렌더는 25–50%, 64spp.

## 5. 렌더

판마다 `BG_`(선명) + `Z_`(깊이) + `DOF_`(렌즈). 정원은 초점 뒤만 조리개를 연 렌더와 초점 앞 행만 원래 렌즈로 한 렌더를 `dof_mix.py`로 섞는다. 꽃무더기(`hero`)와 프레이밍 꽃(`frame`)은 투명 판으로 따로. 저장된 세트의 카메라 하나만 다시 뽑을 때는 `plate_render.py`. 최종 256spp, 4K 16bit PNG.

## 6. 판 설치

지금 판을 `gen/g3d/prev_<날짜>`에 복사해 둔 뒤 새 판을 `gen/g3d/final`, `AF/BG_3D`에, 깊이를 `gen/g3d/v5`에도 넣는다. 프레이밍 꽃을 다시 렌더했으면 `frame_split.py`.

## 7. 인물 쪽

`matte_patch.py` → `key_fix.py`(새 폴더 이름) → `mkzones.py` → `spill_layer.py` → `color_fit.py` → `grain_measure.py` → `grain_plates.py`. 키·영상은 외부로 보내지 않는다. 이유와 값은 `references/performer.md`.

## 8. 그림자

`shadow_extract.py` → `shadow_mask.py` / `lit_pass.py` → `shadow_cast.py` → `shadow_finish.py`(`--colour`로 세기). 판이 바뀐 컷은 `shadow_cast.py`부터 다시. 그림자는 AE에서 LogC 위의 Levels로 들어간다: `references/shadows.md`.

## 9. After Effects 합성

새 씬 컴프면 먼저 `scripts/ae_lut_layers.jsx`로 **LUT 두 레이어**. 그다음 `full3d/tools/ae_layers.jsx`(몇 번을 돌려도 같고, 저장하지 않는다). 로그 `ae_layers_log.txt`에 `MISSING`이 없어야 한다.

## 10. 검수

`ae_frames.jsx`로 4K 프레임을 뽑아 100% 확대로 본다. 기준은 `references/qc.md`(v1 숫자 검사 + v2 합성 체크리스트). 실패하면 원인이 있는 단계만 다시 한다. 리뷰 시트는 `deliver_sheets.py`, 저장소 미리보기는 `make_examples.py`.

---

v1(생성 이미지 + MoGe 깊이 면) 순서가 필요하면 이 저장소의 v1 커밋(`703d9e7`)의 `SKILL.md`, `references/generate.md`, `references/depth-cycles.md`를 본다.
