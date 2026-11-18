import { expect, test } from "@playwright/test";

import {
  customerRequests, device, enterCar, loginAs, loginValet, openTicket, PHONE, registerAndPark, takeFromList, taskStep,
  VALETS,
} from "./helpers";

// ADR-0014: valets choose their work from one open list; a valet may hold one car to bring back and one registration;
// the supervisor hands a request nobody took to a named valet. Customer messages are SIMULATED.

test("the first valet to take a waiting car gets it, a valet mid-registration can take one, and the supervisor hands an untaken one over", async (
  { page, browser }, info) => {
  test.skip(info.project.name !== "desktop", "sizes are explicit");
  test.setTimeout(300_000);
  const majed = await device(browser, PHONE);
  await loginValet(majed.page, "majed");
  const first = await registerAndPark(majed.page, { guest: "0501238801", vehicle: "OPN 8801 كورولا", zone: "A",
    spot: "3", hook: "281" });
  const second = await registerAndPark(majed.page, { guest: "0501238802", vehicle: "OPN 8802 يارس", zone: "B",
    spot: "4", hook: "282" });

  // Sara is registering a car when the request comes in.
  const sara = await device(browser, PHONE);
  await loginValet(sara.page, "sara");
  await sara.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const flow = sara.page.getByTestId("register");
  await enterCar(flow, "0501238803", "OPN 8803 سنترا");
  await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");
  await sara.page.getByRole("link", { name: "مهامي" }).click();
  const fahad = await device(browser, PHONE);
  await loginValet(fahad.page, "fahad");

  await loginAs(page, "supervisor");
  await customerRequests(page, "+966501238801");
  for (const p of [majed.page, sara.page, fahad.page]) {
    await expect(p.getByTestId("waiting-row").filter({ hasText: first })).toBeVisible({ timeout: 30_000 });
  }
  await expect(majed.page.getByTestId("waiting-row").filter({ hasText: first })).toContainText("أنت ركنتها");
  await expect(fahad.page.getByTestId("waiting-row").filter({ hasText: first })).not.toContainText("أنت ركنتها");

  // Sara takes it first, while still holding her registration; it leaves everyone's list.
  const bring = await takeFromList(sara.page, first);
  await expect(sara.page.getByTestId("intake-card")).toBeVisible();
  await expect(fahad.page.getByTestId("waiting-row").filter({ hasText: first })).toHaveCount(0, { timeout: 15_000 });
  await expect(sara.page.getByTestId("waiting-list")).toBeVisible();
  await bring.getByRole("button", { name: "السيارة جاهزة" }).click();
  const deliver = await taskStep(sara.page, "deliver");
  await expect(deliver.getByTestId("handover-check")).toContainText(first);
  await deliver.getByRole("button", { name: "تم التسليم" }).click();
  await expect(sara.page.getByTestId("task-card")).toHaveCount(0); // delivered; her registration card remains
  await expect(sara.page.getByTestId("intake-card")).toBeVisible();

  // Nobody takes the second one: the supervisor hands it to Fahad, who accepts it in the app.
  await customerRequests(page, "+966501238802");
  const panel = await openTicket(page, "OPN 8802");
  await panel.locator(".more-actions > summary").click();
  await panel.getByRole("button", { name: "تسليم الطلب لفاليه", exact: true }).click();
  const form = panel.locator(".action-form");
  await form.getByLabel("الموظف المستلم").selectOption({ label: VALETS.fahad.name });
  await form.getByRole("button", { name: "تسليم الطلب لفاليه", exact: true }).click();
  const offer = await taskStep(fahad.page, "offer");
  await expect(offer).toContainText(second);
  await expect(majed.page.getByTestId("waiting-row").filter({ hasText: second })).toHaveCount(0);
  await offer.getByRole("button", { name: "قبول" }).click();
  (await taskStep(fahad.page, "bring")).getByRole("button", { name: "السيارة جاهزة" }).click();
  (await taskStep(fahad.page, "deliver")).getByRole("button", { name: "تم التسليم" }).click();
  await taskStep(fahad.page, "none");

  // Leave nothing open: Sara starts over on her registration (the customer has the car and key).
  await sara.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  await flow.getByRole("button", { name: "البدء من جديد" }).click();
  const again = flow.getByTestId("start-over");
  await again.locator(".choice", { hasText: "غادر العميل" }).click();
  await again.getByLabel("السيارة والمفتاح مع العميل").check();
  await again.getByRole("button", { name: "إلغاء التذكرة والبدء من جديد" }).click();
  await expect(flow).toHaveAttribute("data-step", "customer");
  for (const d of [majed, sara, fahad]) await d.context.close();
});
