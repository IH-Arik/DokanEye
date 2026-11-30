# Detection results

How DokanEye's AI performed on real video. Updated as new clips are tested.

## 1 Dec — real CCTV shoplifting video (public footage)

- Video: 38 s, 636×360, 25 FPS, ceiling camera in a convenience-store aisle. Kept locally only (not in the repo: it shows real people).
- Settings: defaults from `ai/.env.example` (`SHELF_AREA=0.60,0.05,1.00,0.70`, `BASKET_ZONE` unused here), layer 3 on, `yolo11n-pose` + `yolo11n` on an RTX 2060 SUPER.

| Time | What happens in the video | DokanEye | Confidence (layers 1 → 3) | Correct? |
|---|---|---|---|---|
| 0–8 s | People walk past | no alert | — | ✅ |
| 9–15 s | Man in a blue hat, hand near his jacket | no alert | — | ⚠️ not sure what he does; not counted |
| 22.0 s | Woman takes an item from the fridge and puts it in the bag held at her hip | **THEFT** | 0.98 → 0.98 | ✅ |
| 37.3 s | Same woman, second item into the bag | **THEFT** | 0.96 → 0.96 | ✅ |

**Result:** 2 of 2 clear concealments caught, 0 false alerts on people walking past.
The wrist was in the shelf area in 446 of 951 frames, so the rule had plenty of chances to misfire and did not.

**What this shows:** a bag held at the hip falls inside the pocket area, so bag concealment at hip height is caught by the same pose rule (planned as v2 in `REQUIREMENTS.md` DET-7, partly covered already).

**Limits of this test:** one video, no "normal" basket cases and no phone-from-pocket cases, so the false-alarm rate is not measured yet. Next: the iPhone clips (`basket_*`, `pocket_*`, `other_*`) with `python -m dokaneye_ai.evaluate ../data/clips`.
