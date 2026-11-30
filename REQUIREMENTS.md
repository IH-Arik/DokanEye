# DokanEye — Requirements

> What a real shop owner needs from DokanEye, and which part we build when.
> Release tags: **v0.1** = challenge build (1 December) · **v1** = pilot in 5 shops · **v2** = paid product.
> Priority: **Must / Should / Could** (MoSCoW) within each release.

## 1. Context

Small and mid-size shops in Bangladesh (super shops, pharmacies, cosmetics and mobile-accessory shops) lose stock to shoplifting.
Most already have CCTV (often a DVR/NVR with 4–16 cameras), but nobody watches the screen all day, so footage is checked only after a loss is noticed.
DokanEye turns those cameras into a live alert: **product into the basket = normal, product into a pocket = theft alert with a photo.**

## 2. Who uses it

| Persona | Who | What they want | Where they use it |
|---|---|---|---|
| **Owner** | Owns 1–3 shops, often not at the shop, phone-first, prefers Bangla | Know about theft immediately, see proof, see daily loss, control who sees footage | Phone (mobile web), sometimes the shop PC |
| **Manager / cashier** | Runs the floor and the counter | A clear alert while serving, one tap to say "checking" or "false alarm" | Counter screen (shop PC / monitor) |
| **Guard** (bigger shops) | Walks the floor | Know which shelf to go to, right now | Phone |
| **CCTV installer** (partner) | Installs cameras and DVRs | Connect existing cameras fast, draw zones, test, hand over | Laptop on site |
| **DokanEye admin** (us) | Support team | See which shops are online, help remotely, update software | Admin panel |
| **Customer** (affected, not a user) | Shoppers on camera | Not wrongly accused, privacy respected | — |

## 3. How it is used (key journeys)

