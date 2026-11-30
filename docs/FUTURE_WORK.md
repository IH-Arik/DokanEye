# DokanEye — Future work (AI)

What we plan after v0.1 to make the AI production-grade and more useful.
Product-level items (phone app, SMS/email, roles, multi-shop) are in [REQUIREMENTS.md](../REQUIREMENTS.md); this file is about the AI.

## 1. Close the production gaps in today's AI service

| # | Gap | Risk | Fix |
|---|---|---|---|
| 1 | Accuracy is proven on only 2 public videos; false-alarm rate unknown | Wrong alerts, missed thefts | Build an evaluation set (see §2) and report precision / recall per release |
| 2 | `queue.jsonl` has no size limit while the backend is down | Disk fills with base64 snapshots | Cap by count and size; drop the oldest *normal* events first |
| 3 | No retention in `ai/data/` (file mode) | Snapshots with faces kept forever | Delete snapshots older than N days |
| 4 | Model weights download from GitHub at first start, no hash check | Fails offline; supply-chain risk | Ship pinned weights with SHA-256 check |
| 5 | Layer 3 FPS on CPU not tuned for crowded scenes | Slow on shop PCs | Measure with 3–5 people; skip layer 3 for wrists far from the pocket |
| 6 | No integration test for detector + server | Breaks unnoticed | Test that runs a short clip and checks `/status` and a recorded event |
| 7 | No limit on stream viewers | Many threads | Cap concurrent `/stream` clients |
| 8 | One camera per process, no auto-start, no Docker image | Multi-camera shops | Multi-camera worker; service install; container image |
| 9 | `evaluate` keeps tracker state across clips | Slightly skewed scores | Reset the tracker per clip |

## 2. Make theft detection more accurate

| # | Idea | How | Effect |
|---|---|---|---|
| 1 | **Data flywheel** (foundation) | Store every alert clip with the owner's "Confirmed / False alarm" decision → a labelled dataset that grows by itself | Everything below trains and is measured on this |
| 2 | **Pose-sequence model** | Small model (ST-GCN / LSTM) on 2–3 s of skeleton keypoints learns what concealment looks like, instead of hand-written thresholds. Skeleton only, no faces | Fewer false alarms; privacy-friendly |
| 3 | **Vision-LLM second opinion** | On an alert, send 3–4 frames to a vision model: "is this person hiding an item?" | Filters false alarms. Costs money per alert and sends images out — must fit the privacy promise (opt-in, blur faces) |
| 4 | **Local products and baskets** | Fine-tune on Bangladeshi products, bags and baskets. Baskets are already found by YOLO-World without training, but it also flags crates (0.75); a fine-tuned detector or "basket held by a hand" tracking would remove those | Better layer 3; fewer false baskets |
| 5 | **Better tracking** | ReID tracker (BoT-SORT) keeps the same id through occlusion | Wrist state not lost when someone passes in front |
| 6 | **Stand-still and timing refinements** | Learn `carry_seconds`, pocket frames and movement limits per shop from the flywheel data | Self-tuning per shop (REQUIREMENTS DET-6/REV-6) |
| 7 | **Speed** | Export to ONNX / TensorRT, INT8 | 2–3× FPS; several cameras on one PC |

## 3. New AI features on the same cameras

| # | Feature | Value for the owner |
|---|---|---|
| 1 | Foot traffic and shelf heatmap (people count, dwell time, busy hours) | Where to put costly items, when to add staff |
| 2 | Queue length at the counter → alert | Fewer customers leaving |
| 3 | Early warning: loitering at high-value shelves, repeated reaching, looking around | Send staff before the theft |
| 4 | Camera tamper: covered, moved or blurred camera | Thieves often block the camera first |
| 5 | After-hours intrusion alert | Night security at no extra hardware cost |
| 6 | Empty shelf / out-of-stock | Fewer lost sales |
| 7 | Fall detection (pose) | Customer safety, e.g. elderly customers in pharmacies |
| 8 | Daily summary in Bangla (LLM): "3 alerts today, mostly Shelf B, 6–8 pm" | No reports to read |
| 9 | Cash drawer opened without a sale | Catches staff theft too |

## 4. Production ML practice

- Fixed evaluation set; precision / recall reported for every model or threshold change; release blocked if worse.
- Model and threshold versioning with rollback.
- Per-shop dashboard of alert volume and false-alarm rate (drift).
- Privacy: no face recognition; skeleton-only storage where possible; anything that leaves the shop is opt-in.

## Suggested order

1. Data flywheel + evaluation set (§2.1, §4) — needed by everything else.
2. Pose-sequence model (§2.2) and production gaps 2–4, 6 (§1).
3. Foot traffic / heatmap and camera tamper (§3.1, §3.4) — easy, sellable.
4. Vision-LLM second opinion (§2.3) once the privacy design is agreed.
