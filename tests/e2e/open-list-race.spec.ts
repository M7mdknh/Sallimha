import { expect, test } from "@playwright/test";

import { customerRequests, device, loginAs, loginValet, PHONE, registerAndPark, taskStep } from "./helpers";

// ADR-0014: two valets tap "I'll bring it" on the same car at the same moment: exactly one gets it, and the other is
// told plainly (B10-07). Customer messages are SIMULATED.
test("two valets tap the same waiting car at once: one gets it, the other is told", async ({ page, browser }, info) => {
  test.skip(info.project.name !== "desktop", "explicit device sizes; runs once");
  test.setTimeout(240_000);
  const parker = await device(browser, PHONE);
  await loginValet(parker.page, "majed");
  const ticket = await registerAndPark(parker.page, { guest: "0501238851", vehicle: "RCE 8851 كامري", zone: "C",
    spot: "51", hook: "251" });
  const sara = await device(browser, PHONE);
  await loginValet(sara.page, "sara");
  const fahad = await device(browser, PHONE);
  await loginValet(fahad.page, "fahad");

  await loginAs(page, "supervisor");
  await customerRequests(page, "+966501238851");
  const rows = [sara.page, fahad.page].map((p) => p.getByTestId("waiting-row").filter({ hasText: ticket }));
  for (const row of rows) await expect(row).toBeVisible({ timeout: 30_000 });
  await Promise.all(rows.map((row) => row.getByRole("button", { name: "سأحضرها" }).click()));

  const outcome = async (p: typeof sara.page) => {
    const won = p.getByTestId("task-card").and(p.locator("[data-step='bring']"));
    const lost = p.getByRole("alert").filter({ hasText: /أخذها فاليه آخر|Another valet took it/ });
    await expect(won.or(lost)).toBeVisible({ timeout: 15_000 });
    return (await won.count()) > 0 ? "won" : "lost";
  };
  const results = [await outcome(sara.page), await outcome(fahad.page)];
  expect([...results].sort()).toEqual(["lost", "won"]);
  const winner = results[0] === "won" ? sara.page : fahad.page;
  // Finish the job, so later tests find both valets free (the suite shares one seed; B10-10).
  await (await taskStep(winner, "bring")).getByRole("button", { name: "السيارة جاهزة" }).click();
  await (await taskStep(winner, "deliver")).getByRole("button", { name: "تم التسليم" }).click();
  await taskStep(winner, "none");
  for (const v of [parker, sara, fahad]) await v.context.close();
});
