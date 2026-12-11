import { expect, test } from "@playwright/test";

import { noHorizontalOverflow } from "./helpers";

// The customer page at the site root (ADR-0021). The WhatsApp number here is synthetic (playwright.config.ts).

test("a visitor sees the customer page with WhatsApp, the registration and the team sign-in", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("وصلت، والباقي علينا.");
  await expect(page.getByText("خدمة صف السيارات لمناسباتك في المدينة المنورة.")).toBeVisible();
  const book = page.locator("#lp-book");
  await expect(book).toHaveAttribute("href", /^https:\/\/wa\.me\/966500000999\?text=/);
  await expect(book).toHaveAttribute("target", "_blank");
  await expect(page.getByText("+966 50 000 0999").first()).toBeVisible();

  // What guests receive: the product's own messages, with the sample ticket labelled.
  await expect(page.getByRole("heading", { name: "ما يصل ضيفك على واتساب" })).toBeVisible();
  await expect(page.getByText(/مثال توضيحي/)).toBeVisible();

  // The registration and its official verification link (no government emblem).
  await expect(page.getByText("مؤسسة فريق سلمهم لصف السيارات")).toBeVisible();
  await expect(page.getByText("7055500784").first()).toBeVisible();
  await expect(page.getByRole("link", { name: /تحقّق من السجل/ }))
    .toHaveAttribute("href", /^https:\/\/qr\.saudibusiness\.gov\.sa\/viewcr\?nCrNumber=/);
  await noHorizontalOverflow(page, "customer page");

  // English, then the team's way in.
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Arrive. We’ll take it from here.");
  await page.getByRole("link", { name: "Team sign-in" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.getByRole("button", { name: "العربية" }).click();
});

test("on a phone the WhatsApp button follows the visitor once the page's own button is off screen", async ({ page }, info) => {
  test.skip(info.project.name !== "mobile", "the floating button is for phones");
  await page.goto("/");
  const float = page.locator(".lp-float");
  await expect(float).not.toHaveClass(/is-shown/);
  await page.getByRole("heading", { name: "احجز سلّمهم لمناسبتك" }).scrollIntoViewIfNeeded();
  await expect(float).toHaveClass(/is-shown/);
  await expect(float).toHaveAttribute("href", /^https:\/\/wa\.me\/966500000999/);
});
