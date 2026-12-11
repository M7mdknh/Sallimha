import { expect, test } from "@playwright/test";

import { cameraPhoto, device, enterCar, loginAs, loginValet, mainNav, parkHere, PHONE, SUPERVISOR } from "./helpers";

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

test("a place cannot be added without its location", async ({ page }) => {
  await loginAs(page, "admin");
  await page.goto("/settings/operation");
  await page.getByRole("button", { name: /^(إضافة مكان|Add place)$/ }).click();
  const form = page.getByTestId("add-place");
  await form.getByLabel(/^(اسم المكان|Place name)$/).fill("مكان بلا موقع");
  await form.getByRole("button", { name: /^(التالي|Next)$/ }).click();
  await expect(form.getByRole("alert")).toContainText(/اختر موقع المكان|Choose the place/);
  await expect(form.getByLabel(/^(خطافات المفاتيح|Key hooks)$/)).toHaveCount(0); // still on step 1
});

test("after a lost reply on Send ticket, the next registration starts empty, not with that customer's number", async (
  { browser }) => {
  // B08-03: the draft was cleared only on a confirmed reply, so the next car could be sent to the previous customer.
  const valet = await device(browser, PHONE);
  const page = valet.page;
  await loginValet(page, "fahad");
  let lost = false;
  await page.route("**/api/valet/intake", async (route) => {
    if (lost || route.request().method() !== "POST") return route.continue();
    lost = true;
    await route.fetch(); // the server registers the car and sends the ticket...
    await route.abort("connectionreset"); // ...but the reply never reaches the phone
  });
  await mainNav(page).getByRole("link", { name: /تسجيل سيارة|Register car/ }).click();
  const flow = page.getByTestId("register");
  await enterCar(flow, "0501239011", "LOST 1011 كامري");
  await flow.getByRole("button", { name: /إرسال التذكرة|Send ticket/ }).click();
  await expect(flow).toHaveAttribute("data-step", "photos", { timeout: 15_000 }); // the next poll shows it
  for (let i = 1; i <= 4; i += 1) {
    await flow.locator("input[type=file]").setInputFiles(await cameraPhoto(page, `lost-${i}`));
    await expect(flow.locator(".photo-count")).toContainText(`${i}`);
  }
  await flow.getByRole("button", { name: /بدء الركن|Start parking/ }).click();
  await parkHere(flow, { zone: "A", spot: "11", hook: "211" });
  await page.getByTestId("parked-done").getByRole("button", { name: /تسجيل سيارة|Register car/ }).click();
  await expect(flow.getByLabel(/^(رقم جوال العميل|Customer's mobile number)$/)).toHaveValue("");
  await expect(flow.getByLabel(/اللوحة كما هي مكتوبة|Plate as written/)).toHaveCount(0); // plate type not chosen yet
  await valet.context.close();
});

test("a photo format the server refuses is explained to the valet before it is sent", async ({ browser }) => {
  // B08-05: an undecodable photo (HEIF on some phones) was sent as is, refused, and shown as "could not be completed".
  const valet = await device(browser, PHONE);
  const page = valet.page;
  await loginValet(page, "majed");
  await mainNav(page).getByRole("link", { name: /تسجيل سيارة|Register car/ }).click();
  const flow = page.getByTestId("register");
  await enterCar(flow, "0501239031", "HEIF 3031 كامري");
  await flow.getByRole("button", { name: /إرسال التذكرة|Send ticket/ }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");
  let uploads = 0;
  page.on("request", (r) => { if (r.url().includes("/photo")) uploads += 1; });
  await flow.locator("input[type=file]").setInputFiles({ name: "car.heic", mimeType: "image/heic",
    buffer: Buffer.from("not a picture the browser can decode") });
  await expect(flow.getByRole("alert")).toContainText(/صيغة الصورة غير مدعومة|photo format is not supported/);
  expect(uploads).toBe(0);
  // Start over, so the valet holds no registration for later tests (the suite shares one seed; B10-10).
  await flow.getByRole("button", { name: "البدء من جديد" }).click();
  const again = flow.getByTestId("start-over");
  await again.locator(".choice", { hasText: "خطأ في البيانات" }).click();
  await again.getByLabel("السيارة والمفتاح مع العميل").check();
  await again.getByRole("button", { name: "إلغاء التذكرة والبدء من جديد" }).click();
  await expect(flow).toHaveAttribute("data-step", "customer");
  await valet.context.close();
});

test("a request that never answers does not freeze the page: polling resumes when the server does", async ({ page }) => {
  // B13-06: a poll waits for the previous one, and fetch had no time limit, so one stalled request kept the page
  // "out of date" with its actions disabled until the browser gave up on it.
  test.setTimeout(150_000);
  await loginAs(page, "supervisor");
  await page.goto("/outages");
  const banner = page.locator(".stale");
  await expect(page.locator("main button[data-mutation]").first()).toBeEnabled();
  let stall = true; // requests made while stalling never get an answer, even after the server is back
  await page.route("**/api/outages", (route) => (stall ? undefined : route.continue()));
  await expect(banner).toBeVisible({ timeout: 60_000 });
  stall = false;
  await expect(banner).toBeHidden({ timeout: 45_000 });
});
