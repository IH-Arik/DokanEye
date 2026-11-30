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

## 1 Dec — second public CCTV video (man at a cereal shelf)

- Video: 15 s, 240×426 (portrait, low resolution), 30 FPS. Shelf on the **left** of the frame. Kept locally only.

**Run 1 — default zones (shelf area on the right):** 0 alerts. The wrist was never inside the shelf area (0 of 450 frames) because the shelf is on the other side. The zones must be set for each camera; this is what the zone editor (ZONE-2) is for.

**Run 2 — `SHELF_AREA=0.00,0.05,0.50,0.80`, no basket in view:**

| Time | What the frame shows | DokanEye | Correct? |
|---|---|---|---|
| 1.9 s | Facing the shelf, left hand moves from the shelf to the front pocket | **THEFT** 0.56 (medium) | ✅ plausible |
| 9–10 s | Reaches the shelf, hand goes to the jacket | no alert at that moment | — |
| 13.5 s | Walking away, back to the camera, left hand by the hip | **THEFT** 0.72 | ⚠️ unclear: either the 9–10 s concealment caught late, or a swinging arm while walking |

**Lessons:**
1. Zones per camera are required; with the wrong shelf side nothing is detected.
2. Pose works even at 240 px width.
3. New false-alarm risk: an arm swinging by the hip while walking away shortly after touching the shelf. Planned fix: also require the person to be roughly still while the wrist stays in the pocket area.

## 1 Dec — stand-still check added

Rule change: while the wrist stays in the pocket area, the hips may move at most 0.35 × body size; otherwise it is treated as an arm swinging while walking.

| Video | Before | After |
|---|---|---|
| 1 (bag concealment) | 2 thefts at 22.0 s, 37.3 s | 2 thefts at 22.0 s, 37.5 s — unchanged ✅ |
| 2 (cereal shelf) | thefts at 1.9 s and 13.5 s | unchanged — at 13.5 s the hips barely move in those 5 frames (walking away from the camera looks small), so it may be the 9–10 s concealment detected late |

Unit tests cover the walking case (no alert) and the standing case (alert).

## 1 Dec — automatic basket detection (YOLO-World)

Baskets are now found automatically with the open-vocabulary YOLO-World model (`yolov8s-worldv2.pt`, text prompts such as "red shopping basket"); the fixed `BASKET_ZONE` is optional. No training was needed.

| Check | Result |
|---|---|
| Real basket in the demo frame | found, 0.84, IoU 0.88 with the hand-measured box |
| Prompt choice | "plastic basket" found nothing useful; "red/blue/green shopping basket" works — prompts matter |
| Cost | 18 ms per check on the GPU, run every 5th frame |
| Video 1 (green plastic bag) | the bag was **not** taken for a basket; both thefts still caught ✅ |
| Video 2 | no basket in view, results unchanged ✅ |
| False basket | a green floor crate next to the legs was detected as "blue shopping basket" 0.75 |

**Fix for the false basket:** the area a wrist must enter now reaches only 0.15 × basket height above the box (was 0.5), so a crate on the floor can no longer cover the hip and hide a pocket theft. A regression test reproduces the crate case.

## 1 Dec — automatic shelves (zero configuration)

Shelves and fridges are now found by the same YOLO-World pass as baskets ("supermarket shelf", "store shelf with products", "refrigerator", "drinks fridge"). Because a detected shelf box often also covers the shopper, a wrist only counts as "at the shelf" when it is **inside a shelf box and reaching off the body** (outside the shoulders–hips box grown by 0.5 × body size). `SHELF_AREA` and `BASKET_ZONE` are now optional; both videos below ran with **no zones set at all**.

Look-alikes are listed as their own classes ("plastic bag", "handbag", "plastic crate"); a basket box that overlaps a more confident look-alike is dropped. This fixed a green plastic shopping bag being taken for a basket (it turned the 37.5 s theft into "normal"). The prompt "green shopping basket" was removed for the same reason.

| Video | Fixed zones (before) | Automatic, no config (now) |
|---|---|---|
| 1 — bag concealment | thefts at 22.0 s and 37.3 s | thefts at **14.9 s** (an earlier concealment the fixed shelf area missed) and **37.5 s** ✅; 22.0 s falls in the 10 s per-person cooldown after 14.9 s |
| 2 — cereal shelf | **0 alerts** with default zones; 1.9 s and 13.5 s only after hand-placing the shelf on the left | **1.9 s** and **13.1 s** with no setup ✅ |

Unit tests cover: detected shelf without a fixed area, a shelf box over the shopper's body (no reach, no alert), no shelf at all (no alerts), and the bag/basket overlap measure.
