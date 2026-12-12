import { expect, test } from "@playwright/test";

const email = () => `e2e-${Date.now()}@example.com`;

test("track an investment from sign-up to simulation", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));

  await page.goto("/");
  await page.getByRole("button", { name: "Create an account" }).click();
  await page.getByLabel("Email").fill(email());
  await page.getByLabel("Password").fill("e2e-Test-pass-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText("Nothing here yet")).toBeVisible();

  // Add shares with an opening purchase; this also creates the first portfolio.
  await page.getByRole("button", { name: "Add investment" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("textbox", { name: "Name", exact: true }).fill("Test shares");
  await dialog.getByRole("combobox", { name: "Type", exact: true }).selectOption("stock_local");
  await dialog.getByLabel("Amount (KES)").fill("1000");
  await dialog.getByLabel("Units bought").fill("100");
  await dialog.getByRole("button", { name: "Add investment" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.locator(".hero > div").first()).toContainText("KES 1,000");

  await page.getByRole("link", { name: "Test shares" }).first().click();
  await page.getByRole("button", { name: "Update price" }).click();
  await dialog.getByLabel("Price per unit (KES)").fill("12");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(page.locator(".hero > div").first()).toContainText("KES 1,200.00");

  // Selling more than is held is refused with a reason, then a valid sale goes through.
  await page.getByRole("button", { name: "Record transaction" }).click();
  await dialog.getByRole("combobox", { name: "Type", exact: true }).selectOption("withdrawal");
  await dialog.getByLabel("Amount (KES)").fill("600");
  await dialog.getByLabel("Units").fill("500");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog.getByRole("alert")).toContainText("only hold 100");
  await dialog.getByLabel("Units").fill("50");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.locator(".hero > div").first()).toContainText("50 units");
  await expect(page.locator(".stat", { hasText: "Realised" }).last()).toContainText("+KES 100");

  await page.getByRole("button", { name: "Upload" }).click();
  await dialog.getByLabel("File").setInputFiles({ name: "note.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 test") });
  await dialog.getByRole("button", { name: "Upload" }).click();
  const file = page.waitForEvent("download");
  await page.getByRole("row", { name: /note.pdf/ }).getByRole("button", { name: "Download" }).click();
  expect((await file).suggestedFilename()).toBe("note.pdf");

  const report = page.waitForEvent("download");
  await page.getByRole("button", { name: "Statement PDF" }).click();
  expect((await report).suggestedFilename()).toMatch(/^statement-.*\.pdf$/);

  await page.getByRole("link", { name: "Simulator" }).click();
  await page.getByLabel("Years").fill("1");
  await page.getByLabel("Add now (KES)").fill("400");
  await page.getByLabel("Local stock return").fill("10");
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(page.locator(".stat", { hasText: "Your scenario" })).toContainText("KES 1,100");

  // The session survives a reload, and signing out ends it.
  await page.reload();
  await expect(page.getByRole("heading", { name: "Simulator" })).toBeVisible();
  for (const name of ["Transactions", "Insights", "Assistant", "Documents", "Alerts", "Settings"]) {
    await page.getByRole("link", { name }).first().click();
    await expect(page.getByRole("heading", { name, exact: true }).first()).toBeVisible();
  }
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(errors).toEqual([]);
});
