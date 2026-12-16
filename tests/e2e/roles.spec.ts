import { expect, test } from "@playwright/test";

import { PHONE, device, loginAs, loginValet, mainNav, noHorizontalOverflow } from "./helpers";

const DEMO_PLACE = "قاعة العرض التجريبية"; // the synthetic demo's place (seed_demo)

// Three roles (ADR-0011): what each one sees, and what the server refuses whatever the screen shows.

test("a valet has My work and Register car only; console pages and APIs are refused", async ({ browser }, info) => {
  test.skip(info.project.name !== "desktop", "sizes are explicit");
  const valet = await device(browser, PHONE);
  await loginValet(valet.page, "majed");
  await expect(mainNav(valet.page).getByRole("link")).toHaveText([/مهامي/, /تسجيل سيارة/]);
  for (const path of ["/operations", "/team", "/dashboard", "/settings", "/dev/simulator"]) {
    await valet.page.goto(path);
    await valet.page.waitForURL(/\/work$/); // the valet app has no such page
  }
  for (const url of ["/api/events/", "/api/staff", "/api/dashboard", "/api/outages", "/api/dev/sim/phones"]) {
    expect((await valet.page.request.get(url)).status(), url).toBe(403);
  }
  await valet.context.close();
});

test("a supervisor has Operations and Team; admin pages are refused", async ({ page }) => {
  await loginAs(page, "supervisor");
  await expect(mainNav(page).getByRole("link")).toHaveText(["التشغيل", "الفريق", /^الطلبات/]);
  await expect(page).toHaveURL(/\/events\/\d+$/); // the open operation opens directly
  for (const path of ["/dashboard", "/settings", "/settings/delivery", "/carryover"]) {
    await page.goto(path);
    await expect(page.getByTestId("forbidden")).toBeVisible();
  }
  for (const url of ["/api/staff", "/api/dashboard", "/api/config", "/api/integrations/whatsapp"]) {
    expect((await page.request.get(url)).status(), url).toBe(403);
  }
  expect((await page.request.get("/api/valet/work")).status()).toBe(403); // nor can they act as a valet
  await noHorizontalOverflow(page, "supervisor");
});

