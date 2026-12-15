# Customer page video

A 56-second, phone-shaped (1080 × 2340) video in Arabic and English for the customer page's hero (ADR-0021 amendment
2026-12-14). It sells speed: an organiser books on the website, the guest drops the car at the door and gets the ticket,
requests it from the seat, a valet takes it from the open list, and the car is ready and handed over after the ticket
and plate are matched. The close names what each side gains and gives the two ways to book.

- **Structure:** each step opens with a full-screen card (what happens, in words), then its real screens play at full
  size: the website, the guest's WhatsApp and the valet app.
- `promo.html`: the animation. Every frame is a function of time (`seek(t)`); `SOUNDS` lists the sound cues. To watch it
  live (silent), open `promo.html?lang=ar&play=1` (or `lang=en`).
- `audio.py`: synthesises the soundtrack from those cues: soft music, taps, typing, sent and received messages, the
  notification, whooshes, success chimes. Nothing is sampled, so there is nothing to license.
- `render.cjs`: renders frames and sound to MP4 (H.264 + AAC, 30 fps, loudness −16 LUFS). It needs Google Chrome,
  ffmpeg and uv.
  ```bash
  node marketing/video/render.cjs ar marketing/video/out/sallimhum-ar.mp4
  node marketing/video/render.cjs en marketing/video/out/sallimhum-en.mp4
  ```
- `assets/card-*.jpg`: the guest's digital card, drawn by the product's own renderer (`messaging/card.py`). It uses
  the sample ticket #027, plate «س ل م 1» and "Hospitality Hall".

**What it shows**
- The guest messages are the catalogue's wording (`messaging/catalogue.py`):
  - `guest.ticket`, `guest.parked_photo`, `guest.queued`;
  - `guest.accepted`, `guest.car_ready`, `guest.delivered`.
- The valet labels are the app's own: «سيارات بانتظار الإحضار», «سأحضرها», «مهمتك الحالية».
- The website booking is ADR-0029's form, and its answer is the on-page reference only: nothing is sent to WhatsApp.
- No numbers are claimed: no times saved, no counts.
- The scenes carry «مثال توضيحي برقم تذكرة تجريبي» / "Sample with a made-up ticket number".

- Message times (8:02 pm … 11:35 pm) are illustrative.

The page serves 720 × 1560 copies with a poster each, from `apps/web/public/video/`:
```bash
ffmpeg -i marketing/video/out/sallimhum-ar.mp4 -vf scale=720:1560:flags=lanczos -c:v libx264 -preset slow -crf 26 \
  -pix_fmt yuv420p -c:a aac -b:a 112k -movflags +faststart apps/web/public/video/sallimhum-ar.mp4
ffmpeg -ss 22 -i marketing/video/out/sallimhum-ar.mp4 -frames:v 1 -vf scale=720:1560 -q:v 4 apps/web/public/video/sallimhum-ar.jpg
```
(and the same for `en`). Each web copy must stay under 4.5 MB, Vercel’s response limit. If the catalogue wording changes, update `promo.html` and render both languages again.
