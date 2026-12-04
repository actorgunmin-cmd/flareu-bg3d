# 이미지 생성 (Higgsfield · Seedream 5.5)

> v1에서는 세트 그림 전체를 생성했다. v2(`references/full3d.md`)에서는 노을 세트의 하늘·바다 배경 한 장과 재질 스캔(회반죽, 기와, 바닥, 벽돌, 돌, 보라색 칠 면)만 생성 이미지다. 새로 생성할 때의 규칙(인물 없는 입력, 프롬프트 틀, 고르는 기준)은 그대로다.

- 모델 `seedream_5_5`, `resolution: 4k`, `background: opaque`, `aspect_ratio: 16:9` (넓힐 때 21:9). 장당 2.5 크레딧(2026-12 기준). E·G·H 전체에 12장을 썼다.
- 입력은 **인물을 지운 이미지만.** 이미 만든 결과는 다시 올리지 말고 job id를 참조로 쓴다.
- 업로드 PUT에는 `If-None-Match: *` 헤더가 필요하다. 안내 문구의 curl 예시에는 빠져 있다.
- 결과가 3840×2160인지 확인한다. 21:9는 4384×1872.

## 프롬프트 틀

공통 원칙: **유지할 것을 먼저, 지울 것을 구체적으로, 재질을 마지막에.** "같은 프레임, 같은 카메라, 나머지는 픽셀 단위로 동일"을 꼭 넣는다.

**1) full — 인물 자리만 복원**

> Restore this photograph of a handmade [재질] stage set. Keep the framing, camera, every object, its exact position, size, shape and colour, and the lighting identical to the input. Only repair the damaged area [위치]: [그 자리에 있어야 할 것]. No people, no hands. Ultra sharp 4K photo of a real hand-built set: [재질 묘사], crisp edges, soft contact shadows, real depth.

**2) empty — 앞쪽 소품·블록 제거**

> Same photograph, same framing, same camera, everything else pixel-identical. Remove completely [물체]. Show [뒤에 있던 것] continuing naturally. No people. Ultra sharp 4K set photo with [재질].

**3) 넓히기 (21:9)**

> Wider view of the same set, same camera height and perspective. Keep the existing picture content at the same scale and arrangement on the left part of the frame, remove only [흐린 전경], and extend the set naturally to the right with more of the same: [재료 목록].

**4) 다른 앵글** — 그림 1에 구도, 그림 2에 룩

> Image 1 is a rough collage, image 2 is the finished set it belongs to. Turn image 1 into one clean ultra sharp 4K photograph of the same real set seen closer. Keep [물체] in exactly the same pixels. Delete [잘못된 것]. [재질]. No people.

그림 1은 레퍼런스를 확대·이동해 만든 거친 콜라주가 좋다. 단순한 3D 렌더를 그림 1로 쓰면 그 렌더의 어색한 형태(바람개비 꽃, 떠 있는 굴뚝)까지 그대로 따라간다.

## 재질 문구 (그대로 쓰면 룩이 맞는다)

- **E:** `visible fine paper fibre, crisp hand-cut card edges with a thin light rim, a fold and value change on every petal and leaf, soft deep shadows between layers, soft daylight from the upper right. Clouds stay flat clean card cut-outs with smooth round edges. Leaves must not poke through each other.`
- **G:** `rough plaster, chipped edges, real brick and mortar, ivy and roses, clay pots, atmospheric depth haze, strong perspective depth, warm low sun. Exactly one sun.`
- **H:** `embossed cream card walls, individually cut overlapping roof shingles with thin gaps, moulded window frames with blue-grey panes, sage paper leaf vines standing off the walls and casting shadows, clear depth to the blue paper hill with the castle.`

## 고르는 기준

레퍼런스와 겹쳐 어긋남이 40px 이하(`plates_src.py`가 알려 줌), 물체 수가 같고, 해·구름이 늘지 않았고, 사람이 없다. 어긋나면 다시 뽑는다.

## 블록 그림

블록은 모서리가 몇 px만 어긋나도 티가 난다. 그림의 모서리를 재서 `block_pictures > corners`에 적으면 `block_picture.py`가 계산된 블록에 면 단위로 맞춘다.
