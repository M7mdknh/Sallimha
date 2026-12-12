import { randomUUID } from "node:crypto";
import { appendFileSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { type Browser, type BrowserContext, expect, type Locator, type Page } from "@playwright/test";

// Demo accounts are synthetic and local-only (services/api/ops/management/commands/seed_demo.py).
// Valets sign in with their mobile number; supervisors and admins with a username.
export const VALETS = {
  majed: { name: "ماجد (تجريبي)", phone: "+966550000101", password: "sallimha-demo-valet-101" },
  sara: { name: "سارة (تجريبي)", phone: "+966550000102", password: "sallimha-demo-valet-102" },
  fahad: { name: "فهد (تجريبي)", phone: "+966550000103", password: "sallimha-demo-valet-103" },
} as const;
export type ValetKey = keyof typeof VALETS;
export const SUPERVISOR = { username: "supervisor", password: "sallimha-demo-supervisor" };
export const ADMIN = { username: "admin", password: "sallimha-demo-admin" };

async function fillSignIn(page: Page, username: string, password: string) {
  await page.goto("/login");
  await page.getByLabel(/رقم الجوال أو اسم المستخدم|Mobile number or username/).fill(username);
  await page.getByLabel(/^(كلمة المرور|Password)$/).fill(password);
  await page.getByRole("button", { name: /^(دخول|Sign in)$/ }).click();
}

/** Signs in a supervisor or the admin: mobile number or username and password only (ADR-0018). */
export async function loginAs(page: Page, account: "supervisor" | "admin") {
  const who = account === "admin" ? ADMIN : SUPERVISOR;
  await fillSignIn(page, who.username, who.password);
  await expect(mainNav(page)).toBeVisible();
  if (account === "supervisor") await openProject(page); // supervisors land on their projects; open the demo one
}

/** Operations lists one card per project (ADR-0019 amendment); this opens the synthetic demo project (other tests may
 *  open and close projects of their own meanwhile). */
export async function openProject(page: Page) {
  await expect(page).toHaveURL(/\/(operations)?$/);
  await page.getByTestId(/^project-\d+$/).filter({ hasText: "ليلة العرض" }).first().click();
  await page.waitForURL(/\/events\/\d+$/);
}

export async function loginValet(page: Page, valet: ValetKey) {
  const v = VALETS[valet];
  await fillSignIn(page, `0${v.phone.slice(4)}`, v.password); // typed the local way: 05…
  await page.waitForURL(/\/work$/);
  await expect(page.getByTestId("connection")).toBeVisible();
}

/** A separate browser (own cookies) per person, sized like their device. */
export async function device(browser: Browser, size: { width: number; height: number }, lang: "ar" | "en" = "ar"):
  Promise<{ context: BrowserContext; page: Page }> {
  const context = await browser.newContext({ viewport: size, hasTouch: size.width < 768,
    isMobile: size.width < 768, locale: lang === "ar" ? "ar-SA" : "en-GB" });
  if (lang === "en") await context.addInitScript(() => window.localStorage.setItem("sallimha.lang", "en"));
  return { context, page: await context.newPage() };
}

export const PHONE = { width: 390, height: 844 };
export const SMALL_PHONE = { width: 360, height: 780 };
export const TABLET = { width: 768, height: 1024 };
export const TABLET_LANDSCAPE = { width: 1024, height: 768 };

export const mainNav = (page: Page) => page.getByRole("navigation", { name: /التنقل الرئيسي|Main navigation/ });

/** A real JPEG made by the browser's own canvas, so the app's resize step runs as it does on a phone. */
export async function cameraPhoto(page: Page, label: string): Promise<{ name: string; mimeType: string; buffer: Buffer }> {
  const base64 = await page.evaluate(async (text) => {
    const canvas = document.createElement("canvas");
    canvas.width = 2400;
    canvas.height = 1600;
    const g = canvas.getContext("2d")!;
    g.fillStyle = "#62429B";
    g.fillRect(0, 0, canvas.width, canvas.height);
    g.fillStyle = "#C6A15B";
    g.font = "bold 160px sans-serif";
    g.fillText(text, 120, 800);
    const blob: Blob = await new Promise((resolve) => canvas.toBlob((b) => resolve(b!), "image/jpeg", 0.9));
    const bytes = new Uint8Array(await blob.arrayBuffer());
    let binary = "";
    bytes.forEach((b) => { binary += String.fromCharCode(b); });
    return btoa(binary);
  }, label);
  return { name: `${label}.jpg`, mimeType: "image/jpeg", buffer: Buffer.from(base64, "base64") };
}

/** Picks the make, and optionally the model and colour, from the searchable lists (ADR-0015). */
export async function pickCar(scope: Locator, make: { search: string; option: RegExp },
  model?: { search: string; option: RegExp }, colour?: RegExp) {
  const makeBox = scope.getByRole("combobox", { name: /^(نوع السيارة|Make)$/ });
  await expect(makeBox).toBeEnabled({ timeout: 15_000 }); // the list has loaded
  await makeBox.fill(make.search);
  await scope.getByRole("option", { name: make.option }).first().click();
  if (model) {
    await scope.getByRole("combobox", { name: /^(الطراز|Model)/ }).fill(model.search);
    await scope.getByRole("option", { name: model.option }).first().click();
  }
  if (colour) await scope.locator(".colour-choice", { hasText: colour }).click();
}

export const TOYOTA = { search: "toyota", option: /Toyota/ };
export const CAMRY = { search: "camry", option: /^Camry$/ };

/** Stage 1 inputs: the customer's number and the car. Test plates are typed as "Other plate" (as written); the car is
 *  a white Toyota Camry picked from the lists (the rest of the test's vehicle text is not used). */
/** A paired card for a test registration (ADR-0022): every registration in a run gets its own number (100–998, above
 *  the demo seed's tickets), whichever worker makes it. Workers append a token to one file per run (an O_APPEND write is
 *  atomic) and take their token's line as the number, so parallel tests never hold the same card. */
const CARD_FILE = join(tmpdir(), `sallimha-e2e-cards-${process.env.E2E_RUN_ID ?? "local"}.txt`);
export function nextCard(): string {
  const token = randomUUID();
  appendFileSync(CARD_FILE, `${token}\n`);
  return String(100 + (readFileSync(CARD_FILE, "utf8").split("\n").indexOf(token) % 899));
}

export async function enterCar(flow: Locator, guest: string, vehicle: string) {
  const phone = flow.getByLabel(/^(رقم جوال العميل|Customer's mobile number)$/);
  await expect(phone).toBeVisible(); // the form has rendered: only now does a missing card field mean there is none
  const card = flow.getByLabel(/^(رقم الميدالية|Key tag number)$/);
  if (await card.count()) await card.fill(nextCard()); // the valet app; a supervisor's relayed registration has none
  await phone.fill(guest);
  const [, plate, rest] = vehicle.match(/^(\S+ \S+)\s*(.*)$/) ?? [vehicle, vehicle, ""];
  await flow.locator(".segment", { hasText: /لوحة أخرى|Other plate/ }).click();
  await flow.getByLabel(/اللوحة كما هي مكتوبة|Plate as written/).fill(plate);
  // The supervisor's relayed registration still takes the car in words (ADR-0015); the valet app uses the lists.
  const words = flow.getByLabel(/^(النوع واللون|Make and colour)$/);
  if (await words.count()) await words.fill(rest || "سيارة");
  else await pickCar(flow, TOYOTA, CAMRY, /أبيض|White/);
}

/** The valet registers a car in three stages: customer and car (ticket sent), photos then Start parking, place and
 *  key hook. No receipt question (ADR-0013). */
export async function registerAndPark(page: Page, car: { guest: string; vehicle: string; zone: string; spot: string;
  hook?: string; note?: string }) {
  await page.getByRole("navigation", { name: /التنقل الرئيسي|Main navigation/ }).getByRole("link", { name: /تسجيل سيارة|Register car/ }).click();
  const flow = page.getByTestId("register");
  await enterCar(flow, car.guest, car.vehicle);
  await expect(flow.locator(".send-to .phone-confirm")).toContainText(car.guest.slice(-4));
  await flow.getByRole("button", { name: /إرسال التذكرة|Send ticket/ }).click();
  await expect(flow).toHaveAttribute("data-step", "photos");
  for (let i = 1; i <= 2; i += 1) { // one is enough (ADR-0025); the second shows more are still taken
    await flow.locator("input[type=file]").setInputFiles(await cameraPhoto(page, `car-${i}`));
    await expect(flow.locator(".photo-count")).toContainText(`${i}`);
  }
  await expect(flow).toHaveAttribute("data-step", "start_parking");
  await flow.getByRole("button", { name: /بدء الركن|Start parking/ }).click();
  await expect(flow).toHaveAttribute("data-step", "park");
  await parkHere(flow, car);
  await expect(page.getByTestId("parked-done")).toBeVisible();
  const ticket = (await page.getByTestId("parked-done").locator("bdi").textContent())!.trim();
  await page.getByTestId("parked-done").getByRole("button", { name: /مهامي|My work/ }).click();
  return ticket;
}

/** The key tag number at parking or a move: the number on the tag clipped to the key, which is the ticket's own number
 *  (ADR-0026). Read from the card's ticket number, as a valet reads it off the tag. Returns it. */
export async function typeKeyTag(flow: Locator): Promise<string> {
  const shown = (await flow.locator(".ticket-no").first().textContent()) ?? "";
  const tag = String(Number(shown.replace(/\D/g, "")));
  await flow.getByLabel(/^(رقم الميدالية|Key tag number)/).fill(tag);
  return tag;
}

/** Stage 3 without a pin: zone, spot, description and the key tag (the map is not configured in tests). `hook` is
 *  ignored: the key hangs on its tag's hook (ADR-0026). */
export async function parkHere(flow: Locator, car: { zone: string; spot: string; hook?: string; note?: string },
  submit: RegExp = /^(تم الركن|Parked)$/) {
  await flow.locator(".choice", { hasText: car.zone }).click();
  await flow.getByLabel(/^(الموقف|Spot)$/).fill(car.spot);
  if (car.note) await flow.getByLabel(/وصف قصير|Short description/).fill(car.note);
  await typeKeyTag(flow);
  await flow.getByRole("button", { name: submit }).click();
}

/** The valet takes a waiting request from the open list (ADR-0014) and gets the "bring" card. */
export async function takeFromList(page: Page, ticketOrCar: string | RegExp) {
  const row = page.getByTestId("waiting-row").filter({ hasText: ticketOrCar });
  await expect(row).toBeVisible({ timeout: 30_000 });
  await row.getByRole("button", { name: /سأحضرها|I'll bring it/ }).click();
  return taskStep(page, "bring");
}

/** The valet's current task card (waits for the server's step). */
export async function taskStep(page: Page, step: string) {
  await expect(page.getByTestId("task-card")).toHaveAttribute("data-step", step, { timeout: 30_000 });
  return page.getByTestId("task-card");
}

// --- the customer, through the development simulator (every message here is SIMULATED) -------------------

export async function customerThread(page: Page, phone: string, timeout = 30_000) {
  await page.goto("/dev/simulator");
  await expect(page.getByText(/محاكاة — لا تصل أي رسالة إلى هاتف حقيقي|SIMULATED/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: new RegExp(phone.replace("+", "\\+")) })).toBeVisible({ timeout });
  await page.getByRole("button", { name: new RegExp(phone.replace("+", "\\+")) }).click();
  await expect(page.getByRole("heading", { level: 2, name: phone })).toBeVisible();
}

/** The customer taps "Request my car" on their WhatsApp ticket. */
export async function customerRequests(page: Page, phone: string) {
  await customerThread(page, phone);
  await page.getByRole("log").getByRole("button", { name: "اطلب سيارتي" }).last().click();
  await expect(page.getByRole("log").locator(".bubble-out").last()).toContainText(/استلمنا طلبك|طلبك/, { timeout: 30_000 });
}

/** The customer's "car ready" message: it names the ticket and carries no code (ADR-0014). */
export async function customerReady(page: Page, phone: string, ticket: string) {
  await customerThread(page, phone);
  const ready = page.getByRole("log").locator(".bubble-out").filter({ hasText: /جاهزة|is ready/ }).last();
  await expect(ready).toContainText(ticket, { timeout: 30_000 });
  await expect(ready).not.toContainText(/\b\d{6}\b/);
}

export async function customerSays(page: Page, phone: string, text: string) {
  await customerThread(page, phone);
  await page.getByLabel(/رسالة|Message/).fill(text);
  await page.getByRole("button", { name: /إرسال|Send/ }).click();
}

/** Opens a ticket's detail from Operations' search. */
export async function openTicket(page: Page, query: string) {
  await mainNav(page).getByRole("link", { name: /التشغيل|Operations/ }).click();
  await openProject(page);
  const finder = page.getByRole("search");
  await finder.getByLabel(/رقم التذكرة أو جزء من اللوحة|Ticket number or part of the plate/).fill(query);
  await finder.getByRole("button", { name: /^(بحث|Find)$/ }).click();
  await page.locator(".rows").getByRole("button", { name: new RegExp(query) }).first().click();
  await expect(page.locator(".ticket-panel")).toBeVisible();
  return page.locator(".ticket-panel");
}

/** Runs a ticket action (primary, or under More actions) and waits for its form to close. */
export async function ticketAction(panel: Locator, label: string, fill: (form: Locator) => Promise<void> = async () => {}) {
  const button = panel.getByRole("button", { name: label, exact: true }).first();
  if (!(await button.isVisible())) await panel.locator(".more-actions > summary").click();
  await button.click();
  const form = panel.locator(".action-form");
  await fill(form);
  await form.getByRole("button", { name: label, exact: true }).click();
  await expect(form).toHaveCount(0);
}

/** Fails with the page, width and the elements that stick out, so a layout regression is easy to locate. */
export async function noHorizontalOverflow(page: Page, label = "") {
  const culprits = await page.evaluate(() => {
    if (document.documentElement.scrollWidth <= window.innerWidth + 1) return [];
    const clipped = (el: Element) => {
      for (let p = el.parentElement; p; p = p.parentElement) {
        if (["auto", "scroll", "hidden", "clip"].includes(getComputedStyle(p).overflowX)) return true;
      }
      return false;
    };
    return [...document.querySelectorAll("body *")]
      .filter((el) => { const r = el.getBoundingClientRect(); return r.right > window.innerWidth + 1 || r.left < -1; })
      .filter((el) => !clipped(el))
      .slice(0, 5)
      .map((el) => `${el.tagName.toLowerCase()}.${[...el.classList].join(".")} "${(el.textContent ?? "").trim().slice(0, 40)}"`);
  });
  expect(culprits, `${label} at ${page.viewportSize()?.width}px: ${new URL(page.url()).pathname}`).toEqual([]);
}
