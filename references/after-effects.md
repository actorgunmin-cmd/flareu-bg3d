# After Effects

## 컴프 구조 (씬마다 같다, 위에서 아래로)

```
LogC Return | AI Rec.709 to LogC          꺼 둠. 납품용 LogC로 되돌릴 때만 켠다
AI Input | LogC to Rec.709 + Shot Match   켬. LogC → Rec.709 → 컷별 감마
FG3D | E04        인물 앞 소품 (있는 컷만)
KEY | FlareU_A-E04
BG3D | E04        배경
FlareU_A-E04.mov  원본 (끔)
...
```

3840×2160, 23.976fps. 레이어 이름 규칙을 바꾸면 스크립트가 찾지 못한다(`scene.json > ae > key_layer_regex`).

## 넣기 / 바꾸기

1. `AF/BG_3D`에 PNG를 복사한다.
2. 프로젝트를 연 상태에서 실행:

```powershell
& "C:\Program Files\Adobe\Adobe After Effects 2027\Support Files\AfterFX.exe" -r "<저장소>\scripts\ae_check.jsx"
```

3. `work/ae_check_log.txt`에서 계획을 확인한다. 아무것도 바뀌지 않았다.
4. 같은 방법으로 `ae_apply.jsx`. 실행 취소 한 번("BG3D")으로 되돌릴 수 있고 프로젝트는 저장하지 않는다. 컷마다 검수 프레임 3장이 몇 초 뒤 `work/ae_check`에 생긴다.

이미 있는 레이어는 소스만 바꾸거나 다시 읽고, 없는 레이어는 만든다. 여러 번 실행해도 된다.

## 왜 LogC Return을 복제해서 넣나

배경 판은 Rec.709이고, 위의 AI Input 레이어는 아래 전부를 LogC로 보고 변환한다. 그래서 판에 **반대 변환**(컷 감마의 역 → Rec.709→LogC LUT)을 먼저 걸어 둔다. LogC Return 레이어의 효과가 정확히 그것이라, 복제해서 소스만 바꾸고 조정 레이어를 끈다.

**함정:** 복제 레이어의 `startTime`을 옮기면 감마 키프레임도 같이 밀려 컷 중간에 색이 튄다. `ae_core.jsxinc`가 배치 뒤에 키를 원래 컴프 시간으로 다시 쓴다. 손으로 할 때도 반드시 같은 처리를 한다.
