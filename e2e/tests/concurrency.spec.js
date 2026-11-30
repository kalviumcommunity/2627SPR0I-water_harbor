const { test, expect } = require('@playwright/test');

test.describe('UI Concurrency & Double-Submit Protection (BL-4.3)', () => {
  test('Issue reporting submit button disables immediately upon click', async ({ page }) => {
    await page.goto('/');

    // Find and click report button on the first water point
    const reportBtn = page.locator('button:has-text("Report"), a:has-text("Report")').first();
    if (await reportBtn.isVisible()) {
      await reportBtn.click();

      const descriptionField = page.locator('textarea, input[name="description"]');
      if (await descriptionField.isVisible()) {
        await descriptionField.fill('Automated E2E double submit test description');

        const submitBtn = page.locator('button[type="submit"]:has-text("Submit")');
        await expect(submitBtn).toBeEnabled();

        // Click submit and verify button becomes disabled immediately to avoid double submissions
        await submitBtn.click();
        await expect(submitBtn).toBeDisabled();
      }
    }
  });

  test('Resolve action locks during asynchronous request', async ({ page }) => {
    await page.goto('/staff');

    // In staff dashboard, verify action buttons disable on click
    const resolveBtns = page.locator('button:has-text("Resolve")');
    if (await resolveBtns.count() > 0) {
      const firstBtn = resolveBtns.first();
      await firstBtn.click();
      // Button must show loading state or be disabled immediately
      await expect(firstBtn).toBeDisabled();
    }
  });
});
