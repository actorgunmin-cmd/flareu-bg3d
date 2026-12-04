# [3D 배경] 플레어유 그린스크린 3D 배경 스킬

그린스크린 컷의 배경을 **레퍼런스 이미지와 같은 세트로, 촬영 카메라 앵글에 맞춰 3D로** 만들어 After Effects에 넣는 작업의 인수인계 저장소다. E·G·H 씬(22컷)이 완성 예제이고, 다른 씬도 같은 느낌으로 만들 수 있게 룩 기준·LUT·스크립트·합격 기준을 담았다.

![예시](examples/overview.jpg)

## 방식

| | 기간 | 배경 | 폴더 |
|---|---|---|---|
| **v2 (지금)** | 2026-12-03 밤부터 | 세트를 **전부 Blender에서 모델링**, Cycles 4K. AI 그림은 노을 하늘·바다 배경과 재질 스캔만. 그림자·키 정리·색·그레인까지 AE 최종 합성 레이어로 | `full3d/` |
| v1 | 2026-12-03까지 | 레퍼런스를 지운 생성 이미지(Seedream)를 MoGe 깊이 면에 입혀 렌더 | `scripts/` |

카메라 계산, 컷 시트, LUT 두 레이어는 두 방식이 같이 쓴다(`scripts/`, `lut/`).

## 처음이면 이 순서

1. `STATUS.md` — 지금 어디까지 됐고 무엇이 남았는지
2. `references/look.md` — **룩 기준.** 모든 작업자가 지켜야 하는 것
3. `SKILL.md` — 새 씬을 만드는 순서 (사람도 에이전트도 이 순서대로)
4. `full3d/README.md` — 지금 쓰는 스크립트와 명령
5. 합성: `references/after-effects.md`(레이어 구성), `references/shadows.md`(**인물 그림자 심기**), `references/performer.md`(키 정리·초록 번짐·인물 색·그레인)
6. 막히면 `references/pitfalls.md` — 실제로 겪은 문제와 해결

AI 에이전트(Codex, Claude 등)로 작업하면 `AGENTS.md`부터 읽힌다.

## 구조

| 경로 | 내용 |
|---|---|
| `AGENTS.md` / `SKILL.md` | 에이전트 진입점 / 작업 순서 |
| `STATUS.md` | 완료·진행 중·남은 일·확인 안 된 것 |
| `full3d/` | **v2 스크립트 전부**(세트, 렌더, 심도, 그림자, 키·색·그레인, AE 합성)와 `project.json` |
| `lut/` | **LUT 두 레이어**(`FlareU_LUT_layers.aep`)와 LUT 파일, 컷별 감마표 |
| `scene/` | v1 설정(`scene.json`), 블록 카메라 계산 결과(`block_solve.json`, v2도 씀) |
| `scripts/` | v1 스크립트 + 두 방식 공용 도구(카메라 계산, 컷 시트, LUT 레이어) |
| `references/` | 룩, 풀 3D, 카메라, AE 합성, 그림자, 인물 쪽(키·번짐·색·그레인), LUT, 검수, 문제 해결 (+ v1의 이미지 생성, 깊이) |
| `templates/` | 새 씬용 빈 `scene.json`, 작업 지시서 |
| `examples/` | 완성 배경 미리보기 (인물 없음, `full3d/tools/make_examples.py`) |

큰 파일은 저장소 **Releases**의 zip에 있다. 내용은 `STATUS.md`.

## 필요한 것

After Effects 2027, Blender 5.3, Python 3.12 (numpy, opencv, scipy, torch), ffmpeg, NVIDIA GPU(없으면 CPU 렌더, 4K 한 장 10–15분). v1을 다시 돌릴 때만 Seedream(Higgsfield)과 MoGe가 필요하다. `python scripts/check_env.py`로 확인한다.

## 지켜야 할 것

- **인물 얼굴이 보이는 원본·레퍼런스는 이 저장소에 올리지 않는다.** 외부 AI에도 인물을 지운 이미지만 올린다. 그림자 매트처럼 촬영본에서 뽑은 것도 올리지 않는다.
- 열려 있는 `.aep`는 스크립트가 저장하지 않는다. 저장은 작업자가 새 버전으로 한다.
- 이 저장소는 **공개**다. 촬영 원본, 키 영상, 레퍼런스 원본, 계정 정보, 서버 주소를 올리지 않는다.
- LogC → Rec.709에 쓰는 ARRI의 `ALEXA_Default_LogC2Rec709.cube`는 After Effects에 기본 포함돼 있어 재배포하지 않는다. 위치는 `references/lut.md`.
