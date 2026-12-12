import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { expect, type Page, test } from "@playwright/test";

import { nextCard,
  PHONE, cameraPhoto, customerRequests, device, enterCar, loginAs, loginValet, noHorizontalOverflow, openTicket, parkHere,
  registerAndPark, takeFromList, taskStep,
} from "./helpers";

// Phone and tablet review (ADR-0011): every main screen of the three roles in Arabic and English at 360, 390, 768
// (tablet portrait) and 1024 (tablet landscape). Each screen must fit without sideways scrolling; the screenshots
// are saved as evidence for visual review (docs/evidence/screens). Customer messages are SIMULATED.

const SIZES = [
  { width: 360, height: 780 }, { width: 390, height: 844 }, { width: 768, height: 1024 }, { width: 1024, height: 768 },
];
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../docs/evidence/screens");

async function setLang(page: Page, lang: "ar" | "en") {
  await page.evaluate((l) => window.localStorage.setItem("sallimha.lang", l), lang);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", lang);
}

async function capture(page: Page, lang: string, name: string) {
  const size = page.viewportSize()!;
  await expect(page.locator("[aria-busy='true']")).toHaveCount(0);
  await noHorizontalOverflow(page, `${lang} ${name}`);
  fs.mkdirSync(path.join(OUT, lang), { recursive: true });
  await page.screenshot({ path: path.join(OUT, lang, `${size.width}-${name}.png`), fullPage: true });
}

test("every main screen fits phones and tablets in Arabic and English", async ({ page, browser }, info) => {
  test.skip(info.project.name !== "desktop", "sizes are set explicitly; runs once");
  test.setTimeout(420_000);

  const admin = await device(browser, { width: 1024, height: 768 });
  await loginAs(admin.page, "admin");

  // A car the customer has asked for: on the valets' open list (ADR-0014) and waiting in Operations.
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "majed");
  await registerAndPark(valet.page, { guest: "0501239901", vehicle: "LAY 1000 تاهو سوداء", zone: "B", spot: "9",
    hook: "199" });
  await loginAs(page, "supervisor");
  await customerRequests(page, "+966501239901");
  await expect(valet.page.getByTestId("waiting-row").filter({ hasText: "LAY 1000" })).toBeVisible({ timeout: 30_000 });
  const panel = await openTicket(page, "LAY 1000");
  const ticketUrl = page.url();
  await expect(panel).toBeVisible();

  const registering = await device(browser, PHONE);
  await loginValet(registering.page, "sara");
  await registering.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  await registering.page.getByLabel("رقم الميدالية").fill(nextCard());
  await registering.page.getByLabel("رقم جوال العميل").fill("0501239902");
  await registering.page.getByLabel("الحروف").fill("ا ب ح");
  await registering.page.getByLabel("الأرقام").fill("٨٨١٢");

  // A third valet at the parking stage: the location picker (map not configured in tests).
  const parking = await device(browser, PHONE);
  await loginValet(parking.page, "fahad");
  await parking.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const parkFlow = parking.page.getByTestId("register");
  await enterCar(parkFlow, "0501239903", "PRK 3300 هايلكس");
  await parkFlow.getByRole("button", { name: "إرسال التذكرة" }).click();
  for (let i = 1; i <= 4; i += 1) {
    await parkFlow.locator("input[type=file]").setInputFiles(await cameraPhoto(parking.page, `park-${i}`));
    await expect(parkFlow.locator(".photo-count")).toContainText(`${i}`);
  }
  await parkFlow.getByRole("button", { name: "بدء الركن" }).click();
  await expect(parkFlow).toHaveAttribute("data-step", "park");

  for (const lang of ["ar", "en"] as const) {
    for (const p of [valet.page, registering.page, parking.page, page, admin.page]) await setLang(p, lang);
    for (const size of SIZES) {
      for (const p of [valet.page, registering.page, parking.page, page, admin.page]) await p.setViewportSize(size);
      await valet.page.goto("/work");
      await expect(valet.page.getByTestId("waiting-row").first()).toBeVisible();
      await capture(valet.page, lang, "valet-list");
      await registering.page.goto("/register");
      await capture(registering.page, lang, "valet-register");
      await parking.page.goto("/register");
      await expect(parking.page.getByTestId("location-picker")).toBeVisible();
      await capture(parking.page, lang, "valet-park");
      await page.goto(ticketUrl);
      await expect(page.locator(".ticket-panel")).toBeVisible();
      await capture(page, lang, "supervisor-ticket");
      await page.goto(ticketUrl.replace(/\/tickets\/\d+$/, ""));
      await expect(page.getByTestId("list-waiting")).toBeVisible();
      await capture(page, lang, "supervisor-operations");
      await page.goto("/team");
      await expect(page.getByTestId("tonights-team")).toBeVisible();
      await capture(page, lang, "supervisor-team");
      await admin.page.goto("/dashboard");
      await expect(admin.page.getByTestId("request-to-ready")).toBeVisible();
      await capture(admin.page, lang, "admin-dashboard");
    }
  }

  // Leave nothing open for the next tests: the supervisor withdraws the request.
  await setLang(page, "ar");
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto(ticketUrl);
  const ticket = page.locator(".ticket-panel");
  await ticket.locator(".more-actions > summary").click();
  await ticket.getByRole("button", { name: "سحب طلب الإحضار", exact: true }).click();
  await ticket.locator(".action-form").getByLabel("السبب").fill("انتهاء مراجعة التصميم (تجريبي)");
  await ticket.locator(".action-form").getByRole("button", { name: "سحب طلب الإحضار", exact: true }).click();
  await taskStep(valet.page, "none");
  await setLang(parking.page, "ar");
  await parking.page.goto("/register");
  await parkHere(parking.page.getByTestId("register"), { zone: "C", spot: "2", hook: "233" });
  await expect(parking.page.getByTestId("parked-done")).toBeVisible();
  for (const c of [valet.context, registering.context, parking.context, admin.context]) await c.close();
});

