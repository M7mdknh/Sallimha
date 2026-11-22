import { expect, type Locator, test } from "@playwright/test";

import {
  customerReady, customerRequests, device, loginAs, loginValet, openTicket, PHONE, registerAndPark, takeFromList,
  taskStep, VALETS,
} from "./helpers";

// Custody transfer through the real UI (B10-09): the valet bringing a car cannot continue (phone died), the supervisor
// transfers custody to another valet with where the car and key are, the receiver acknowledges in the app and
// finishes the handover. An accepted job is never moved without this. Customer messages are SIMULATED.
async function ticketAction(panel: Locator, label: string, fill: (form: Locator) => Promise<void>) {
  const button = panel.getByRole("button", { name: label, exact: true }).first();
  if (!(await button.isVisible())) await panel.locator(".more-actions > summary").click();
  await button.click();
  const form = panel.locator(".action-form");
  await fill(form);
  await form.getByRole("button", { name: label, exact: true }).click();
  await expect(form).toHaveCount(0);
}

test("a supervisor transfers custody of a car being brought back; the receiver acknowledges and delivers", async (
  { page, browser }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes; runs once");
  test.setTimeout(240_000);
  const majed = await device(browser, PHONE);
  await loginValet(majed.page, "majed");
  const ticket = await registerAndPark(majed.page, { guest: "0501239061", vehicle: "CUS 9061 كامري", zone: "B",
    spot: "61", hook: "261" });
  await loginAs(page, "supervisor");
  await customerRequests(page, "+966501239061");
  await takeFromList(majed.page, ticket); // Majed has the car and key now

  const fahad = await device(browser, PHONE);
  await loginValet(fahad.page, "fahad");
  const panel = await openTicket(page, "CUS 9061");
  await ticketAction(panel, "نقل العهدة", async (form) => {
    await form.getByLabel("الموظف المستلم").selectOption({ label: VALETS.fahad.name });
    await form.getByLabel("مكان المركبة").fill("B 61، لم تتحرك");
    await form.getByLabel("مكان المفتاح").fill("مع المشرف");
    await form.getByLabel("السبب", { exact: true }).fill("هاتف ماجد توقف");
  });
  await taskStep(majed.page, "none"); // Majed no longer holds it
  const ack = await taskStep(fahad.page, "custody_ack");
  await expect(ack).toContainText("B 61");
  await ack.getByRole("button", { name: "استلمت العهدة" }).click();
  await (await taskStep(fahad.page, "bring")).getByRole("button", { name: "السيارة جاهزة" }).click();
  const deliver = await taskStep(fahad.page, "deliver");
  await expect(deliver.getByTestId("handover-check")).toContainText("CUS 9061");
  await customerReady(page, "+966501239061", ticket);
  await deliver.getByRole("button", { name: "تم التسليم" }).click();
  await taskStep(fahad.page, "none");
  for (const v of [majed, fahad]) await v.context.close();
});
