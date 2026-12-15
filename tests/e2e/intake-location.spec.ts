// ADR-0013 in the browser. Positions come from Playwright's emulated geolocation or a scripted stub, and the map
// is not configured here: every location result in this file is SIMULATED, not a real-device Google Maps rehearsal.
import { type Browser, expect, type Page, test } from "@playwright/test";

import { nextCard,
  cameraPhoto, CAMRY, customerRequests, customerThread, enterCar, loginAs, loginValet, openTicket, parkHere, PHONE, pickCar,
  takeFromList, taskStep, VALETS,
} from "./helpers";

async function valetDevice(browser: Browser, lang: "ar" | "en", geo?: { latitude: number; longitude: number; accuracy: number }) {
  const context = await browser.newContext({ viewport: PHONE, hasTouch: true, isMobile: true,
    locale: lang === "ar" ? "ar-SA" : "en-GB", ...(geo ? { geolocation: geo, permissions: ["geolocation"] } : {}) });
  if (lang === "en") await context.addInitScript(() => window.localStorage.setItem("sallimha.lang", "en"));
  return { context, page: await context.newPage() };
}

async function photosAndStart(page: Page) {
  const flow = page.getByTestId("register");
  for (let i = 1; i <= 4; i += 1) {
    await flow.locator("input[type=file]").setInputFiles(await cameraPhoto(page, `p-${i}`));
    await expect(flow.locator(".photo-count")).toContainText(`${i}`);
  }
  await flow.getByRole("button", { name: /بدء الركن|Start parking/ }).click();
  await expect(flow).toHaveAttribute("data-step", "park");
  return flow;
}

/** The letters of one row of the plate preview (ADR-0026: the Arabic row above the English row). */
const letterXs = (page: Page, row: "ar" | "en" = "ar") => page.getByTestId("plate-preview")
  .locator(`.plate-letters[lang=${row}] .plate-letter`).evaluateAll((els) => els.map((e) => [e.textContent, e.getBoundingClientRect().x] as [string, number]));

test("phone and Saudi plate entry; a denied location still parks with the description (SIMULATED)", async (
  { browser }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes");
  test.setTimeout(150_000);
  const valet = await valetDevice(browser, "ar");
  await loginValet(valet.page, "majed");
  await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const flow = valet.page.getByTestId("register");
  const phone = flow.getByLabel("رقم جوال العميل");

  await flow.getByLabel("رقم الميدالية").fill(nextCard());
  await phone.fill("0501");
  await flow.getByLabel("الحروف").fill("أ ب ح");
  await flow.getByLabel("الأرقام").fill("٧٧١٢");
  // The make list searches Arabic everyday names too: جمس finds GMC (ADR-0015).
  await flow.getByRole("combobox", { name: "نوع السيارة" }).fill("جمس");
  await expect(flow.getByRole("option", { name: /جي إم سي/ })).toBeVisible();
  await pickCar(flow, { search: "تويوتا", option: /تويوتا/ }, CAMRY, /أبيض/);
  await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(flow.getByRole("alert")).toContainText("أقصر من المعتاد");
  await expect(phone).toHaveValue("0501"); // kept after the refusal
  await expect(flow).toHaveAttribute("data-step", "customer");

  // Arabic letters keep their reading order right to left; keyboard alef is read as the plate letter.
  const arabic = await letterXs(valet.page);
  expect(arabic.map(([c]) => c)).toEqual(["ا", "ب", "ح"]);
  expect(arabic[0][1]).toBeGreaterThan(arabic[1][1]);
  // The English row is generated: the Arabic letters in reverse reading order, as on the official plate.
  expect((await letterXs(valet.page, "en")).map(([c]) => c)).toEqual(["J", "B", "A"]);
  await expect(valet.page.getByTestId("plate-preview")).toContainText("7712");
  await expect(valet.page.getByTestId("plate-preview")).toContainText("٧٧١٢");

  await phone.fill("٠٥٠ ١٢٣-٩٨٨١"); // Arabic digits, a space and a hyphen
  await expect(flow.locator(".phone-read")).toContainText("+966 50 123 9881");
  await expect(flow.locator(".send-to .phone-confirm")).toContainText("+966 50 123 9881");
  await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");
  await expect(flow.getByTestId("message-status")).toBeVisible();

  await photosAndStart(valet.page);
  await flow.getByRole("button", { name: /استخدم موقعي/ }).click();
  await expect(flow.getByText(/إذن الموقع متوقف/)).toBeVisible(); // no permission granted in this browser
  await expect(flow.getByTestId("map-state")).toContainText("غير مُعدّة");
  await expect(flow.getByTestId("pin-block")).toHaveAttribute("data-pin", "none");
  await parkHere(flow, { zone: "B", spot: "7", note: "B1، بجانب العمود 12", hook: "171" });
  await expect(valet.page.getByTestId("parked-done")).toBeVisible();
  await valet.context.close();
});

