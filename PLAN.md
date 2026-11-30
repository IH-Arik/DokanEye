# PLAN — DokanEye

> Status: draft for Pitch Arena (30 November). Numbers marked *(est.)* are estimates to verify.

## 1. Problem

Small shops lose products to shoplifting because customers slip items into their pockets, and the owner cannot watch every shelf while serving at the counter.
CCTV records it, but nobody sees it live, so the loss is found only later, with no one to stop.

**Who has it:** owners of small super shops, pharmacies, cosmetics and mobile-accessory shops.

## 2. What exists today

| Solution | How it works | Where it falls short |
|---|---|---|
| Plain CCTV | Records video; owner checks footage later | No live alert; nobody watches the screen; loss found too late |
| Security guard / owner watching | A person watches the floor and mirrors | Costs a monthly salary; one person cannot watch all shelves |
| AI retail-theft products (e.g. Veesion) | Cloud/AI action recognition on CCTV | Built for large retailers; pricing and setup out of reach for a small shop |

**Gap:** a cheap, local tool that turns the camera a shop already has into a live "pocket vs basket" alert.

## 3. Solution and name

**DokanEye** — the shop's extra eye.

> DokanEye watches the shop camera and alerts the owner with a photo the moment a customer puts a product in their pocket instead of the basket.

It follows the customer's **hand**, not the product, so it works for any item: hand from shelf into the basket = normal, hand from shelf into a pocket = alert.

**Small task for this challenge:** a single-camera demo app that shows NORMAL when the hand goes from the shelf into the basket zone and THEFT (with snapshot and log entry) when it goes into a pocket.

## 4. Development plan

**Tools:** Python, ultralytics YOLO-pose (pretrained), OpenCV, Flask, MongoDB, pytest, ruff, Git/GitHub, Claude Code, Claude Design (UI).

**Detection in layers** (each layer cuts false alarms; v0.1 builds layers 1 and 2):

1. Pose rule: wrist reaches the shelf area, then enters the pocket area next to the hip within a few seconds → suspicious.
2. Basket zone: wrist goes from shelf into the basket zone → normal.
3. Hand check (v1): crop around the wrist — something in hand before, empty after.
4. Second opinion (v1): pretrained shoplifting action model scores the clip.
5. Self-tuning (v1/v2): "false alarm" marks adjust each shop's thresholds.

**Tasks (in order):**

1. Read webcam frames; track wrist and hip keypoints (YOLO-pose).
2. Configurable shelf area and basket zone.
3. Theft rule: shelf → pocket or shelf → basket (pure function + tests).
4. On THEFT: snapshot + save event to MongoDB.
5. Flask page: owner login, live feed + event log; 20 demo events.
6. Lint, review, README, DEPLOY.md.

**How AI helps:** AI plans each task, writes boilerplate (detection loop, Flask, MongoDB), writes tests and reviews code.
I approve every plan, tune the theft-rule thresholds myself and review every change before commit.

## 5. Deployment plan

- **Demo (1 December):** everything on my laptop — Flask at `localhost:5000`, MongoDB in Docker, snapshots in a local folder. Cost 0.
- **Pilot and beyond — two parts:**
  - **Each shop (edge):** a small PC inside the shop runs detection on the existing CCTV / IP cameras. Live video never leaves the shop; only alerts, snapshots and 10 s clips are sent up. Mini PC one-time ~25,000–35,000 BDT *(est.)*, or reuse the shop's PC; electricity + internet ~300–500 BDT / month *(est.)*.
  - **Central server on AWS (Mumbai, `ap-south-1`):** one place for an owner with many shops.
    - **EC2** — web app + API: login, all shops in one dashboard, event log, reports, push/email/SMS.
    - **MongoDB** — events, shops, cameras, users (self-hosted on EC2 at first, managed later).
    - **S3** — snapshots and clips, private, shared by short-lived links; auto-delete after 30 days.
    - **SES** — alert emails with snapshot and clip.
    - Rough cost for a 5-shop pilot: ~$15–30 / month *(est., check AWS pricing)*.
- Lightsail is an option to compare later; not decided.

## 6. Sales plan

- **Who pays:** owners of small and mid-size shops that already have CCTV.
- **Price:** setup 5,000 BDT + 1,000 BDT per camera per month *(est.)*, compared with a guard's salary of ~12,000–15,000 BDT / month *(est.)*.
- **How to reach them:**
  1. Partner with CCTV installers: they sell DokanEye with every installation and earn a commission.
  2. Walk-in live demos in local markets.
  3. Shop-owner Facebook groups and market associations.
- **First step:** free 1-month pilot in 5 shops to collect real numbers (alerts per month, items saved).

## Build target (what I will show on 1 December)

Live webcam demo: bottle from shelf into basket → **NORMAL**; bottle from shelf into pocket → **THEFT** + snapshot + log entry.
