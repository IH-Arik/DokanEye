# DokanEye — Requirements

## 1. Context

Small shops in Bangladesh (super shops, pharmacies, cosmetics and mobile-accessory shops) lose stock to shoplifting.
Most already have CCTV, but nobody watches the screen all day. Footage is only checked after a loss is noticed.

## 2. Users

| User | Need |
|---|---|
| Shop owner | Know immediately when someone pockets a product, with photo proof |
| Shop staff / cashier | A clear on-screen alert while serving customers |
| CCTV installer (partner) | Add DokanEye to cameras they already install |

## 3. Core rule

- Customer picks a product and puts it in a **basket zone** → **NORMAL**.
- Customer picks a product and it disappears near the **hip / pocket area** → **THEFT** alert.

## 4. Functional requirements (build target, v0.1)

| ID | Requirement | Priority |
|---|---|---|
| FR-1 | Read live video from a webcam (camera index) or a video file | Must |
| FR-2 | Detect products and the person's wrists and hips in each frame | Must |
| FR-3 | Let the owner mark a fixed basket zone on screen (config) | Must |
| FR-4 | Track the product held in hand and decide NORMAL or THEFT when it disappears | Must |
| FR-5 | On THEFT: show a red alert on screen and save a snapshot | Must |
| FR-6 | Store each event (time, type, snapshot path, confidence) in SQLite | Must |
| FR-7 | Web page: live feed + event log with snapshots | Must |
| FR-8 | Demo data: 20 realistic events so the log looks alive | Must |
| FR-9 | Mark an event as "false alarm" from the log page | Should |

## 5. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | Runs on a normal laptop CPU at ≥ 5 FPS (no GPU needed) |
| NFR-2 | Alert shown within 2 seconds of the event |
| NFR-3 | Video stays on the shop's machine; only event snapshots are stored |
| NFR-4 | No secrets in code; config via `.env` |
| NFR-5 | Code passes `ruff check` and `ruff format`; core rule has unit tests |
| NFR-6 | One command to install and one to run (see `DEPLOY.md`) |

## 6. Out of scope (v0.1)

- Multiple cameras, crowded scenes, multiple people at once
- SMS / mobile push notifications
- User login, payments, multi-shop cloud dashboard
- Training a custom model (pretrained models only)
- Bag (not pocket) concealment, self-checkout fraud

## 7. Acceptance criteria (Demo Day)

1. Presenter puts a bottle into the basket zone → screen shows **NORMAL**, event logged.
2. Presenter puts the bottle into a pocket → screen shows **THEFT**, snapshot saved, event logged.
3. Log page shows the 20 demo events plus the live ones.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Hand hides the product before it reaches the pocket → wrong decision | Use the last known position over several frames; tune thresholds; log confidence |
| False accusation of an innocent customer | Product is an *alert for staff to check*, never an automatic accusation; snapshot for human review |
| Privacy | Video is processed locally, not uploaded; show a "camera in use" notice in the shop |