test("a Latin plate keeps its order in English; a possible duplicate is caught; the saved pin guides retrieval (SIMULATED)",
  async ({ browser, page }, info) => {
    test.skip(info.project.name !== "desktop", "explicit device sizes");
    test.setTimeout(240_000);
    const sara = await valetDevice(browser, "en", { latitude: 24.7647, longitude: 46.6403, accuracy: 400 });
    await loginValet(sara.page, "sara");
    await sara.page.getByRole("link", { name: "Register car" }).click();
    const flow = sara.page.getByTestId("register");
    await flow.getByLabel("Key tag number").fill(nextCard());
    await flow.getByLabel("Customer's mobile number").fill("0501239882");
    await flow.getByLabel("Letters").fill("jba");
    await flow.getByLabel("Numbers").fill("4321");
    await pickCar(flow, { search: "chev", option: /Chevrolet/ }, { search: "tah", option: /^Tahoe$/ }, /White/);
    const latin = await letterXs(sara.page, "en");
    expect(latin.map(([c]) => c)).toEqual(["J", "B", "A"]);
    expect((await letterXs(sara.page, "ar")).map(([c]) => c)).toEqual(["ا", "ب", "ح"]); // the same plate
    expect(latin[0][1]).toBeLessThan(latin[1][1]);
    await flow.getByRole("button", { name: "Send ticket" }).click();
    const ticket = (await flow.locator(".ticket-no").textContent())!.trim();
    await photosAndStart(sara.page);

    // Located without a tap since ADR-0016; ±400 m is still never saved.
    await expect(flow.getByText(/too approximate/)).toBeVisible();
    await expect(flow.getByTestId("pin-block")).toHaveAttribute("data-pin", "none");
    await sara.context.setGeolocation({ latitude: 24.764712, longitude: 46.640312, accuracy: 12 });
    await flow.getByRole("button", { name: /Locate me again/ }).click();
    await expect(flow.getByTestId("pin-block")).toHaveAttribute("data-pin", "gps");
    await expect(flow.getByTestId("pin-block")).toContainText("±12 m");
    await parkHere(flow, { zone: "A", spot: "21", note: "level 2, by the lifts", hook: "172" }, /^Parked$/);
    await expect(sara.page.getByTestId("parked-done")).toBeVisible();

    // The same plate typed in Arabic by another valet: shown before anything is registered.
    const fahad = await valetDevice(browser, "ar");
    await loginValet(fahad.page, "fahad");
    await fahad.page.getByRole("link", { name: "تسجيل سيارة" }).click();
    const other = fahad.page.getByTestId("register");
    await other.getByLabel("رقم الميدالية").fill(nextCard());
    await other.getByLabel("رقم جوال العميل").fill("0501239883");
    await other.getByLabel("الحروف").fill("ا ب ح");
    await other.getByLabel("الأرقام").fill("4321");
    await pickCar(other, { search: "شفر", option: /شفروليه/ });
    await other.getByRole("button", { name: "إرسال التذكرة" }).click();
    await expect(other.getByTestId("possible-duplicate")).toContainText(ticket);
    await expect(other.getByRole("button", { name: /سيارة مختلفة/ })).toBeVisible();
    await expect(other).toHaveAttribute("data-step", "customer"); // nothing registered
    await fahad.context.close();

    // Retrieval: the place and the saved pin, with a link out that carries coordinates only.
    await sara.page.getByTestId("parked-done").getByRole("button", { name: "My work" }).click();
    await loginAs(page, "supervisor");
    await customerRequests(page, "+966501239882");
    const card = await takeFromList(sara.page, ticket);
    const place = card.getByTestId("place-view");
    await expect(place).toContainText("level 2, by the lifts");
    const href = await place.getByRole("link", { name: "Open in Google Maps" }).getAttribute("href");
    expect(href).toBe("https://www.google.com/maps/search/?api=1&query=24.764712%2C46.640312");
    await card.getByRole("button", { name: "Car ready" }).click();
    await (await taskStep(sara.page, "deliver")).getByRole("button", { name: "Delivered" }).click();
    await taskStep(sara.page, "none");
    await sara.context.close();
  });

