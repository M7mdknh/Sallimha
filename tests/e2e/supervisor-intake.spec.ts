import { expect, type Locator, type Page, test } from "@playwright/test";

import {
  cameraPhoto, customerThread, device, enterCar, loginAs, loginValet, noHorizontalOverflow, parkHere, PHONE, VALETS,
} from "./helpers";

// ADR-0031: at a busy entrance the supervisor takes cars in without waiting for a valet; valets park them from the
// waiting list, or accept the supervisor's offer. Customer messages are SIMULATED.

async function registerAtEntrance(page: Page, guest: string, vehicle: string) {
  const card = page.getByTestId("entrance-intake");
  if (!(await card.locator("form").count())) {
    await card.getByRole("button", { name: "تسجيل سيارة" }).click();
  }
  const done = card.getByTestId("entrance-done");
  const before = (await done.count()) ? (await done.locator("bdi").textContent())!.trim() : "";
  await enterCar(card, guest, vehicle);
  await card.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(done.locator("bdi")).toHaveText(/^#\d{3}$/);
  if (before) await expect(done.locator("bdi")).not.toHaveText(before); // this car's number, not the previous one
  return (await done.locator("bdi").textContent())!.trim();
}

/** The valet continues as with their own registration: photo, Start parking, place and key tag. */
async function parkIt(page: Page, car: { zone: string; spot: string }) {
  await page.getByTestId("intake-card").getByRole("button", { name: "متابعة التسجيل" }).click();
  const flow: Locator = page.getByTestId("register");
  await expect(flow).toHaveAttribute("data-step", "photos");
  await flow.locator("input[type=file]").setInputFiles(await cameraPhoto(page, "entrance"));
  await expect(flow).toHaveAttribute("data-step", "start_parking");
  await flow.getByRole("button", { name: "بدء الركن" }).click();
  await expect(flow).toHaveAttribute("data-step", "park");
  await parkHere(flow, car);
  await expect(page.getByTestId("parked-done")).toBeVisible();
  await page.getByTestId("parked-done").getByRole("button", { name: "مهامي" }).click();
}

test("the supervisor takes cars in at the entrance; one valet takes a car from the list, another accepts an offered one", async (
  { page, browser }, info) => {
  test.skip(info.project.name !== "desktop", "sizes are explicit");
  test.setTimeout(300_000);
  const majed = await device(browser, PHONE);
  await loginValet(majed.page, "majed");
  const sara = await device(browser, PHONE);
  await loginValet(sara.page, "sara");

  // Two cars arrive together: the supervisor registers both, one after the other, without waiting for a valet.
  await loginAs(page, "supervisor");
  const first = await registerAtEntrance(page, "0501239901", "ENT 9901 كورولا");
  const second = await registerAtEntrance(page, "0501239902", "ENT 9902 يارس");
  const waiting = page.getByTestId("waiting-to-park");
  await expect(waiting).toContainText(first);
  await expect(waiting).toContainText(second);
  await expect(waiting).toContainText("بانتظار فاليه");
  await noHorizontalOverflow(page, "live page with the entrance form");
  if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/live.png`, fullPage: false });
  // Each customer has their ticket already (SIMULATED).
  const live = page.url();
  await customerThread(page, "+966501239901");
  await expect(page.locator(".bubble-out").filter({ hasText: first }).first()).toBeVisible();
  await page.goto(live);

  // Majed takes the first from the app's list and parks it as usual.
  const row = majed.page.getByTestId("to-park-row").filter({ hasText: first });
  await expect(row).toBeVisible({ timeout: 30_000 });
  await noHorizontalOverflow(majed.page, "valet's cars waiting to be parked");
  if (process.env.SHOTS) await majed.page.screenshot({ path: `${process.env.SHOTS}/valet.png`, fullPage: true });
  await row.getByRole("button", { name: "سأركنها" }).click();
  await expect(majed.page.getByTestId("intake-card")).toBeVisible();
  await expect(sara.page.getByTestId("to-park-row").filter({ hasText: first })).toHaveCount(0, { timeout: 15_000 });
  await parkIt(majed.page, { zone: "A", spot: "9" });

  // Nobody takes the second: the supervisor offers it to Sara, who accepts it in the app.
  await waiting.getByRole("button", { name: new RegExp(second) }).click();
  const panel = page.locator(".ticket-panel");
  await expect(panel).toBeVisible();
  const offer = panel.getByRole("button", { name: "اعرضها على فاليه", exact: true }).first();
  if (!(await offer.isVisible())) await panel.locator(".more-actions > summary").click();
  await offer.click();
  const form = panel.locator(".action-form");
  await form.getByLabel("الموظف المستلم").selectOption({ label: VALETS.sara.name });
  await form.getByRole("button", { name: "اعرضها على فاليه", exact: true }).click();
  await expect(waiting).toContainText("العرض لدى");
  const card = sara.page.getByTestId("intake-card");
  await expect(card).toHaveAttribute("data-step", "offer", { timeout: 30_000 });
  await expect(card).toContainText("سيارة لتركنها");
  await card.getByRole("button", { name: "قبول" }).click();
  await expect(card).toHaveAttribute("data-step", "photos", { timeout: 15_000 });
  await parkIt(sara.page, { zone: "B", spot: "5" });

  // The owner's case (2026-12-16): Fahad receives a waiting car and types it into the new-car form with its card. It is
  // the same car, continued at the photos, not refused as a new one.
  const third = await registerAtEntrance(page, "0501239903", "ENT 9903 سنترا");
  const fahad = await device(browser, PHONE);
  await loginValet(fahad.page, "fahad");
  await fahad.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const newCar = fahad.page.getByTestId("register");
  await enterCar(newCar, "0501239903", "ENT 9903 سنترا");
  await newCar.getByLabel("رقم الميدالية").fill(String(Number(third.slice(1))));
  await newCar.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(newCar).toHaveAttribute("data-step", "photos");
  await expect(newCar.locator(".ticket-no")).toHaveText(third);
  await fahad.page.getByRole("link", { name: "مهامي" }).click();
  await parkIt(fahad.page, { zone: "A", spot: "11" });
  await fahad.context.close();

  await expect(page.getByTestId("waiting-to-park")).toHaveCount(0, { timeout: 15_000 }); // nothing left waiting

  // At the entrance the supervisor is often on a phone: the form fits.
  const phone = await device(browser, PHONE);
  await loginAs(phone.page, "supervisor");
  await phone.page.getByTestId("entrance-intake").getByRole("button", { name: "تسجيل سيارة" }).click();
  await expect(phone.page.getByTestId("entrance-intake").locator("form")).toBeVisible();
  await noHorizontalOverflow(phone.page, "supervisor's entrance form on a phone");
  if (process.env.SHOTS) await phone.page.screenshot({ path: `${process.env.SHOTS}/entrance-phone.png`, fullPage: true });
  await phone.context.close();
  for (const d of [majed, sara]) await d.context.close();
});
