import { expect, type Page, test } from "@playwright/test";

import {
  device, loginAs, loginValet, noHorizontalOverflow, openTicket, PHONE, registerAndPark, SMALL_PHONE, ticketAction,
} from "./helpers";

// Exception handling that the browser suite lost on 17 Nov (B10-03): an unclaimed car kept past its event (AT-24,
// AT-58), an incident resolved by an admin, and the event report with its export (AT-29), each at phone width in
// both languages (AT-53). Customer messages are SIMULATED.
test.beforeEach(({}, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes; runs once");
  test.setTimeout(240_000);
});

const eventOf = (page: Page) => Number(new URL(page.url()).pathname.match(/^\/events\/(\d+)/)![1]);

/** Both languages at 360 px: nothing sticks out. Leaves the page in Arabic, as the suite expects. */
async function fitsSmallPhone(page: Page, url: string, ready: (page: Page) => Promise<void>, name: string) {
  const size = page.viewportSize()!;
  await page.setViewportSize(SMALL_PHONE);
  for (const lang of ["en", "ar"] as const) {
    await page.evaluate((l) => window.localStorage.setItem("sallimha.lang", l), lang);
    await page.goto(url);
    await expect(page.locator("html")).toHaveAttribute("lang", lang);
    await ready(page);
    await noHorizontalOverflow(page, `${lang} ${name}`);
  }
  await page.setViewportSize(size);
}

test("an unclaimed car: a supervisor proposes it, only an admin approves it and releases its key", async (
  { page, browser }) => {
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "majed");
  const ticket = await registerAndPark(valet.page, { guest: "0501239071", vehicle: "UNC 7071 كامري", zone: "C",
    spot: "71", hook: "271" });
  await valet.context.close();

  await loginAs(page, "supervisor");
  const panel = await openTicket(page, "UNC 7071");
  await ticketAction(panel, "اقتراح غير مُستلمة", async (form) => {
    await form.getByLabel("الجهة المسؤولة").fill("أمن المكان (اختبار)");
    await form.getByLabel("الخطة").fill("يبقى المفتاح على خطافه حتى يتواصل المالك");
  });
  // Approval and release are the admin's (AT-58): once the panel shows the proposal (propose is no longer offered),
  // a supervisor is not offered them, even under the collapsed More actions (hence includeHidden).
  const action = (name: string) => panel.getByRole("button", { name, exact: true, includeHidden: true });
  await expect(action("اقتراح غير مُستلمة")).toHaveCount(0);
  await expect(action("فتح بلاغ")).toHaveCount(1);
  await expect(action("اعتماد غير مُستلمة")).toHaveCount(0);
  await expect(action("تحرير المفتاح والمركبة")).toHaveCount(0);

  const adminContext = await browser.newContext({ locale: "ar-SA" });
  const admin = await adminContext.newPage();
  await loginAs(admin, "admin");
  await admin.goto("/carryover");
  const row = admin.getByRole("button").filter({ hasText: ticket });
  await expect(row).toContainText("مقترحة");
  await expect(row).toContainText(String(Number(ticket.replace(/\D/g, "")))); // its tag's hook stays reserved
  await row.click();
  const adminPanel = admin.locator(".ticket-panel");
  await ticketAction(adminPanel, "اعتماد غير مُستلمة");
  await admin.goto("/carryover");
  await expect(row).toContainText("معتمدة");
  await expect(row).toContainText(`المفتاح: ${Number(ticket.replace(/\D/g, ""))}`);
  await fitsSmallPhone(admin, "/carryover", async (p) => {
    await expect(p.getByRole("button").filter({ hasText: ticket })).toBeVisible();
  }, "carryover");

  await row.click();
  await ticketAction(adminPanel, "تحرير المفتاح والمركبة", async (form) => {
    await form.getByLabel("الطريقة").selectOption({ label: "استلمها المالك بعد التحقق" });
    await form.getByLabel("ملاحظة").fill("استلمها المالك بعد مطابقة الهوية (اختبار)");
  });
  await admin.goto("/carryover");
  await expect(admin.getByRole("heading", { level: 1, name: "المركبات المتبقية والمفاتيح" })).toBeVisible();
  await expect(admin.getByRole("button").filter({ hasText: ticket })).toHaveCount(0);
  await adminContext.close();
});

