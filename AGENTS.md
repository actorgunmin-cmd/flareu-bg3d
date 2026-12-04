# FlareU BG3D — 에이전트 작업 지침

이 저장소는 FlareU 그린스크린 컷에 레퍼런스와 같은 3D 배경을 만들어 After Effects에 넣는 작업을 이어받기 위한 것이다. 특정 에이전트에 묶여 있지 않다. 작업 전 **`STATUS.md` → `SKILL.md` → `references/look.md`** 순서로 읽는다. 지금 방식은 v2(풀 3D, `full3d/`)다.

## 작업 성격별로 더 읽을 문서

| 작업 | 문서 |
|---|---|
| 세트 모델링·렌더·심도 (지금 방식) | `references/full3d.md`, `full3d/README.md` |
| 새 컷의 카메라 맞추기 | `references/camera.md` |
| AE 최종 합성 레이어, 배치·교체 | `references/after-effects.md` |
| 인물 그림자 심기 | `references/shadows.md` |
| 키 정리, 초록 번짐, 인물 색, 그레인 | `references/performer.md` |
| 하늘 배경·재질 스캔 생성 | `references/generate.md` |
| v1 방식(생성 이미지 + 깊이 면) | `references/depth-cycles.md` |
| LogC/Rec.709, 컷별 색 | `references/lut.md` |
| 합격 판정 | `references/qc.md` |
| 이상할 때 | `references/pitfalls.md` |

AE 조작 일반 규칙은 별도 저장소 `after-effects-codex-agent`를 따른다.

## 반드시 지킬 것

1. **먼저 레퍼런스와 촬영본을 겹쳐 본다.** 레퍼런스는 대부분 특정 컷의 특정 프레임 위에 만들어졌다. 같은 앵글이면 그 그림이 곧 정답이다. 렌즈를 추측해서 새로 모델링하지 않는다.
2. **배경 판은 LogC Return 레이어를 복제해서 넣는다.** 그냥 넣으면 위의 색 변환 레이어를 한 번 더 먹는다. 복제한 레이어의 감마 키는 반드시 원래 컴프 시간으로 되돌린다(v1 `ae_core.jsxinc`; v2 `ae_layers.jsx`는 이미 맞게 놓인 `BG3D` 레이어를 복제해 키를 그대로 가져간다). 안 하면 컷 중간에 색이 튄다.
3. **합격은 눈 + 숫자.** `qc.py`가 OK이고, 확대해서 본 프레임에 이상이 없어야 끝난 것이다.
4. **외부 업로드 전 인물을 지운다.** 크레딧을 쓰는 생성은 작업자가 승인한 범위에서만 한다.
5. **열린 프로젝트를 저장하지 않는다.** 다른 세션이 같은 프로젝트에서 로토를 하고 있을 수 있다. `ae_layers.jsx`는 실행 취소 한 번으로 되돌릴 수 있고 저장하지 않는다. AE 스크립트는 전부 try/catch로 감싼다(잡지 않은 오류는 AE를 막는 경고창을 남긴다).
6. **계산한 값과 가정한 값을 구분해서 보고한다.** 기준 물체가 없는 클로즈업은 추정이라고 적는다.
7. **판을 덮어쓰기 전에 지금 판을 복사해 둔다** (`gen/g3d/prev_<날짜>`). 판이 바뀐 컷은 그림자(`shadow_cast` → `shadow_finish`)와 그레인 매트를 다시 만든다.
8. **GPU는 공유 자원이다.** 다른 작업(로토, 다른 Blender)이 쓰고 있으면 `FLU_DEV=CPU`. 자기가 시작한 프로세스만 멈춘다.

## 결과를 보고할 때

한 것 / 안 한 것 / 추정한 것 / 확인한 프레임(100% 확대) / 저장 여부를 적는다.
