import { expect, test, type Page } from "@playwright/test";

import { loginAs, mainNav } from "./helpers";

// The WhatsApp front desk (ADR-0020), through the development simulator: every message here is SIMULATED.

async function openNewCustomer(page: Page, phone: string) {
  await page.goto("/dev/simulator");
  await page.getByLabel(/رقم ضيف|Guest number/).fill(phone);
  await page.getByRole("button", { name: /فتح المحادثة|Open conversation/ }).click();
  await expect(page.getByRole("heading", { level: 2, name: phone })).toBeVisible();
}

async function customerTypes(page: Page, text: string) {
  await page.getByLabel(/^(رسالة|Message)$/).fill(text);
  await page.getByRole("button", { name: /^(إرسال|Send)$/ }).click();
}

async function customerTaps(page: Page, title: string) {
  const log = page.getByRole("log");
  await expect(log.getByRole("button", { name: title }).last()).toBeVisible({ timeout: 30_000 });
  await log.getByRole("button", { name: title }).last().click();
}

test("a new customer asks for customer service on WhatsApp and the team answers from the app", async ({ page }, info) => {
  test.setTimeout(150_000);
  const phone = info.project.name === "desktop" ? "+966550007701" : "+966550007702";
  await loginAs(page, "admin");

  // The customer: ready message → language → Customer service → a question.
  await openNewCustomer(page, phone);
  await customerTypes(page, "مرحبًا سلّمهم");
  await customerTaps(page, "العربية");
  await customerTaps(page, "تواصل معنا");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("اكتب رسالتك", { timeout: 30_000 });
  await customerTypes(page, "هل تعملون في جدة؟");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("وصلت رسالتك", { timeout: 30_000 });

  // The team: Requests → the conversation → a reply.
  await page.goto("/operations");
  await mainNav(page).getByRole("link", { name: /^الطلبات/ }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("الطلبات");
  // The tab says how many conversations wait for a reply, and the waiting one is marked, without opening each tab.
  const convTab = page.getByTestId("requests-tab-conversations");
  await expect(convTab.locator(".count-badge")).toBeVisible();
  await convTab.click();
  const row = page.locator(".row", { hasText: phone.slice(-3) }).first(); // numbers are masked: +966••••701
  await expect(row).toContainText("بانتظار ردّك");
  await row.getByRole("button", { name: "فتح" }).click();
  const conversation = page.getByTestId("conversation");
  await expect(conversation.locator(".thread")).toContainText("هل تعملون في جدة؟");
  await conversation.getByLabel("ردّك").fill("نعم، نعمل في جدة كل يوم.");
  await conversation.getByRole("button", { name: "إرسال الرد" }).click();
  await expect(conversation.locator(".thread")).toContainText("نعم، نعمل في جدة كل يوم.");
  await conversation.getByRole("button", { name: /خدمة العملاء/ }).click(); // back to the list: answered, no longer waiting
  await expect(page.locator(".row", { hasText: phone.slice(-3) }).first()).not.toContainText("بانتظار ردّك");

  // The customer receives it on WhatsApp.
  await openNewCustomer(page, phone);
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("نعم، نعمل في جدة كل يوم.",
    { timeout: 30_000 });

  // The team closes the conversation; the number goes back to the menu.
  await page.goto("/requests#conversations");
  await page.locator(".row", { hasText: phone.slice(-3) }).first().getByRole("button", { name: "فتح" }).click();
  await page.getByTestId("conversation").getByRole("button", { name: "إنهاء المحادثة" }).click();
  await expect(page.getByTestId("conversation")).toContainText("منتهية");

  // The customer is thanked, with Rate and Start over; the rating shows on the conversation.
  await openNewCustomer(page, phone);
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("شكرًا لتواصلك معنا", { timeout: 30_000 });
  await customerTaps(page, "قيّم الخدمة");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("كيف كانت خدمتنا", { timeout: 30_000 });
  await customerTaps(page, "ممتازة");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("شكرًا على تقييمك", { timeout: 30_000 });
  await page.goto("/requests#conversations");
  await expect(page.locator(".row", { hasText: phone.slice(-3) }).first()).toContainText("تقييم العميل: ممتازة");
});

test("a booking request filled in on the WhatsApp form, with its location, is turned into a project", async ({ page }, info) => {
  test.setTimeout(150_000);
  const phone = info.project.name === "desktop" ? "+966550007711" : "+966550007712";
  const n = info.project.name === "desktop" ? "1" : "2";
  await loginAs(page, "admin");
  await openNewCustomer(page, phone);
  await customerTypes(page, "مرحبًا سلّمهم");
  await customerTaps(page, "العربية");
  await customerTaps(page, "احجز سلّمهم");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("اضغط «تعبئة الحجز»", { timeout: 30_000 });
  await customerTaps(page, "تعبئة الحجز"); // the simulator submits the form with synthetic answers
  // Recorded at once (ADR-0020 amendment 2026-12-12): the reference and what was understood, then the optional pin.
  const received = page.getByRole("log").locator(".bubble-out").nth(-2);
  await expect(received).toContainText(/وصلنا طلبك رقم B-\d+/, { timeout: 30_000 });
  await expect(received).toContainText("Synthetic Hall");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("أرسل موقع المناسبة");
  await customerTaps(page, "إرسال الموقع"); // a synthetic pin
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("أضفنا الموقع إلى طلبك", { timeout: 30_000 });

  await page.goto("/requests");
  await page.getByRole("link", { name: "طلبات الحجز" }).click();
  const booking = page.locator(".row", { hasText: phone.slice(-3) }).first(); // numbers are masked: +966••••711
  await expect(booking).toContainText("Synthetic Hall");
  await expect(booking).toContainText("20:00");
  await expect(booking.getByRole("link", { name: /خرائط/ })).toHaveAttribute("href", /google\.com\/maps\?q=24\.7136,46\.6753/);
  await booking.getByRole("button", { name: "إنشاء مشروع" }).first().click();
  await expect(booking.getByTestId("confirm-notice")).toContainText("يصل العميل تأكيد الحجز على واتساب");
  await expect(booking.getByLabel("موعد البدء")).toHaveValue(/T20:00$/); // filled in from the form
  await booking.getByLabel("الاسم").fill(`مشروع تجريبي ${n}`);
  // A new place keeps the shared demo place to its single open project; the project is closed again below.
  await booking.getByLabel("المكان").selectOption({ label: "مكان جديد" });
  await booking.getByLabel("اسم المكان").fill(`قاعة تجريبية ${n}`);
  await booking.getByRole("button", { name: "إنشاء مشروع" }).last().click();
  await expect(booking.getByRole("link", { name: "فتح المشروع" })).toBeVisible();

  // The customer is told on WhatsApp, with the reference and the project's place (SIMULATED).
  await openNewCustomer(page, phone);
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("تم تأكيد حجزك", { timeout: 30_000 });
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText(`قاعة تجريبية ${n}`);

  await page.goto("/settings/operation");
  await page.getByTestId(/^place-link-/).filter({ hasText: `قاعة تجريبية ${n}` }).first().click();
  const project = page.getByTestId(/^event-/).filter({ hasText: `مشروع تجريبي ${n}` });
  await project.getByRole("button", { name: "إغلاق المشروع" }).click();
  await project.getByRole("button", { name: "تأكيد" }).click();
  await expect(project).toContainText(/مغلقة|مغلق|CLOSED/);
});

test("a customer who picks the wrong place goes back, ends a customer-service chat and starts over at the language", async ({ page }, info) => {
  test.setTimeout(120_000);
  const phone = info.project.name === "desktop" ? "+966550007721" : "+966550007722";
  await loginAs(page, "admin");
  await openNewCustomer(page, phone);
  await customerTypes(page, "مرحبًا سلّمهم");
  await customerTaps(page, "العربية");
  await customerTaps(page, "اطلب سيارتي");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("في أي مكان ركنّا سيارتك", { timeout: 30_000 });
  await customerTaps(page, "مكان آخر");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("اخترت المكان الخطأ", { timeout: 30_000 });
  await customerTaps(page, "رجوع");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("في أي مكان ركنّا سيارتك", { timeout: 30_000 });
  await customerTaps(page, "رجوع");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("كيف نقدر نخدمك", { timeout: 30_000 });
  await customerTaps(page, "تواصل معنا");
  await customerTaps(page, "إنهاء المحادثة");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("تم إنهاء المحادثة", { timeout: 30_000 });
  await customerTaps(page, "ابدأ من جديد"); // Start over: the language question first, then the menu
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("اختر لغتك", { timeout: 30_000 });
  await customerTaps(page, "English");
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText("How can we help you", { timeout: 30_000 });
});