1. **Setup day (installer, ~30 min):** create the shop → add cameras (USB or the DVR's RTSP stream) → draw basket, counter and exit zones on each camera → run a test (put an item in a basket and in a pocket) → create the owner's account → hand over.
2. **Normal day (staff):** DokanEye runs in the background. On theft, the counter screen turns red with a sound and a snapshot; the owner's phone gets the alert. Staff taps **"I am checking"**, looks, then marks **Confirmed** or **False alarm**.
3. **End of day (owner):** opens the daily summary: alerts, confirmed thefts, estimated loss, which shelf is the hotspot.
4. **Dispute (owner):** exports the snapshot or short clip of one event, with time and camera, as evidence.

## 4. Functional requirements

### A. Accounts, login and roles

| ID | Requirement | Release | Priority |
|---|---|---|---|
| AUTH-1 | Owner logs in with username + password before seeing any camera or snapshot | v0.1 | Must |
| AUTH-2 | Passwords stored only as a strong hash (never plain text); no default password | v0.1 | Must |
| AUTH-3 | Session expires after inactivity; logout button; login rate-limited after failed attempts | v0.1 | Must |
| AUTH-4 | Roles: Owner (everything), Manager (alerts, review, reports), Staff (live alerts only), Installer (setup only, time-limited) | v1 | Must |
| AUTH-5 | Owner invites staff and removes them; removed users lose access at once | v1 | Must |
| AUTH-6 | Login with phone number + OTP (common in Bangladesh) | v1 | Should |
| AUTH-7 | Password reset via phone OTP | v1 | Must |
| AUTH-8 | Audit log: who viewed, exported or deleted which snapshot, and when | v1 | Should |
| AUTH-9 | Two-factor login for owners | v2 | Could |

### B. Shops and cameras

| ID | Requirement | Release | Priority |
|---|---|---|---|
| CAM-1 | Use one USB webcam or a video file as the camera source | v0.1 | Must |
| CAM-2 | Add cameras from an existing DVR/NVR/IP camera via RTSP URL, with a "test connection" button | v1 | Must |
| CAM-3 | Name each camera and shelf (e.g. "Cam 2 · Cosmetics shelf") | v1 | Must |
| CAM-4 | Camera health: show and alert when a camera goes offline or the view is blocked | v1 | Must |
| CAM-5 | Several cameras per shop (4–16) on one shop PC | v1 | Must |
| CAM-6 | Several shops under one owner account | v2 | Should |

### C. Zones

| ID | Requirement | Release | Priority |
|---|---|---|---|
| ZONE-1 | One fixed shelf area and one fixed basket zone per camera, set in config | v0.1 | Must |
| ZONE-2 | Draw and edit zones on the camera image with the mouse | v1 | Must |
| ZONE-3 | Zone types: basket/trolley, counter (item handed to cashier = normal), exit, ignore (e.g. staff-only area) | v1 | Should |

### D. Detection

| ID | Requirement | Release | Priority |
|---|---|---|---|
| DET-1 | Track the person's wrists and hips in each frame with pretrained YOLO-pose. Follow the hand, not the product, so any product works without custom training | v0.1 | Must |
| DET-2 | Pose rule: wrist reaches the shelf area, then within a few seconds enters the basket zone → NORMAL, or the pocket area next to the hip and stays several frames → THEFT. In v0.1 the basket zone is a fixed area (basket placed on a table) | v0.1 | Must |
| DET-3 | Store a confidence score with every decision; show it as a level (low / medium / high) plus the score, never as "% sure" — it is not a probability of theft | v0.1 | Must |
| DET-8 | Hand check: crop around the wrist to confirm something was in the hand before and the hand is empty after (cuts phone/wallet false alarms) | v1 | Should |
| DET-9 | Second opinion: a pretrained shoplifting action model (skeleton or video) scores each alert clip and adjusts confidence | v1 | Could |
| DET-10 | Track a carried basket (custom-trained detector) | v1 | Could |
| DET-4 | Sensitivity setting per camera (fewer false alarms vs. catch more) | v1 | Should |
| DET-5 | Several people in view at once, each tracked separately | v1 | Must |
| DET-6 | Working-hours schedule (detect only while the shop is open) | v1 | Could |
| DET-7 | Concealment into a bag, under clothes, or into a sleeve | v2 | Should |

### E. Alerts

| ID | Requirement | Release | Priority |
|---|---|---|---|
| ALT-1 | On THEFT: red on-screen alert with time, camera and snapshot within 2 seconds | v0.1 | Must |
| ALT-2 | Staff can acknowledge ("I am checking") | v0.1 | Should |
| ALT-3 | Alert sound on the counter screen (can be muted) | v1 | Must |
| ALT-4 | Push alert with snapshot to owner and manager phones, also when the app is closed or in the background (lock-screen notification, banner over other apps) | v1 | Must |
| ALT-5 | Short clip (about 5 s before and after) saved with each alert | v1 | Should |
| ALT-6 | No duplicate alerts for the same event (cooldown) | v1 | Must |
| ALT-7 | Automatic phone call to the owner if nobody checks within 5 minutes | v2 | Could |
| ALT-8 | Theft alerts can ring even in silent mode (owner turns this on). Android first; iPhone needs Apple's critical-alert approval | v1 | Should |
| ALT-9 | SMS fallback if the phone app has not confirmed the push within 30 s: event ID, camera, time, second in the clip, area in the frame, confidence level — never a customer photo. Sent from a real phone number (shop SIM) so replies work | v1 | Must |
| ALT-16 | Email every theft alert to the owner (and manager if set) with the snapshot and 10 s clip attached, as evidence; needs internet, so it never replaces SMS | v1 | Must |
| ALT-17 | The phone app confirms each push it receives back to the shop PC; no confirmation = not delivered | v1 | Must |
| ALT-10 | When the shop internet is down, SMS goes out through a USB GSM modem on the shop PC; push alerts wait in a queue and send when the internet returns | v1 | Must |
| ALT-11 | Replying "1" to the SMS marks the alert "I am checking", "2" marks it a false alarm | v1 | Should |
| ALT-12 | If nobody checks within 2 minutes, SMS the manager; all wait times configurable | v1 | Should |
| ALT-13 | Delivery log per alert: channel used, delivery time, who checked and how | v1 | Should |
| ALT-14 | Clip viewer marks the theft second on the timeline and can zoom to the area in the frame | v1 | Should |
| ALT-15 | Phone pairs with the shop by QR code or one-time 6-digit code (expires in 10 min, owner only) | v1 | Must |

### F. Event review

| ID | Requirement | Release | Priority |
|---|---|---|---|
| REV-1 | Event log: time, camera, product, where it went, result, confidence, snapshot | v0.1 | Must |
| REV-2 | Filter by result (theft / normal / false alarm) | v0.1 | Must |
| REV-3 | Mark an alert as **Confirmed theft** or **False alarm** | v0.1 | Should |
| REV-4 | Add a note to an event (e.g. "customer paid after being asked") | v1 | Could |
| REV-5 | Filter by date range and camera; search | v1 | Should |
| REV-6 | False-alarm marks are used to tune thresholds per shop | v2 | Could |

### G. Reports

| ID | Requirement | Release | Priority |
|---|---|---|---|
| REP-1 | Today's counts: normal, theft alerts, false alarms | v0.1 | Should |
| REP-2 | Daily summary sent to the owner at closing time | v1 | Should |
| REP-3 | Weekly trend and hotspot shelves / hours | v2 | Could |
| REP-4 | Estimated loss saved (owner enters item prices) | v2 | Could |

### H. Evidence, privacy and fairness

| ID | Requirement | Release | Priority |
|---|---|---|---|
| PRIV-1 | Video is processed on the shop's own computer; live video is never uploaded. Only alert snapshots and clips leave it, encrypted, to the owner's and manager's own phones and email | v0.1 | Must |
| PRIV-2 | Only alert snapshots/clips are stored; continuous recording stays with the existing DVR | v0.1 | Must |
| PRIV-3 | Every alert says "check before acting" — DokanEye never labels a person a thief by itself | v0.1 | Must |
| PRIV-4 | Snapshots auto-delete after a set number of days (default 30) | v1 | Must |
| PRIV-5 | Export one event (snapshot/clip + time + camera) for evidence, marked with shop name and export time | v1 | Should |
| PRIV-6 | "CCTV and AI monitoring in use" notice for the shop door, provided in Bangla and English | v1 | Should |
| PRIV-7 | No face recognition and no customer identity, ever | all | Must |
| PRIV-8 | Optional face blur in stored snapshots | v2 | Could |

### I. Setup, settings and operations

| ID | Requirement | Release | Priority |
|---|---|---|---|
| OPS-1 | Config via `.env` (camera, port, paths); no secrets in code | v0.1 | Must |
| OPS-2 | One command to install and one to run (see `DEPLOY.md`) | v0.1 | Must |
| OPS-3 | Starts automatically when the shop PC boots and restarts itself after a crash or power cut | v1 | Must |
| OPS-4 | Works without internet; alerts queue and send when the connection returns | v1 | Must |
| OPS-5 | Interface in Bangla and English | v1 | Should |
| OPS-6 | Time zone Asia/Dhaka, 12-hour time option | v1 | Should |
| OPS-7 | Remote health check and software update by DokanEye support | v2 | Should |
| OPS-8 | Subscription billing with bKash / Nagad, free trial | v2 | Should |

## 5. Non-functional requirements

| ID | Area | Requirement |
|---|---|---|
| NFR-1 | Performance | ≥ 5 FPS per camera on a normal CPU (Core i3-class, 8 GB RAM, no GPU) in v0.1; alert within 2 s |
| NFR-2 | Reliability | Survives camera disconnects and restarts without losing stored events |
| NFR-3 | Security | Hashed passwords, CSRF protection on forms, login rate limit, input validation on every web input, snapshots served only to logged-in users |
| NFR-4 | Privacy | Follow applicable Bangladesh data-protection rules; keep the minimum data for the shortest time |
| NFR-5 | Usability | A staff member understands an alert in under 5 seconds; buttons ≥ 44 px; works on a low-end Android phone browser |
| NFR-6 | Code quality | `ruff check` and `ruff format` pass; the theft rule and login have unit tests |
| NFR-7 | Portability | Runs on Windows and Linux; Python 3.11+ |

## 6. Release scope at a glance

| | v0.1 (challenge, 1 Dec) | v1 (pilot, 5 shops) | v2 (paid product) |
|---|---|---|---|
| Cameras | 1 webcam / video file | DVR/NVR via RTSP, 4–16 per shop | Several shops |
| Login | Owner username + password | Roles, staff invites, phone OTP | 2FA |
| Zones | 1 basket zone in config | Draw zones; counter / exit / ignore | — |
| Detection | 1 person, pocket rule | Several people, sensitivity | Bags, sleeves |
| Alerts | On-screen + snapshot | Push (app closed too), email with clip, SMS fallback, GSM modem when offline, SMS reply | Phone call escalation |
| Review | Log, filter, mark false alarm | Notes, date filter, export | Self-tuning |
| Ops | Local run | Auto-start, offline queue, Bangla UI | Remote updates, billing |

## 7. Acceptance criteria (v0.1, Demo Day)

1. Opening the app asks for login; wrong password is refused; snapshots cannot be opened without logging in.
2. Presenter puts a bottle into the basket zone → screen shows **NORMAL**, event logged.
3. Presenter puts the bottle into a pocket → screen shows **THEFT** within 2 s, snapshot saved, event logged.
4. Event log shows the 20 demo events plus the live ones; filtering and "mark false alarm" work.
5. `ruff check .` passes and `pytest` passes.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Hand hides the product before it reaches the pocket → wrong decision | Use the last known position over several frames; tune thresholds; store confidence |
| False accusation of an innocent customer | Alert is a prompt for staff to check, never an accusation (PRIV-3); false-alarm marking |
| Privacy complaints | Local processing, short retention, no face recognition, door notice |
| Old shop PCs too slow | Small models, lower frame rate, process every Nth frame |
| Power cuts and weak internet | Auto-restart, offline queue (v1) |

## 9. Questions to check with a real shop owner

1. How often do you notice items missing? Roughly how much per month?
2. Which products go missing most, and from which shelf?
3. Who would watch the alert: you, the cashier, or a guard?
4. Would you want alerts on your phone when you are not in the shop? WhatsApp, SMS or app?
5. What do you do today when you suspect someone?
6. How many false alarms per day would make you stop using it?
7. Would you pay 1,000 BDT per camera per month? What would you pay?
8. Who installed your CCTV? Would you trust them to set this up?
