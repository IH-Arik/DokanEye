# Datasets

Local only — `datasets/` is git-ignored (several GB, and the videos show real people). This file records what is there, where it came from, and what we may do with it.

## Layout

```
datasets/
  videos/                         raw video clips, one folder per class
    kaggle-omarelg/{theft,normal}
    mnnit-2022/{theft,normal}
  pose/                           keypoints only (no pixels), with frame labels
    poselift/PoseLift/Json_files/data/PoseLift/{pose/{train,test}, gt/test_frame_mask}
    retails/RetailS/{RetailS_train, RetailS_test_staged, RetailS_test_realworld}/{pose, gt}
```

Class folders are always `theft/` and `normal/`, whatever the original names were.

## Sources

| Folder | Original | Content | Count | License | Notes |
|---|---|---|---|---|---|
| `videos/kaggle-omarelg` | [Kaggle — Shoplifting Videos Dataset (omarelg)](https://www.kaggle.com/datasets/omarelg/shoplifting-videos-dataset) | Staged, one room, ceiling camera, 704×576 | 324 theft, 531 normal (median 12–14 s) | **Check the Kaggle page before commercial use** | Originally `shop lifters` / `non shop lifters` |
| `videos/mnnit-2022` | [Shoplifting Dataset (2022), CV Lab, MNNIT Allahabad (Mendeley Data)](https://data.mendeley.com/datasets/r3yjf35hzr) | Staged in a computer lab, side view, 640×480 and 1920×1080 | 92 theft, 90 normal (median 11 s) | CC BY 4.0 (per a third-party listing; confirm on Mendeley) — credit the authors | Originally `shoplifting` / `normal` |
| `pose/poselift` | [PoseLift, WACV 2025](https://github.com/TeCSAR-UNCC/PoseLift) ([paper](https://arxiv.org/abs/2501.06591)) | **Real retail store** CCTV, pose only (privacy-preserving), frame-level labels; same JSON format as RetailS | train 103 · test 47 (+ labels) | Apache-2.0 | Use `Json_files/`; the same data as **pickle** in `Pickle_files/` is not needed. `STG-NF/` is the authors' model code — not run |
| `pose/retails` | [RetailS, IEEE IoT Journal](https://github.com/TeCSAR-UNCC/RetailS) | **Real retail store**, several cameras, COCO-17 keypoints as JSON, labels as `.npy` | train 942 · staged test 624 · real-world test 47 | **No license published** — research/evaluation only until the authors grant one | JSON: `{person_id: {frame: {keypoints: [x, y, c] × 17}}}` in pixels |

**Overlap:** the PoseLift test set and the RetailS real-world test set are the same 47 videos (identical files), so there are 47 distinct real-world test videos, not 94.

## What each one is for

| Use | Dataset |
|---|---|
| Accuracy of the full pipeline (video → pose → rule), incl. false-alarm rate | `videos/kaggle-omarelg` (many normal clips), `videos/mnnit-2022` (clear concealment) |
| Accuracy of the rule on **real** store footage, no YOLO needed | `pose/retails` real-world test, `pose/poselift` |
| Training a pose-sequence model later (FUTURE_WORK §2.2) | `pose/retails` train, `pose/poselift`, keypoints extracted from the video sets |

## Safety

- Downloaded data is untrusted. Never run code that came with it.
- **Pickle files can run code when loaded.** Inspect PoseLift `.pkl` files with `pickletools` first and load them only with a restricted unpickler that allows plain containers and numpy arrays.
- Load `.npy` with `allow_pickle=False`.
- Do not copy clips or frames with faces into the repo, slides or public docs.