test("a failed customer ticket is one supervisor issue with resend; the valet sees it and carries on (SIMULATED)", async (
  { browser, page }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes");
  test.setTimeout(150_000);
  await loginAs(page, "supervisor");
  await page.goto("/dev/simulator");
  await page.getByRole("button", { name: /اجعل الرسالة التالية تفشل/ }).click();
  await expect(page.getByText(/الرسالة التالية ستفشل/)).toBeVisible();

  const valet = await valetDevice(browser, "ar");
  // A position the phone reports from a minute ago (a cached fix): shown as stale, never saved.
  await valet.context.addInitScript(() => {
    navigator.geolocation.getCurrentPosition = (ok) => ok({
      coords: { latitude: 24.76, longitude: 46.64, accuracy: 8 }, timestamp: Date.now() - 60_000 } as GeolocationPosition);
  });
  await loginValet(valet.page, "fahad");
  await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const flow = valet.page.getByTestId("register");
  await enterCar(flow, "0501239884", "MSG 4400 لكزس");
  await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");
  await expect(flow.getByTestId("message-status")).toHaveAttribute("data-status", "failed", { timeout: 30_000 });
  const ticket = (await flow.locator(".ticket-no").textContent())!.trim();

  const panel = await openTicket(page, ticket.replace("#", ""));
  await expect(panel).toContainText("لم تصل — أُبلغ المشرف");
  await page.goto(page.url().replace(/\/tickets\/\d+$/, ""));
  await expect(page.getByTestId("problems")).toContainText("لم تصل رسالة إلى العميل");
  const again = await openTicket(page, ticket.replace("#", ""));
  await again.getByRole("button", { name: "إعادة إرسال التذكرة" }).first().click(); // the primary action opens
  await again.getByRole("button", { name: "إعادة إرسال التذكرة" }).last().click(); // its form submits
  await expect(again).toContainText(/في الانتظار|أُرسلت|وصلت/, { timeout: 30_000 });

  // A configured key whose map cannot load (Google blocked here): labelled, and parking carries on.
  await valet.page.route("**/api/maps/config", (r) => r.fulfill({ json: { configured: true, api_key: "test-key", map_id: "" } }));
  await valet.page.route(/https:\/\/maps\.googleapis\.com\/.*/, (r) => r.abort());
  await photosAndStart(valet.page);
  await flow.getByRole("button", { name: /الخريطة: تحقق أو ضع الدبوس/ }).click();
  await expect(flow.getByTestId("map-state")).toContainText("تعذّر تحميل الخريطة", { timeout: 20_000 });
  await flow.getByRole("button", { name: /استخدم موقعي/ }).click();
  await expect(flow.getByText("الموقع قديم. أعد المحاولة.")).toBeVisible();
  await expect(flow.getByTestId("pin-block")).toHaveAttribute("data-pin", "none");
  await parkHere(flow, { zone: "C", spot: "4", hook: "173" });
  await expect(valet.page.getByTestId("parked-done")).toBeVisible();
  await valet.context.close();
});


/** The page as the phone reports it when the screen locks or the valet switches app, and back. */
const setVisible = (page: Page, visible: boolean) => page.evaluate((v) => {
  Object.defineProperty(document, "visibilityState", { value: v ? "visible" : "hidden", configurable: true });
  Object.defineProperty(document, "hidden", { value: !v, configurable: true });
  document.dispatchEvent(new Event("visibilitychange"));
}, visible);

