# Customer templates: copy-paste checklist

16 templates: each message once in **English** (plain name) and once in **Arabic** (same name + `_ar`), like
`booking_confirmed` / `booking_confirmed_ar`. All **Utility**. The wording matches what the app
sends (`services/api/messaging/catalogue.py`); copy it exactly.

## Schedule: every template at a glance

All: category **Utility**, type **Default**, **no footer** (leave Footer empty), variables of type **Number**.

| # | Name | Language | Header | Body | Footer | Buttons | Samples |
|---|---|---|---|---|---|---|---|
| 1 | `guest_ticket_ar` | Arabic | — | استلمنا مركبتك ونقوم بركنها الآن ضمن خدمة صف السيارات. تذكرتك \*{{1}}\* في \*{{2}}\*. سنرسل لك بطاقة مركبتك بعد ركنها، وعندما تكون مستعدا للمغادرة اطلب سيارتك من الزر أدناه. | — | Quick reply: «اطلب سيارتي» | {{1}} = #012, {{2}} = قاعة الاحتفالات |
| 2 | `guest_ticket` | English | — | We have received your car and are parking it now as part of our valet service. Your ticket is \*{{1}}\* at \*{{2}}\*. We will send you your car card once it is parked, and when you are ready to leave, request your car with the button below. | — | Quick reply: "Request my car" | {{1}} = #012, {{2}} = Main hall |
| 3 | `guest_parked_photo_ar` | Arabic | **Image** (upload any JPG as sample) | تم ركن مركبتك، وهذه بطاقتها الخاصة بتذكرة \*{{1}}\*. مركبتك في موقف آمن ضمن خدمة صف السيارات، وعندما تكون مستعدا للمغادرة اضغط زر اطلب سيارتي أدناه. | — | Quick reply: «اطلب سيارتي» | {{1}} = #012 |
| 4 | `guest_parked_photo` | English | **Image** (upload any JPG as sample) | Your car is parked, and here is its card for ticket \*{{1}}\*. Your car is in a safe spot with our valet service; when you are ready to leave, tap the Request my car button below. | — | Quick reply: "Request my car" | {{1}} = #012 |
| 5 | `guest_accepted_ar` | Arabic | — | جار إحضار مركبتك الآن، وسنرسل لك رسالة عند وصولها إلى نقطة التسليم. | — | — | — |
| 6 | `guest_accepted` | English | — | Your car is being retrieved. We will notify you when it reaches the pickup point. | — | — | — |
| 7 | `guest_car_ready_ar` | Arabic | — | مركبتك جاهزة وبانتظارك عند \*{{1}}\* (تذكرة صف السيارات \*{{2}}\*). شكرا لاستخدامك خدمة صف السيارات. | — | — | {{1}} = البوابة الرئيسية, {{2}} = #012 |
| 8 | `guest_car_ready` | English | — | Your car is ready and waiting for you at \*{{1}}\* (valet ticket \*{{2}}\*). Thank you for using our valet service. | — | — | {{1}} = Main gate, {{2}} = #012 |
| 9 | `guest_delivered_ar` | Arabic | — | تم تسليم مركبتك، نتمنى لك طريقا آمنا. كيف كانت خدمتنا اليوم؟ | — | **Complete flow** (Flow): «قيّم الخدمة» → rating Flow, screen `RATING` | — |
| 10 | `guest_delivered` | English | — | Your vehicle has been handed over. Safe travels. How was our service? | — | **Complete flow** (Flow): "Rate our service" → rating Flow, screen `RATING` | — |
| 11 | `guest_parked_ar` | Arabic | — | تم ركن مركبتك في موقف آمن ضمن خدمة صف السيارات، تذكرتك \*{{1}}\*. عندما تكون مستعدا للمغادرة اضغط زر اطلب سيارتي أدناه. | — | Quick reply: «اطلب سيارتي» | {{1}} = #012 |
| 12 | `guest_parked` | English | — | Your car is parked in a safe spot with our valet service, ticket \*{{1}}\*. When you are ready to leave, tap the Request my car button below. | — | Quick reply: "Request my car" | {{1}} = #012 |
| 13 | `guest_withdrawn_ar` | Arabic | — | تم إلغاء طلب إحضار مركبتك للتذكرة \*{{1}}\*، ومركبتك ما زالت مركونة بأمان. يمكنك طلبها مرة أخرى في أي وقت. | — | — | {{1}} = #012 |
| 14 | `guest_withdrawn` | English | — | Your retrieval request for ticket \*{{1}}\* was withdrawn. Your car is still safely parked; you can request it again any time. | — | — | {{1}} = #012 |
| 15 | `guest_cancelled_ar` | Arabic | — | تم إلغاء التذكرة \*{{1}}\*. إذا كان لديك أي استفسار يرجى التواصل مع فريق الخدمة. | — | — | {{1}} = #012 |
| 16 | `guest_cancelled` | English | — | Ticket \*{{1}}\* has been cancelled. Please contact the service team if you have any questions. | — | — | {{1}} = #012 |

