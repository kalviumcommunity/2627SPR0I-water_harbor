const { test, expect } = require('@playwright/test');

test.describe('UI Concurrency & Double-Submit Protection (BL-4.3)', () => {
  test('Issue reporting submit button disables immediately upon click', async ({ page }) => {
    // Delay the POST submission briefly so that in-flight disabled state can be deterministically asserted
    await page.route('**/api/reports*', async (route) => {
      if (route.request().method() === 'POST') {
        await new Promise((resolve) => setTimeout(resolve, 800));
      }
      await route.continue();
    });

    await page.goto('/report');

    // Select an operational water point from dropdown that does not have an active report
    const wpSelect = page.locator('#waterpoint-select');
    await expect(wpSelect).toBeVisible();
    await wpSelect.selectOption({ index: 2 });

    const descriptionField = page.locator('textarea#issue-description, textarea');
    await expect(descriptionField).toBeVisible({ timeout: 5000 });
    await descriptionField.fill('Automated E2E double submit test description');

    const submitBtn = page.locator('button[type="submit"]');
    await expect(submitBtn).toBeEnabled();

    // Click submit and verify button becomes disabled during in-flight submission to prevent double submits
    const clickPromise = submitBtn.click();
    await expect(submitBtn).toBeDisabled();
    await clickPromise;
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
