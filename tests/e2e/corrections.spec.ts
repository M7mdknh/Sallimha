import { expect, test } from "@playwright/test";

import { device, enterCar, loginValet, PHONE } from "./helpers";

// ADR-0014: a valet fixes their own mistakes while registering. Customer messages are SIMULATED.

test("a valet corrects the car and the customer's number, then starts over with the car kept", async (
  { browser }, info) => {
  test.skip(info.project.name !== "desktop", "sizes are explicit");
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "sara");
  await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const flow = valet.page.getByTestId("register");
  await enterCar(flow, "0501239001", "FIX 1001 كامري");
  await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");

  // The car: the form opens with what was entered.
  await flow.getByRole("button", { name: "تصحيح البيانات" }).click();
  const fix = flow.getByTestId("corrections");
  await expect(fix.getByLabel("اللوحة كما هي مكتوبة")).toHaveValue("FIX 1001");
  await fix.getByLabel("اللوحة كما هي مكتوبة").fill("FIX 1010");
  await fix.getByRole("button", { name: "حفظ بيانات السيارة" }).click();
  await expect(fix).toHaveCount(0);
  await expect(flow.locator(".task-vehicle")).toContainText("FIX 1010");

  // The number: a malformed one is refused with the input kept; a good one sends a new ticket.
  await flow.getByRole("button", { name: "تصحيح البيانات" }).click();
  await fix.getByLabel("رقم جوال العميل").fill("05012");
  await expect(fix.getByRole("button", { name: "إرسال التذكرة إلى هذا الرقم" })).toBeDisabled();
  await fix.getByLabel("رقم جوال العميل").fill("0501239002");
  await expect(fix.locator(".phone-confirm")).toContainText("9002");
  await fix.getByRole("button", { name: "إرسال التذكرة إلى هذا الرقم" }).click();
  await expect(fix).toHaveCount(0);
  await expect(flow.getByTestId("message-status")).toBeVisible();

  // Start over: a reason and the car-and-key confirmation; the car comes back to stage 1, the number does not.
  await flow.getByRole("button", { name: "البدء من جديد" }).click();
  const again = flow.getByTestId("start-over");
  const confirm = again.getByRole("button", { name: "إلغاء التذكرة والبدء من جديد" });
  await again.locator(".choice", { hasText: "خطأ في البيانات" }).click();
  await expect(confirm).toBeDisabled();
  await again.getByLabel("السيارة والمفتاح مع العميل").check();
  await confirm.click();
  await expect(flow).toHaveAttribute("data-step", "customer");
  await expect(flow.getByLabel("اللوحة كما هي مكتوبة")).toHaveValue("FIX 1010");
  await expect(flow.getByLabel("رقم جوال العميل")).toHaveValue("");
  await valet.context.close();
});