## Rules for every submission
- WhatsApp Manager → Message templates → **Create template** → **Utility** → **Default** → Next.
- **Name**: English text → the plain name (e.g. `guest_delivered`), language **English** (NOT `English (US)`).
  Arabic text → the name + `_ar` (e.g. `guest_delivered_ar`), language **Arabic**.
- **Variable type**: Number, so variables are `{{1}}`, `{{2}}`.
- **Samples**: Meta asks for an example per variable. In the **Arabic** templates use Arabic samples: ticket
  `#012`, place `قاعة الاحتفالات`, pickup point `البوابة الرئيسية`. In the English ones: `#012`, `Main hall`, `Main gate`.
- **Bold:** the variables are bold, written `*{{1}}*` (one asterisk each side, no spaces inside). Type them
  exactly as below.
- **Arabic texts (revised 2026-12-16 after a rejection):** no diacritics, no «» marks, no emoji, and nothing
  that reads like a code (Meta classed «رقم تذكرتك … أظهر … للموظف» and "Show ticket 012 to the attendant" as
  Authentication). English texts reworded the same way. Paste them exactly.
  If Meta still says "Category does not match", press Cancel (never submit it) and send a screenshot.
- **Buttons**: type **Quick reply**, in the order given. Leave out any button not listed.
- Fastest: submit one, then on its row **⋯ → Duplicate**, change the name, language, body and button text.

Order of work: 1 → 5 first (one full car journey), then 6 → 8.

---

## 1. `guest_ticket` (English) and `guest_ticket_ar` (Arabic) (the first message after the valet registers the car)
Samples: `{{1}}` = `#012`, `{{2}}` = `Hall A`
Button (Quick reply): Arabic `اطلب سيارتي` · English `Request my car`

Arabic body (name `…_ar`, language Arabic):
```
استلمنا مركبتك ونقوم بركنها الآن ضمن خدمة صف السيارات. تذكرتك *{{1}}* في *{{2}}*. سنرسل لك بطاقة مركبتك بعد ركنها، وعندما تكون مستعدا للمغادرة اطلب سيارتك من الزر أدناه.
```
English body (plain name, language English):
```
We have received your car and are parking it now as part of our valet service. Your ticket is *{{1}}* at *{{2}}*. We will send you your car card once it is parked, and when you are ready to leave, request your car with the button below.
```

## 2. `guest_parked_photo` (English) and `guest_parked_photo_ar` (Arabic) (car parked, with the car card image)
**Header: Image** → upload any JPG as the sample (the app sends the real car card each time).
Samples: `{{1}}` = `#012`
Button (Quick reply): Arabic `اطلب سيارتي` · English `Request my car`

Arabic body (name `…_ar`, language Arabic):
```
تم ركن مركبتك، وهذه بطاقتها الخاصة بتذكرة *{{1}}*. مركبتك في موقف آمن ضمن خدمة صف السيارات، وعندما تكون مستعدا للمغادرة اضغط زر اطلب سيارتي أدناه.
```
English body (plain name, language English):
```
Your car is parked, and here is its card for ticket *{{1}}*. Your car is in a safe spot with our valet service; when you are ready to leave, tap the Request my car button below.
```

## 3. `guest_accepted` (English) and `guest_accepted_ar` (Arabic) (a valet is bringing the car)
No variables, no buttons.

Arabic body (name `…_ar`, language Arabic):
```
جار إحضار مركبتك الآن، وسنرسل لك رسالة عند وصولها إلى نقطة التسليم.
```
English body (plain name, language English):
```
Your car is being retrieved. We will notify you when it reaches the pickup point.
```

## 4. `guest_car_ready` (English) and `guest_car_ready_ar` (Arabic) (the car is at the pickup point)
Samples: `{{1}}` = `Main gate` (pickup point), `{{2}}` = `#012` (ticket)
No buttons.