test("the parking pin follows the valet's phone without a tap; the customer gets the photo and the button (SIMULATED)",
  async ({ browser, page }, info) => {
    test.skip(info.project.name !== "desktop", "explicit device sizes");
    test.setTimeout(180_000);
    const valet = await valetDevice(browser, "ar", { latitude: 24.7136, longitude: 46.6753, accuracy: 10 });
    await loginValet(valet.page, "majed");
    await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
    const flow = valet.page.getByTestId("register");
    await enterCar(flow, "0501239885", "PIN 1600 كامري");
    await flow.getByRole("button", { name: "إرسال التذكرة" }).click();
    await expect(flow).toHaveAttribute("data-step", "photos");
    await photosAndStart(valet.page);

    // ADR-0016: no tap. The pin follows the phone while the parking form is open.
    const pin = flow.getByTestId("pin-block");
    await expect(pin).toHaveAttribute("data-pin", "gps");
    await expect(pin).toContainText("±10 m");
    await valet.context.setGeolocation({ latitude: 24.71372, longitude: 46.67541, accuracy: 7 });
    await expect(pin).toContainText("±7 m");
    // A phone that slept (screen locked while driving) drops the old reading and takes a new one on return.
    await setVisible(valet.page, false);
    await expect(pin).toHaveAttribute("data-pin", "none");
    await setVisible(valet.page, true);
    await expect(pin).toHaveAttribute("data-pin", "gps");
    // Clear is the valet's choice: new readings do not pin again until Locate again.
    await pin.getByRole("button", { name: "إزالة" }).click();
    await valet.context.setGeolocation({ latitude: 24.71375, longitude: 46.67545, accuracy: 6 });
    await valet.page.waitForTimeout(1_500);
    await expect(pin).toHaveAttribute("data-pin", "none");
    await pin.getByRole("button", { name: /حدّد موقعي مرة أخرى|استخدم موقعي/ }).click();
    await expect(pin).toContainText("±6 m");

    const parked = valet.page.waitForRequest((r) => /\/api\/valet\/tickets\/\d+\/park$/.test(r.url()));
    await parkHere(flow, { zone: "A", spot: "16", hook: "186" });
    const body = (await parked).postDataJSON();
    expect(body).toMatchObject({ location_source: "gps", lat: 24.71375, lng: 46.67545, accuracy_m: 6 });
    await expect(valet.page.getByTestId("parked-done")).toBeVisible();
    await valet.context.close();

    // The customer's thread: "we've received your car", then the parked message with the digital card and the button.
    await loginAs(page, "supervisor");
    await customerThread(page, "+966501239885");
    const log = page.getByRole("log");
    await expect(log.locator(".bubble-out").first()).toContainText("استلمنا مركبتك ضمن خدمة صف السيارات");
    const photoMessage = log.locator(".bubble-out").filter({ hasText: "تم ركن مركبتك، وهذه بطاقتها" });
    await expect(photoMessage).toBeVisible({ timeout: 30_000 });
    const photo = photoMessage.getByRole("img", { name: "صورة المركبة" });
    await expect(photo).toBeVisible();
    expect(await photo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
    await photoMessage.getByRole("button", { name: "اطلب سيارتي" }).click();
    await expect(log.locator(".bubble-out").last()).toContainText(/استلمنا طلبك/, { timeout: 30_000 });
  });

test("with location refused, Parked still saves the place without a pin (SIMULATED)", async ({ browser }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes");
  test.setTimeout(150_000);
  const valet = await valetDevice(browser, "en");
  await loginValet(valet.page, "sara");
  await valet.page.getByRole("link", { name: "Register car" }).click();
  const flow = valet.page.getByTestId("register");
  await enterCar(flow, "0501239886", "NOP 1601 Camry");
  await flow.getByRole("button", { name: "Send ticket" }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");
  await photosAndStart(valet.page);
  await expect(flow.getByText(/permission is off/i)).toBeVisible(); // asked on its own, refused by this browser
  await expect(flow.getByTestId("pin-block")).toHaveAttribute("data-pin", "none");
  const parked = valet.page.waitForRequest((r) => /\/api\/valet\/tickets\/\d+\/park$/.test(r.url()));
  await parkHere(flow, { zone: "B", spot: "3", hook: "187" });
  expect((await parked).postDataJSON()).toMatchObject({ location_source: "" });
  await expect(valet.page.getByTestId("parked-done")).toBeVisible();
  await valet.context.close();
});

test("a screen that fails to download shows a retry instead of a blank page", async ({ browser }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes");
  const valet = await valetDevice(browser, "ar");
  await valet.page.route(/\/assets\/ValetApp-.*\.js$/, (r) => r.abort());
  await valet.page.goto("/login");
  await valet.page.getByLabel(/رقم الجوال أو اسم المستخدم/).fill(`0${VALETS.majed.phone.slice(4)}`);
  await valet.page.getByLabel(/^كلمة المرور$/).fill(VALETS.majed.password);
  await valet.page.getByRole("button", { name: /^دخول$/ }).click();
  await expect(valet.page.getByText("تعذّر تحميل البيانات")).toBeVisible();
  await valet.page.unroute(/\/assets\/ValetApp-.*\.js$/);
  await valet.page.getByRole("button", { name: "إعادة المحاولة" }).click();
  await expect(valet.page.getByTestId("connection")).toBeVisible();
  await valet.context.close();
});

test("the car list ignores hamza, digit shapes and separators, and offers typing only when nothing matches", async (
  { browser }, info) => {
  test.skip(info.project.name !== "desktop", "one search check is enough; sizes are explicit");
  const valet = await valetDevice(browser, "ar");
  await loginValet(valet.page, "majed");
  await valet.page.getByRole("link", { name: "تسجيل سيارة" }).click();
  const flow = valet.page.getByTestId("register");
  const make = flow.getByRole("combobox", { name: "نوع السيارة" });
  await expect(make).toBeEnabled({ timeout: 15_000 });
  await make.fill("اودي"); // typed without the hamza
  await expect(flow.getByRole("option", { name: /أودي/ })).toBeVisible();
  await make.fill("شانجان");
  await flow.getByRole("option", { name: /شانجان/ }).click();
  const model = flow.getByRole("combobox", { name: /^الطراز/ });
  await model.fill("cs ٧٥"); // a space and Arabic-Indic digits
  await expect(flow.getByRole("option", { name: "CS75 Plus" })).toBeVisible();
  await model.fill("CS75");
  await expect(flow.getByRole("option", { name: /ليست في القائمة/ })).toHaveCount(0); // an exact match: no typing offer
  await model.fill("CS99");
  await expect(flow.getByRole("option", { name: /ليست في القائمة/ })).toBeVisible();
  await valet.context.close();
});