test("an admin has Dashboard, Operations, Team and Settings, with technical tools under Advanced", async (
  { page }, info) => {
  await loginAs(page, "admin");
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(mainNav(page).getByRole("link")).toHaveText(["لوحة المتابعة", "التشغيل", "الفريق", /^الطلبات/, "الإعدادات"]);
  await expect(page.getByTestId("request-to-ready-def")).toContainText(/من طلب العميل حتى يبلّغ الفاليه/);
  await page.getByTestId("add-staff").click(); // Add staff opens the Team page with the add form open
  await expect(page.getByTestId("add-person")).toHaveAttribute("open", "");
  await mainNav(page).getByRole("link", { name: "لوحة المتابعة" }).click();
  await mainNav(page).getByRole("link", { name: "الإعدادات" }).click();
  // ADR-0015/0019: the admin adds a zone to the place (Settings → Places and projects); its projects show it.
  await page.getByRole("navigation", { name: "الإعدادات" }).getByRole("link", { name: "الأماكن والمشاريع" }).click();
  await page.getByTestId(/^place-link-/).filter({ hasText: DEMO_PLACE }).first().click();
  await page.getByRole("link", { name: "مناطق الركن" }).click();
  const place = page.getByTestId(/^place-\d+$/);
  const code = info.project.name === "desktop" ? "P1" : "P2";
  await place.getByLabel("الرمز").fill(code.toLowerCase());
  await place.getByLabel("الاسم بالعربية").last().fill("الساحة الخارجية");
  await place.getByLabel("الاسم بالإنجليزية").last().fill("Outside yard");
  await place.getByRole("button", { name: "إضافة منطقة" }).click();
  await expect(place.getByTestId(`zone-${code}`)).toBeVisible();
  const tabs = page.getByRole("navigation", { name: "الإعدادات" });
  await expect(tabs).toContainText("متقدم");
  await tabs.getByRole("link", { name: "حالة واتساب" }).click();
  await expect(page.locator("main")).not.toContainText(/token|secret=/i);
  await tabs.getByRole("link", { name: "تسليم الرسائل" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("تسليم الرسائل");
  await noHorizontalOverflow(page, "admin settings");
});

test("an admin adds a valet with a password, the valet signs in, and only the admin changes it", async (
  { page, browser }, info) => {
  test.setTimeout(150_000);
  const n = info.project.name === "desktop" ? "1" : "2";
  const mobile = `055990000${n}`;
  await loginAs(page, "admin");
  await mainNav(page).getByRole("link", { name: "الفريق" }).click();
  const add = page.getByTestId("add-person");
  await add.locator("summary").click();
  await add.getByLabel("الاسم الكامل").fill(`نواف ${n} (تجريبي)`);
  await add.getByLabel("رقم الجوال").fill(mobile);
  await add.getByLabel(/^كلمة المرور$/).fill("short");
  await add.getByLabel("أضِفه إلى فريق هذه العملية").check();
  await add.getByRole("button", { name: "إضافة" }).click();
  await expect(add.getByRole("alert")).toContainText(/قصيرة أو شائعة/);
  await add.getByLabel(/^كلمة المرور$/).fill(`harbour-${n}-lamp`);
  await add.getByRole("button", { name: "إضافة" }).click();
  await expect(add.getByText("أُضيف. أعطه رقم جواله وكلمة المرور مباشرة.")).toBeVisible();
  const row = page.locator(".staff-row", { hasText: `نواف ${n} (تجريبي)` });
  await expect(row).toContainText("يستطيع الدخول");
  await expect(row).toContainText("ضمن الفريق");

  const person = await device(browser, PHONE);
  await person.page.goto("/login");
  await expect(person.page.getByRole("button", { name: /أول دخول/ })).toHaveCount(0); // no first-time step
  await person.page.getByLabel("رقم الجوال أو اسم المستخدم").fill(mobile);
  await person.page.getByLabel(/^كلمة المرور$/).fill(`harbour-${n}-lamp`);
  await person.page.getByRole("button", { name: /^دخول$/ }).click();
  await person.page.waitForURL(/\/work$/);
  // On the team, no shift yet: the valet enters the project themselves (ADR-0030).
  const picker = person.page.getByTestId("project-picker");
  const option = picker.locator(".project-option", { hasText: "ليلة العرض (تجريبي)" });
  await expect(option).toBeVisible();
  // The place's location, before entering (ADR-0024).
  await expect(option.getByTestId("place-map-link")).toHaveAttribute("href", /google\.com\/maps\?q=24\.7646,46\.6402/);
  await option.getByRole("button", { name: "دخول المشروع" }).click();
  const bar = person.page.getByTestId("project-bar");
  await expect(bar).toContainText("تعمل الآن في");
  await expect(bar).toContainText("ليلة العرض (تجريبي)");
  await expect(person.page.getByTestId("waiting-list")).toBeVisible();
  // Leaving asks once, then the picker is back.
  await bar.getByRole("button", { name: "مغادرة المشروع" }).click();
  await bar.getByRole("button", { name: "نعم، غادر" }).click();
  await expect(person.page.getByTestId("project-picker")).toBeVisible();

  // The admin changes it: the valet's open session ends and only the new password works.
  await row.getByRole("button", { name: "تغيير كلمة المرور" }).click();
  await row.getByLabel("كلمة المرور الجديدة").fill(`lantern-${n}-quay`);
  await row.getByRole("button", { name: "حفظ كلمة المرور" }).click();
  await expect(row.getByRole("status")).toContainText("حُفظت كلمة المرور الجديدة");
  await person.page.reload();
  await person.page.waitForURL(/\/login$/);
  await person.page.getByLabel("رقم الجوال أو اسم المستخدم").fill(mobile);
  await person.page.getByLabel(/^كلمة المرور$/).fill(`lantern-${n}-quay`);
  await person.page.getByRole("button", { name: /^دخول$/ }).click();
  await person.page.waitForURL(/\/work$/);
  await person.context.close();

  // Made an admin, the person signs in with the same kind of password; the admin can still change it.
  await row.getByLabel(`تغيير الدور: نواف ${n} (تجريبي)`).selectOption("ADMIN");
  // A valet becoming an admin needs a new password of 12+ characters with the change (review fix, ADR-0018).
  await row.locator(".confirm-inline").getByLabel("كلمة المرور الجديدة").fill(`harbour-lantern-${n}-quay`);
  await row.getByRole("button", { name: "تغيير الدور" }).click();
  await expect(row).toContainText("مسؤول النظام");
  await expect(row.getByRole("button", { name: "تغيير كلمة المرور" })).toBeVisible();
});


test("a project follows its place, adds its own zone, hides one and changes a timing", async ({ page }, info) => {
  test.setTimeout(120_000);
  const n = info.project.name === "desktop" ? "1" : "2";
  await loginAs(page, "admin");
  await page.goto("/settings/operation");
  await page.getByTestId(/^place-link-/).filter({ hasText: DEMO_PLACE }).first().click();
  await page.getByTestId(/^event-/).first().getByRole("link", { name: "الإعدادات" }).click();
  await expect(page.getByRole("navigation", { name: "مسار الصفحة" })).toContainText("كل الأماكن"); // Place › Project
  await expect(page.getByRole("heading", { level: 1 })).toContainText("إعدادات المشروع");
  await expect(page.getByTestId("project-team")).toContainText("ضمن الفريق"); // the demo team is on the project

  // An extra zone for this project only, renamed in place.
  const zones = page.getByTestId("project-zones");
  await zones.getByLabel("الرمز").fill(`q${n}`);
  await zones.getByLabel("الاسم بالعربية").last().fill("موقف مؤقت");
  await zones.getByLabel("الاسم بالإنجليزية").last().fill("Temporary lot");
  await zones.getByRole("button", { name: "إضافة منطقة لهذا المشروع" }).click();
  const extra = zones.getByTestId(`zone-Q${n}`);
  await expect(extra).toContainText("لهذا المشروع فقط");

  // A place zone hidden here, then shown again (other tests park in it).
  const zoneA = zones.getByTestId("zone-A");
  await zoneA.getByRole("button", { name: "إخفاء هنا" }).click();
  await expect(zoneA).toContainText("مخفية في هذا المشروع");
  await zoneA.getByRole("button", { name: "إظهار هنا" }).click();
  await expect(zoneA).not.toContainText("مخفية في هذا المشروع");

  // A timing changed for this project, then reset to follow the place.
  const timings = page.locator("section", { has: page.getByRole("heading", { name: /أزمنة التوزيع/ }) });
  await timings.getByLabel("مهلة قبول العرض").fill("50");
  await timings.getByRole("button", { name: "حفظ" }).click();
  await expect(timings).toContainText("مُغيَّر هنا");
  await timings.getByRole("button", { name: "إعادة إلى المكان" }).click();
  await expect(timings).not.toContainText("مُغيَّر هنا");
  await noHorizontalOverflow(page, "project settings");
});

test("an admin adds a place with its location, opens a project inside it, and sees it on Operations", async (
  { page }, info) => {
  test.setTimeout(120_000);
  const n = info.project.name === "desktop" ? "1" : "2";
  await loginAs(page, "admin");
  await page.goto("/settings/operation");
  await page.getByRole("button", { name: "إضافة مكان" }).click();
  const form = page.getByTestId("add-place");
  await form.getByLabel("اسم المكان").fill(`قاعة الخريطة ${n}`);
  // A pasted Google Maps link sets the pin (no map tiles or search needed).
  await form.getByRole("searchbox", { name: "اسم المكان أو الحي، أو رابط خرائط Google" })
    .fill("https://www.google.com/maps/place/x/@24.711667,46.674167,17z");
  await form.getByRole("button", { name: "بحث" }).click();
  await expect(form).toContainText("24.71167, 46.67417");
  await form.getByRole("button", { name: "التالي" }).click();
  await form.getByLabel("خطافات المفاتيح").fill("40");
  await form.getByRole("button", { name: "إنشاء المكان" }).click();

  // The new place opens on its Projects tab: the parent, with a new child project.
  await expect(page).toHaveURL(/\/settings\/places\/\d+\/projects$/);
  await expect(page.locator(".page-subtitle")).toContainText(`قاعة الخريطة ${n}`);
  await expect(page.getByRole("link", { name: "افتح في خرائط Google" }).first())
    .toHaveAttribute("href", /maps\?q=24\.711667,46\.674167/);
  await page.getByLabel("الاسم").fill(`مشروع الخريطة ${n}`);
  await page.getByLabel(/موعد البدء/).fill("2026-12-20T20:00");
  await page.getByRole("button", { name: "مشروع جديد" }).click();
  const project = page.getByTestId(/^event-/).filter({ hasText: `مشروع الخريطة ${n}` });
  await expect(project).toBeVisible();

  // Operations: one card per open project; the new one is listed beside the demo project.
  await mainNav(page).getByRole("link", { name: "التشغيل" }).click();
  const card = page.getByTestId(/^project-\d+$/).filter({ hasText: `مشروع الخريطة ${n}` });
  await expect(card).toContainText("مركونة");
  await card.click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(`مشروع الخريطة ${n}`);
  await page.getByRole("link", { name: "كل المشاريع" }).click();
  await expect(page).toHaveURL(/\/operations$/);
  await noHorizontalOverflow(page, "operations projects");

  // Closed again, so the shared demo keeps one open project for the other tests.
  await page.goto("/settings/operation");
  await page.getByTestId(/^place-link-/).filter({ hasText: `قاعة الخريطة ${n}` }).first().click();
  await project.getByRole("button", { name: "إغلاق المشروع" }).click();
  await project.getByRole("button", { name: "تأكيد" }).click();
  await expect(project).toContainText(/مغلقة|مغلق|CLOSED/);
});

test("the place map suggests places while typing, inside Saudi Arabia and near the map's view", async ({ page }) => {
  // Photon (ADR-0027) is answered here, so the test never depends on an outside service.
  const asked: string[] = [];
  await page.route("https://photon.komoot.io/api/**", async (route) => {
    asked.push(route.request().url());
    await route.fulfill({ json: { features: [{ geometry: { coordinates: [39.611162, 24.468680] },
      properties: { name: "قاعة تجريبية للاختبار", district: "حي تجريبي", city: "المدينة المنورة" } }] } });
  });
  await loginAs(page, "admin");
  await page.goto("/settings/operation");
  await page.getByRole("button", { name: "إضافة مكان" }).click();
  const form = page.getByTestId("add-place");
  await form.getByRole("searchbox", { name: "اسم المكان أو الحي، أو رابط خرائط Google" }).pressSequentially("قاعة تج");
  const suggestion = form.getByRole("button", { name: /قاعة تجريبية للاختبار/ });
  await expect(suggestion).toContainText("حي تجريبي، المدينة المنورة"); // no Search press needed
  await suggestion.click();
  await expect(form).toContainText("24.46868, 39.61116");
  expect(asked.at(-1)).toContain("bbox=34.5,16.3,55.7,32.3"); // inside Saudi Arabia
  expect(asked.at(-1)).toMatch(/lat=\d+\.\d+&lon=\d+\.\d+/); // near the map's view
  expect(asked.length).toBeLessThanOrEqual(2); // one request after a pause, not one per letter
});

test("an admin renames an empty project, deletes it, then deletes the empty place", async ({ page }, info) => {
  test.setTimeout(120_000);
  const n = info.project.name === "desktop" ? "1" : "2";
  await loginAs(page, "admin");
  await page.goto("/settings/operation");
  await page.getByRole("button", { name: "إضافة مكان" }).click();
  const form = page.getByTestId("add-place");
  await form.getByLabel("اسم المكان").fill(`قاعة للحذف ${n}`);
  await form.getByRole("searchbox", { name: "اسم المكان أو الحي، أو رابط خرائط Google" }).fill("24.70, 46.67");
  await form.getByRole("button", { name: "بحث" }).click();
  await form.getByRole("button", { name: "التالي" }).click();
  await form.getByLabel("خطافات المفاتيح").fill("10");
  await form.getByRole("button", { name: "إنشاء المكان" }).click();
  await expect(page).toHaveURL(/\/settings\/places\/\d+\/projects$/);
  await page.getByLabel("الاسم").fill(`مشروع للحذف ${n}`);
  await page.getByLabel(/موعد البدء/).fill("2026-12-28T19:00");
  await page.getByRole("button", { name: "مشروع جديد" }).click();
  const project = page.getByTestId(/^event-/).filter({ hasText: `مشروع للحذف ${n}` });
  await project.getByRole("link", { name: "الإعدادات" }).click();

  // Its name and start can be changed (ADR-0024).
  const details = page.getByTestId("project-details");
  await details.getByLabel("الاسم").fill(`مشروع معدّل ${n}`);
  await details.getByRole("button", { name: "حفظ" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(`مشروع معدّل ${n}`);

  // Nothing was recorded in it: the server says it will be deleted for good, and it is.
  const removeProject = page.getByTestId("remove-project");
  await removeProject.getByRole("button", { name: "حذف المشروع" }).click();
  await expect(removeProject).toContainText("سيُحذف نهائيًا");
  await removeProject.getByRole("button", { name: "احذف نهائيًا" }).click();
  await expect(page).toHaveURL(/\/settings\/places\/\d+\/projects$/);
  await expect(page.getByTestId(/^event-/).filter({ hasText: `مشروع معدّل ${n}` })).toHaveCount(0);

  // The place is empty too.
  await page.getByRole("link", { name: "بيانات المكان" }).click();
  const removePlace = page.getByTestId("remove-place");
  await removePlace.getByRole("button", { name: "حذف المكان" }).click();
  await expect(removePlace).toContainText("سيُحذف نهائيًا");
  await removePlace.getByRole("button", { name: "احذف نهائيًا" }).click();
  await expect(page).toHaveURL(/\/settings\/operation$/);
  await expect(page.getByTestId(/^place-link-/).filter({ hasText: `قاعة للحذف ${n}` })).toHaveCount(0);
  await noHorizontalOverflow(page, "places after delete");
});

test("the project's supervisor adds a valet to the team from the project page and removes them", async (
  { page, browser }, info) => {
  test.setTimeout(120_000);
  const n = info.project.name === "desktop" ? "1" : "2";
  const name = `سلمان ${n} (تجريبي)`;
  await loginAs(page, "admin"); // a new valet, not on any team
  await mainNav(page).getByRole("link", { name: "الفريق" }).click();
  const add = page.getByTestId("add-person");
  await add.locator("summary").click();
  await add.getByLabel("الاسم الكامل").fill(name);
  await add.getByLabel("رقم الجوال").fill(`055991000${n}`);
  await add.getByLabel(/^كلمة المرور$/).fill(`meadow-${n}-river`);
  await add.getByLabel("أضِفه إلى فريق هذه العملية").uncheck(); // the supervisor adds them from the project page
  await add.getByRole("button", { name: "إضافة" }).click();
  await expect(add.getByText("أُضيف. أعطه رقم جواله وكلمة المرور مباشرة.")).toBeVisible();

  const supervisor = await device(browser, { width: 1024, height: 900 });
  await loginAs(supervisor.page, "supervisor"); // lands on the demo project's page
  const card = supervisor.page.getByTestId("project-team-card");
  await card.getByLabel("أضِف للفريق").selectOption({ label: `${name} · فاليه` });
  await card.getByRole("button", { name: "أضِف للفريق" }).click();
  const member = card.locator(".row", { hasText: name });
  await expect(member).toBeVisible();
  await member.getByRole("button", { name: "أزِل من الفريق" }).click();
  await expect(member).toHaveCount(0);
  await supervisor.context.close();
});

test("an admin prints key tags as A4 front and back sheets", async ({ page }) => {
  await loginAs(page, "admin");
  await page.goto("/settings/cards");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("ميداليات المفاتيح");
  await page.getByLabel("إلى رقم").fill("45");
  await expect(page.locator(".pc-sheet")).toHaveCount(4); // 45 key tags: 2 sheets, each a front and a back
  await expect(page.locator('.pc-sheet[data-side="back"]').first()).toContainText("001");
  await expect(page.getByRole("radio")).toHaveCount(0); // no printed customer cards (ADR-0023)
});