Arabic body (name `…_ar`, language Arabic):
```
مركبتك جاهزة وبانتظارك عند *{{1}}* (تذكرة صف السيارات *{{2}}*). شكرا لاستخدامك خدمة صف السيارات.
```
English body (plain name, language English):
```
Your car is ready and waiting for you at *{{1}}* (valet ticket *{{2}}*). Thank you for using our valet service.
```

## 5. `guest_delivered` (English) and `guest_delivered_ar` (Arabic) (handed over, with the rating)
No variables.
**Button: Flow** (Add button → **Complete flow** / **Flow**), not quick replies:
- choose the published **rating** Flow (`infra/whatsapp/rating-flow.json`), first screen `RATING`;
- button text: Arabic `قيّم الخدمة` · English `Rate our service`.
- Before this template: publish that Flow (WhatsApp Manager → Account tools → Flows → Create → paste the JSON →
  Publish) and put its numeric ID in Vercel as `WHATSAPP_RATING_FLOW_ID` (Production), then redeploy. Without it
  the app sends three rating buttons, which this template does not have.

Arabic body (name `…_ar`, language Arabic):
```
تم تسليم مركبتك، نتمنى لك طريقا آمنا. كيف كانت خدمتنا اليوم؟
```
English body (plain name, language English):
```
Your vehicle has been handed over. Safe travels. How was our service?
```

## 6. `guest_parked` (English) and `guest_parked_ar` (Arabic) (car parked, used only if the card image cannot be drawn)
No header. Samples: `{{1}}` = `#012`
Button (Quick reply): Arabic `اطلب سيارتي` · English `Request my car`

Arabic body (name `…_ar`, language Arabic):
```
تم ركن مركبتك في موقف آمن ضمن خدمة صف السيارات، تذكرتك *{{1}}*. عندما تكون مستعدا للمغادرة اضغط زر اطلب سيارتي أدناه.
```
English body (plain name, language English):
```
Your car is parked in a safe spot with our valet service, ticket *{{1}}*. When you are ready to leave, tap the Request my car button below.
```

## 7. `guest_withdrawn` (English) and `guest_withdrawn_ar` (Arabic) (the car request was withdrawn)
Samples: `{{1}}` = `#012`. No buttons.

Arabic body (name `…_ar`, language Arabic):
```
تم إلغاء طلب إحضار مركبتك للتذكرة *{{1}}*، ومركبتك ما زالت مركونة بأمان. يمكنك طلبها مرة أخرى في أي وقت.
```
English body (plain name, language English):
```
Your retrieval request for ticket *{{1}}* was withdrawn. Your car is still safely parked; you can request it again any time.
```

## 8. `guest_cancelled` (English) and `guest_cancelled_ar` (Arabic) (the ticket was cancelled)
Samples: `{{1}}` = `#012`. No buttons.

Arabic body (name `…_ar`, language Arabic):
```
تم إلغاء التذكرة *{{1}}*. إذا كان لديك أي استفسار يرجى التواصل مع فريق الخدمة.
```
English body (plain name, language English):
```
Ticket *{{1}}* has been cancelled. Please contact the service team if you have any questions.
```

---

## Tick list
| # | Message | Arabic submitted | English submitted | Both Active |
|---|---|---|---|---|
| 1 | guest_ticket | `guest_ticket_ar` ☐ | `guest_ticket` ☐ | ☐ |
| 2 | guest_parked_photo | `guest_parked_photo_ar` ☐ | `guest_parked_photo` ☐ | ☐ |
| 3 | guest_accepted | `guest_accepted_ar` ☐ | `guest_accepted` ☐ | ☐ |
| 4 | guest_car_ready | `guest_car_ready_ar` ☐ | `guest_car_ready` ☐ | ☐ |
| 5 | guest_delivered | `guest_delivered_ar` ☐ | `guest_delivered` ☐ | ☐ |
| 6 | guest_parked | `guest_parked_ar` ☐ | `guest_parked` ☐ | ☐ |
| 7 | guest_withdrawn | `guest_withdrawn_ar` ☐ | `guest_withdrawn` ☐ | ☐ |
| 8 | guest_cancelled | `guest_cancelled_ar` ☐ | `guest_cancelled` ☐ | ☐ |

## After they are Active
1. Register a test car in the app with your own number **without** writing to the WhatsApp number first.
2. You should get, in order: the ticket with «اطلب سيارتي» → the car card when parked → «جارٍ إحضار» when a valet
   takes the request → «مركبتك جاهزة» → «تم تسليم مركبتك» with the three rating buttons.
3. Do not resend old failed messages from Operations: those cars have left.
4. If Meta rejects one or changes its category to Marketing, send a screenshot of the reason.
