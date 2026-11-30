# DokanEye — Pitch Arena script (30 November)

Target: about 6 min 45 s, leaving a little buffer inside the 7 minutes. Times are per slide.

---

## 1. Title — 0:20

Assalamu alaikum, good evening. I am Md Ittesaf Hossain.
My project is **DokanEye — the shop's extra eye.**
It watches a shop's camera and tells the owner the moment a product goes into a pocket instead of the basket.

## 2. The problem — 0:50

Think of a small super shop or a pharmacy in our area.
The owner is at the counter, taking money, packing bags.
At the same time, a customer at the back slips a small item into his pocket.
Most of these shops already have CCTV. But nobody watches the screen all day.
So the loss is found later — at stock count, or never.
Every pocketed item is pure loss on a thin margin, and one person simply cannot watch every shelf and serve customers.

## 3. What exists today — 0:45

Today shops use three things.
**Plain CCTV** — it records, but it gives no live alert.
**A guard, or the owner watching** — that costs a monthly salary, and one person still cannot see every shelf.
**AI theft products**, like Veesion — they exist, but they are built for big retailers and are out of reach for a small shop.
So the gap is clear: **a cheap, local tool that turns the camera a shop already has into a live alert.**

## 4. The solution — 0:50

That is DokanEye.
It follows the customer's **hand**, not the product.
Hand goes from the shelf into the basket — normal, nothing happens.
Hand goes from the shelf into a pocket — a red alert on screen, with a photo saved to the log.
Because it tracks the hand, it works for **any product** — no training for every item in the shop.
The name is simple: *Dokan* plus *Eye*, easy for every shop owner here.
For this challenge, I build the small version: one camera, one person at a time.

## 5. What the owner sees — 0:50

Before writing any code, I designed the screens with Claude Design.
On the left is the counter screen: the live camera, the person, the hand path, and a red banner the moment it happens.
On the right is the owner's phone — the same alert, **in Bangla**, with the photo, even when the app is closed.
If the phone has no internet, an SMS goes out instead.
Then the owner checks and decides with one tap: confirmed theft, or false alarm.
One important rule: an alert means **"please check"** — DokanEye never calls anyone a thief.

## 6. Development plan — 0:50

The stack is Python, YOLO-pose for wrists and hips, OpenCV, Flask and MongoDB.
I build it in five steps: track the wrists and hips; mark the shelf area and basket zone; the theft rule — shelf to pocket — with tests; save a snapshot and the event log; and a web page with login, live feed and the log.
AI is my team: Claude Code plans each task, writes the boilerplate, tests and reviews. I approve every plan, read every change, and tune the theft rule myself.
Everything is in Git with small commits, and the rules for the AI are written in CLAUDE.md.

## 7. Deployment plan — 0:40

Tomorrow, everything runs on my laptop — Flask and MongoDB in Docker. Zero cost.
After that, it has two parts.
**Each shop** gets a small PC that runs detection on the cameras it already has — so live video **never leaves the shop**.
Only alerts, snapshots and short clips go up to **one central server on AWS in Mumbai**: EC2 for the web app, MongoDB for the events, S3 for photos and clips, and SES for email.
That is how an owner with **many shops** sees all of them in one place — for roughly 15 to 30 dollars a month in a five-shop pilot.

## 8. Sales plan — 0:50

Who pays? Owners of small and mid-size shops that already have CCTV.
The price I am planning is about **1,000 taka per camera per month**, plus a 5,000 taka setup — compared with a guard's salary of roughly 12 to 15 thousand a month.
How do I reach them? Mainly through **CCTV installers** — they are already in every shop, so they sell DokanEye with each installation and earn a commission.
Plus live demos in local markets, and shop-owner groups.
My first step is a free one-month pilot in five shops, to get real numbers.

## 9. Build target for tomorrow — 0:40

Tomorrow I will show this live.
Camera, pose, the rule, the alert, and the log page.
I take a bottle from the shelf and put it in the basket — **NORMAL**.
Then I take it and put it in my pocket — **THEFT**, with a snapshot in the log.
After that, more layers will cut false alarms: checking that the hand really held something, and a second-opinion AI model.

## 10. Thank you — 0:15

Thank you. I would love your feedback —
what I should **keep**, what I should **change**, and any question that tests the idea.

---

### While receiving feedback (3 minutes)

- Write every point down. Do not argue.
- Say: "Thank you, that is a good point — I will think about it."
- Explain choices later in `FEEDBACK.md`.