test("an incident is resolved only by an admin; the report and its ticket export carry no customer number", async (
  { page, browser }) => {
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "sara");
  const ticket = await registerAndPark(valet.page, { guest: "0501239072", vehicle: "INC 7072 كامري", zone: "C",
    spot: "72", hook: "272" });
  await valet.context.close();

  await loginAs(page, "supervisor");
  const panel = await openTicket(page, "INC 7072");
  const eventId = eventOf(page);
  await ticketAction(panel, "فتح بلاغ", async (form) => {
    await form.getByLabel("التصنيف").selectOption({ label: "مشكلة مفتاح" });
    await form.getByLabel("الوصف").fill("المفتاح ليس على خطافه (اختبار)");
  });
  await page.goto(`/events/${eventId}/incidents`);
  await page.getByRole("button").filter({ hasText: ticket }).click();
  const detail = page.locator(".ticket-panel");
  await expect(detail.getByRole("button", { name: "إضافة ملاحظة" })).toBeVisible();
  await expect(detail.getByRole("button", { name: "إغلاق البلاغ" })).toHaveCount(0); // admins resolve
  await detail.getByLabel("ملاحظة").fill("وُجد المفتاح على خطاف مجاور");
  await detail.getByRole("button", { name: "إضافة ملاحظة" }).click();
  await expect(detail.locator(".notes")).toContainText("وُجد المفتاح على خطاف مجاور");
  // The report is the admin's: a supervisor sees a refusal, not the figures.
  await page.goto(`/events/${eventId}/report`);
  await expect(page.getByText("هذه الصفحة ليست ضمن صلاحياتك")).toBeVisible();

  const adminContext = await browser.newContext({ locale: "ar-SA" });
  const admin = await adminContext.newPage();
  await loginAs(admin, "admin");
  await admin.goto(`/events/${eventId}/incidents`);
  await admin.getByRole("button").filter({ hasText: ticket }).click();
  const incidentUrl = new URL(admin.url()).pathname;
  const adminDetail = admin.locator(".ticket-panel");
  await adminDetail.getByLabel("النتيجة").fill("أُعيد المفتاح إلى خطافه وتحقق المشرف");
  await adminDetail.getByRole("button", { name: "إغلاق البلاغ" }).click();
  await expect(adminDetail.locator(".pills")).toContainText("مُغلق");
  await expect(adminDetail).toContainText("أُعيد المفتاح إلى خطافه وتحقق المشرف");
  await expect(adminDetail.getByRole("button", { name: "إغلاق البلاغ" })).toHaveCount(0);
  await fitsSmallPhone(admin, incidentUrl, async (p) => {
    await expect(p.locator(".ticket-panel .pills")).toBeVisible();
  }, "incident");

  await admin.goto(`/events/${eventId}/report`);
  await expect(admin.getByRole("heading", { level: 1, name: "تقرير المناسبة" })).toBeVisible();
  const exportLink = admin.getByRole("link", { name: "تصدير التذاكر (CSV)" });
  const csv = await admin.request.get((await exportLink.getAttribute("href"))!);
  expect(csv.status()).toBe(200);
  expect(csv.headers()["content-disposition"]).toMatch(/^attachment;/);
  const text = await csv.text();
  expect(text).toContain("INC 7072");
  expect(text).not.toMatch(/(\+?966|\b0)5\d{8}/); // no customer number in the operational export
  expect(text).not.toMatch(/media|photo|https?:/i); // no photo links either
  await expect(admin.getByRole("link", { name: /تصدير أرقام الضيوف/ })).toBeVisible(); // separate, audited
  await fitsSmallPhone(admin, `/events/${eventId}/report`, async (p) => {
    await expect(p.locator(".counts")).toBeVisible();
  }, "report");
  await adminContext.close();
});
