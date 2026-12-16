import { expect, test } from "@playwright/test";

import { loginAs, noHorizontalOverflow } from "./helpers";

// The customer page at the site root (ADR-0021). The WhatsApp number here is synthetic (playwright.config.ts).

test("a visitor sees the customer page with WhatsApp, the registration and the team sign-in", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("وصلت، والباقي علينا.");
  await expect(page.getByText("خدمة صف السيارات لمناسباتك في المدينة المنورة.")).toBeVisible();
  const book = page.locator("#lp-book");
  await expect(book).toHaveAttribute("href", /^https:\/\/wa\.me\/966500000999\?text=/);
  await expect(book).toHaveAttribute("target", "_blank");
  await expect(page.getByText("+966 50 000 0999").first()).toBeVisible();

  // The service on video, in the visitor's language: muted, with Pause and Sound offered, and the sample labelled.
  const video = page.getByTestId("lp-video");
  await expect(video).toHaveAttribute("src", "/video/sallimhum-ar.mp4");
  await expect(page.getByText("مثال توضيحي برقم تذكرة تجريبي.")).toBeVisible();
  const sound = page.getByRole("button", { name: "تشغيل الصوت" });
  await sound.click();
  await expect(page.getByRole("button", { name: "كتم الصوت" })).toHaveAttribute("aria-pressed", "true");
  expect(await video.evaluate((v: HTMLVideoElement) => v.muted)).toBe(false);

  // The service in words, not only on video: four steps and what each side gains.
  await expect(page.getByRole("heading", { name: "كيف تعمل الخدمة" })).toBeVisible();
  await expect(page.locator(".lp-steps > li")).toHaveCount(4);
  await expect(page.locator(".lp-gains > li")).toHaveCount(3);
  // The phone-off section is text on paper (its class once caught the video frame's dark phone shape).
  const phoneOff = page.locator("section.lp-phone");
  expect((await phoneOff.boundingBox())!.height).toBeLessThan(600);
  await expect(phoneOff).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");

  // The registration and its official verification link (no government emblem).
  await expect(page.getByText("مؤسسة فريق سلمهم لصف السيارات")).toBeVisible();
  await expect(page.getByText("7055500784").first()).toBeVisible();
  await expect(page.getByRole("link", { name: /تحقّق من السجل/ }))
    .toHaveAttribute("href", /^https:\/\/qr\.saudibusiness\.gov\.sa\/viewcr\?nCrNumber=/);
  await noHorizontalOverflow(page, "customer page");

  // English, then the team's way in.
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Arrive. We’ll take it from here.");
  await expect(page.getByTestId("lp-video")).toHaveAttribute("src", "/video/sallimhum-en.mp4");
  await page.getByRole("link", { name: "Team sign-in" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.getByRole("button", { name: "العربية" }).click();
});

test("on a phone the WhatsApp button follows the visitor once the page's own button is off screen", async ({ page }, info) => {
  test.skip(info.project.name !== "mobile", "the floating button is for phones");
  await page.goto("/");
  const float = page.locator(".lp-float");
  await expect(float).not.toHaveClass(/is-shown/);
  await page.getByRole("heading", { name: "احجز سلّمهم لمناسبتك" }).scrollIntoViewIfNeeded();
  await expect(float).toHaveClass(/is-shown/);
  await expect(float).toHaveAttribute("href", /^https:\/\/wa\.me\/966500000999/);
});

test("a visitor books from the page without WhatsApp, and the booking reaches the admin's booking requests", async ({ page }, info) => {
  test.setTimeout(120_000);
  const phone = info.project.name === "desktop" ? "0550007741" : "0550007742";
  const name = `منظّم تجريبي ${info.project.name}`;
  await page.goto("/");
  await expect(page.locator("#lp-book")).toHaveAttribute("href", /^https:\/\/wa\.me\//); // WhatsApp is unchanged
  await page.getByRole("button", { name: "عبّئ طلب الحجز هنا" }).click();

  // Nothing filled in: each required question says so, and the first one takes the focus.
  await page.getByRole("button", { name: "إرسال طلب الحجز" }).click();
  await expect(page.getByRole("alert")).toHaveText("راجع الحقول المعلّمة.");
  await expect(page.getByLabel("اسمك")).toBeFocused();
  await expect(page.getByLabel("اسمك")).toHaveAttribute("aria-invalid", "true");

  const day = new Date(Date.now() + 10 * 86_400_000).toISOString().slice(0, 10);
  await page.getByLabel("اسمك").fill(name);
  await page.getByLabel("رقم الجوال").fill(phone);
  await page.getByLabel("نوع المناسبة").selectOption("wedding");
  await page.getByLabel("عدد السيارات المتوقّع").selectOption("50_150");
  await page.getByLabel("مكان المناسبة").fill("Synthetic Web Hall");
  await page.getByLabel("تاريخ المناسبة").fill(day);
  // The end is chosen after the start (2026-12-16): the rest of that day, then the next morning, each under its date.
  await expect(page.getByLabel("إلى الساعة")).toBeDisabled();
  await page.getByLabel("من الساعة").selectOption("20:00");
  const end = page.getByLabel("إلى الساعة");
  await expect(end).toBeEnabled();
  await expect(end.locator("optgroup").nth(1)).toHaveAttribute("label", /^صباح اليوم التالي · /);
  await expect(end.locator('option[value="01:00"]')).toHaveText("1:00 ص (صباح اليوم التالي)");
  await expect(end.locator('option[value="19:30"]')).toHaveCount(0); // nothing before the start on the same day
  await end.selectOption("01:00");
  await noHorizontalOverflow(page, "customer page booking form");
  await page.getByRole("button", { name: "إرسال طلب الحجز" }).click();
  const received = page.getByTestId("web-booking-received");
  await expect(received.getByRole("heading")).toHaveText(/^وصلنا طلبك رقم B-\d+$/);
  const reference = (await received.getByRole("heading").textContent())!.match(/B-\d+/)![0];

  // The team sees it with the WhatsApp bookings (SIMULATED: nothing is sent to the number).
  await loginAs(page, "admin");
  await page.goto("/requests");
  await page.getByRole("link", { name: "طلبات الحجز" }).click();
  const booking = page.locator(".row", { hasText: name }).first();
  await expect(booking).toContainText("Synthetic Web Hall");
  await expect(booking).toContainText("20:00");
  await expect(booking).toContainText("(صباح "); // the team sees the morning it ends, with its date
  await expect(booking).toContainText(reference);
  await expect(booking).toContainText("من الموقع · الرقم غير مؤكَّد"); // the team knows nobody confirmed the number
  await expect(booking.getByRole("button", { name: "اعتذار عن الحجز" })).toHaveClass(/btn-danger/);

  // Declining asks once more, because it messages the customer (SIMULATED), then the booking shows as declined.
  await booking.getByRole("button", { name: "اعتذار عن الحجز" }).click();
  // Website customers are told too (owner, 2026-12-16); spam is the admin's explicit call, offered for website requests.
  await expect(booking.getByTestId("decline-confirm")).toContainText("سيصل العميل اعتذار على واتساب");
  await expect(booking.getByRole("button", { name: "طلب مزعج — اعتذر دون رسالة" })).toBeVisible();
  await booking.getByRole("button", { name: "اعتذر وأرسل الرسالة" }).click();
  await expect(page.locator(".row", { hasText: name }).first()).toContainText("معتذَر عنه");
});
