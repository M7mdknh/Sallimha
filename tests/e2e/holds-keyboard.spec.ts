import { expect, type Locator, test } from "@playwright/test";

import {
  customerRequests, device, loginAs, loginValet, openTicket, PHONE, registerAndPark, takeFromList, taskStep,
} from "./helpers";

// A safety hold blocks the handover on the valet's phone until a supervisor clears it (protected behaviour; B10-01),
// and the console works from the keyboard alone (AT-53; B10-02). Customer messages are SIMULATED.
test.beforeEach(({}, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes; runs once");
});

const FIND_NONE = /لا توجد تذكرة مطابقة|No matching ticket/;

/** Runs a ticket action (primary, or under More actions) and waits for its form to close. */
async function ticketAction(panel: Locator, label: string, fill: (form: Locator) => Promise<void>) {
  const button = panel.getByRole("button", { name: label, exact: true }).first();
  if (!(await button.isVisible())) await panel.locator(".more-actions > summary").click();
  await button.click();
  const form = panel.locator(".action-form");
  await fill(form);
  await form.getByRole("button", { name: label, exact: true }).click();
  await expect(form).toHaveCount(0);
}

test("a safety hold blocks the valet's handover until a supervisor clears it", async ({ page, browser }) => {
  test.setTimeout(240_000);
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "sara");
  const ticket = await registerAndPark(valet.page, { guest: "0501239021", vehicle: "HLD 2021 كامري", zone: "B",
    spot: "21", hook: "221" });
  await loginAs(page, "supervisor");
  await customerRequests(page, "+966501239021");
  await (await takeFromList(valet.page, ticket)).getByRole("button", { name: "السيارة جاهزة" }).click();
  const deliver = await taskStep(valet.page, "deliver");
  const delivered = deliver.getByRole("button", { name: "تم التسليم" });
  await expect(delivered).toBeEnabled();

  const panel = await openTicket(page, "HLD 2021");
  await ticketAction(panel, "إيقاف سلامة", async (form) => {
    await form.getByLabel("يوقف الإحضار").uncheck(); // handover only
    await form.getByLabel("السبب", { exact: true }).fill("خلاف على الهوية: التحقق مع أمن المكان");
  });
  await expect(deliver.getByRole("alert")).toContainText("التسليم موقوف لهذه التذكرة", { timeout: 15_000 });
  await expect(delivered).toBeDisabled();

  await ticketAction(panel, "رفع الإيقاف", async (form) => {
    await form.getByLabel("الإيقاف").selectOption({ label: "خلاف على الهوية: التحقق مع أمن المكان" });
    await form.getByLabel("السبب", { exact: true }).fill("أكد الأمن هوية العميل");
  });
  await expect(delivered).toBeEnabled({ timeout: 15_000 });
  await expect(deliver.getByRole("alert")).toHaveCount(0);
  await delivered.click();
  await taskStep(valet.page, "none");
  await valet.context.close();
});

test("a supervisor can sign in and find a car with the keyboard alone, with focus always visible", async ({ page }) => {
  await page.goto("/login");
  // The app checks the session before it shows the form; a Tab pressed before then has nothing to reach.
  const username = page.getByLabel(/رقم الجوال أو اسم المستخدم|Mobile number or username/);
  await expect(username).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(username).toBeFocused();
  await page.keyboard.type("supervisor");
  await page.keyboard.press("Tab");
  await expect(page.getByLabel(/^(كلمة المرور|Password)$/)).toBeFocused();
  await page.keyboard.type("sallimha-demo-supervisor");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("navigation", { name: /التنقل الرئيسي|Main navigation/ })).toBeVisible();

  // Reach the ticket finder by Tab, search by Enter, and check every focused control shows a focus ring.
  const finder = page.getByLabel(/رقم التذكرة أو جزء من اللوحة|Ticket number or part of the plate/);
  for (let i = 0; i < 40 && !(await finder.evaluate((el) => el === document.activeElement)); i += 1) {
    await page.keyboard.press("Tab");
    const ring = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      if (!el || el === document.body) return "none";
      const s = getComputedStyle(el);
      return s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0 ? "ok" : `${el.tagName}.${el.className}`;
    });
    expect(ring, "every control reached by Tab shows a focus ring").toBe("ok");
  }
  await expect(finder).toBeFocused();
  await page.keyboard.type("NOSUCH 0000");
  await page.keyboard.press("Enter"); // the search ran: it answers, here with "nothing found"
  await expect(page.getByText(FIND_NONE)).toBeVisible();
});
