import { expect, test } from "@playwright/test";

import { loginAs, mainNav, SUPERVISOR } from "./helpers";

// Truthful states when the server or the session fails (B07-01, B07-03, B07-04, B07-05). Desktop project only: none
// of this depends on the screen size.
test.beforeEach(({}, info) => {
  test.skip(info.project.name !== "desktop", "behaviour, not layout; runs once");
});

test("a server error while loading the session keeps the address and offers a retry, not the sign-in page", async ({ page }) => {
  await page.route("**/api/auth/me", (route) => route.fulfill({ status: 503, json: { code: "service_unavailable" } }));
  await page.goto("/events/7/tickets/42");
  await expect(page.getByRole("button", { name: /إعادة المحاولة|Try again/ })).toBeVisible();
  await expect(page).toHaveURL(/\/events\/7\/tickets\/42$/);
  await expect(page.getByLabel(/^(كلمة المرور|Password)$/)).toHaveCount(0);
});

test("a poll slower than ten seconds does not report a lost connection while its next answer is on the way", async ({ page }) => {
  await loginAs(page, "supervisor");
  await page.goto("/outages");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  // Every later answer arrives 2 s after it is asked for; the page polls every 15 s.
  await page.route("**/api/outages", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 2_000));
    await route.continue();
  });
  const banner = page.locator(".stale");
  await expect(banner).toHaveCount(1); // the banner exists (hidden), so "hidden" below cannot pass vacuously
  for (let second = 0; second < 19; second += 1) { // across the next poll, which is in flight from ~15 s to ~17 s
    await page.waitForTimeout(1_000);
    await expect(banner).toBeHidden({ timeout: 100 });
  }
});

test("a session that ends while the page is open returns to the sign-in page", async ({ page, context }) => {
  await loginAs(page, "supervisor");
  await expect(mainNav(page)).toBeVisible();
  await context.clearCookies(); // as when the session expires or an admin changes the person's role
  await expect(page.getByLabel(/^(كلمة المرور|Password)$/)).toBeVisible({ timeout: 15_000 });
});

test("sign-in works on the next tap after the security-cookie request failed once", async ({ page }) => {
  let failed = false;
  await page.route("**/api/auth/csrf", (route) => {
    if (!failed) {
      failed = true;
      return route.abort("connectionreset");
    }
    return route.continue();
  });
  await page.goto("/login");
  await page.getByLabel(/رقم الجوال أو اسم المستخدم|Mobile number or username/).fill(SUPERVISOR.username);
  await page.getByLabel(/^(كلمة المرور|Password)$/).fill(SUPERVISOR.password);
  const signIn = page.getByRole("button", { name: /^(دخول|Sign in)$/ });
  await signIn.click();
  await expect(page.getByRole("alert")).toContainText(/انقطع الاتصال|Connection lost/);
  await signIn.click();
  await expect(mainNav(page)).toBeVisible();
});

test("a venue's map centre cannot be saved with a blank coordinate", async ({ page }) => {
  await loginAs(page, "admin");
  await page.goto("/settings/operation");
  const centres = page.getByTestId("venue-centres");
  await centres.locator("summary").click();
  const row = centres.locator("li.row").first();
  const save = row.getByRole("button", { name: /^(حفظ|Save)$/ });
  await expect(save).toBeEnabled(); // the demo venue has a centre
  await row.getByLabel(/خط العرض|Latitude/).fill("");
  await expect(save).toBeDisabled(); // a blank field would have been sent as 0
});