test("the ADR-0014 valet screens fit phones in Arabic and English", async ({ page, browser }, info) => {
  test.skip(info.project.name !== "desktop", "sizes are set explicitly; runs once");
  test.setTimeout(300_000);
  const PHONES = SIZES.filter((s) => s.width < 768);

  // A car ready for handover, plus a new registration held at the same time: two cards on My work.
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "majed");
  const ticket = await registerAndPark(valet.page, { guest: "0501239911", vehicle: "HND 1100 كامري بيضاء", zone: "A",
    spot: "5", hook: "211" });
  await loginAs(page, "supervisor");
  await customerRequests(page, "+966501239911");
  (await takeFromList(valet.page, ticket)).getByRole("button", { name: "السيارة جاهزة" }).click();
  await taskStep(valet.page, "deliver");
  await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const flow = valet.page.getByTestId("register");
  await enterCar(flow, "0501239912", "FIX 1200 يارس رمادية");
  await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");

  for (const lang of ["ar", "en"] as const) {
    await setLang(valet.page, lang);
    for (const size of PHONES) {
      await valet.page.setViewportSize(size);
      await valet.page.goto("/work");
      await expect(valet.page.getByTestId("handover-check")).toContainText(ticket);
      await expect(valet.page.getByTestId("intake-card")).toBeVisible();
      await capture(valet.page, lang, "valet-two-jobs");
      await valet.page.goto("/register");
      await valet.page.getByTestId("register").getByRole("button", { name: /تصحيح البيانات|Correct details/ }).click();
      await expect(valet.page.getByTestId("corrections")).toBeVisible();
      await capture(valet.page, lang, "valet-correct");
      await valet.page.getByTestId("corrections").getByRole("button", { name: /^(إغلاق|Close)$/ }).click();
      await valet.page.getByRole("button", { name: /البدء من جديد|Start over/ }).click();
      await expect(valet.page.getByTestId("start-over")).toBeVisible();
      await capture(valet.page, lang, "valet-start-over");
    }
  }

  // Leave nothing open: deliver, then start over on the registration.
  await setLang(valet.page, "ar");
  await valet.page.goto("/work");
  await (await taskStep(valet.page, "deliver")).getByRole("button", { name: "تم التسليم" }).click();
  await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  await flow.getByRole("button", { name: "البدء من جديد" }).click();
  const again = flow.getByTestId("start-over");
  await again.locator(".choice", { hasText: "خطأ في البيانات" }).click();
  await again.getByLabel("السيارة والمفتاح مع العميل").check();
  await again.getByRole("button", { name: "إلغاء التذكرة والبدء من جديد" }).click();
  await expect(flow).toHaveAttribute("data-step", "customer");
  await valet.context.close();
});
