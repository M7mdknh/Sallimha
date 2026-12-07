import { expect, test } from "@playwright/test";

import {
  cameraPhoto, customerReady, customerRequests, enterCar, loginAs, loginValet, noHorizontalOverflow, parkHere,
  TABLET, TABLET_LANDSCAPE, taskStep,
} from "./helpers";

// The valet's whole journey on a tablet held upright, with touch taps (not mouse clicks), while the supervisor works
// on a tablet held sideways (B10-08). Customer messages are SIMULATED.
test("on tablets with touch: register, park, take from the list, ready, compare ticket and plate, deliver", async (
  { browser }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes; runs once");
  test.setTimeout(240_000);
  const valetContext = await browser.newContext({ viewport: TABLET, hasTouch: true, locale: "ar-SA" });
  const valet = await valetContext.newPage();
  const consoleContext = await browser.newContext({ viewport: TABLET_LANDSCAPE, hasTouch: true, locale: "ar-SA" });
  const supervisor = await consoleContext.newPage();

  await loginValet(valet, "fahad");
  await valet.getByRole("link", { name: "تسجيل سيارة" }).tap();
  const flow = valet.getByTestId("register");
  await enterCar(flow, "0501239041", "TAB 4041 كامري");
  await flow.getByRole("button", { name: "إرسال التذكرة" }).tap();
  await expect(flow).toHaveAttribute("data-step", "photos");
  for (let i = 1; i <= 4; i += 1) {
    await flow.locator("input[type=file]").setInputFiles(await cameraPhoto(valet, `tablet-${i}`));
    await expect(flow.locator(".photo-count")).toContainText(`${i}`);
  }
  await flow.getByRole("button", { name: "بدء الركن" }).tap();
  await parkHere(flow, { zone: "A", spot: "41", hook: "241" });
  await expect(valet.getByTestId("parked-done")).toBeVisible();
  const ticket = (await valet.getByTestId("parked-done").locator("bdi").textContent())!.trim();
  await valet.getByTestId("parked-done").getByRole("button", { name: "مهامي" }).tap();
  await noHorizontalOverflow(valet, "tablet my work");

  await loginAs(supervisor, "supervisor");
  await noHorizontalOverflow(supervisor, "landscape tablet operations");
  await customerRequests(supervisor, "+966501239041");

  const row = valet.getByTestId("waiting-row").filter({ hasText: ticket });
  await expect(row).toBeVisible({ timeout: 30_000 });
  await row.getByRole("button", { name: "سأحضرها" }).tap();
  const bring = await taskStep(valet, "bring");
  await bring.getByRole("button", { name: "السيارة جاهزة" }).tap();
  const deliver = await taskStep(valet, "deliver");
  await expect(deliver.getByTestId("handover-check")).toContainText(ticket);
  await expect(deliver.getByTestId("handover-check")).toContainText("TAB 4041");
  await customerReady(supervisor, "+966501239041", ticket);
  await deliver.getByRole("button", { name: "تم التسليم" }).tap();
  await taskStep(valet, "none");
  await valetContext.close();
  await consoleContext.close();
});
