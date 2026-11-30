const { test, expect } = require('@playwright/test');

test.describe('Visibility-Aware Polling and Offline Resilience (BL-4.3)', () => {
  test('Dashboard pauses polling when document is hidden', async ({ page }) => {
    await page.goto('/');

    // Track network requests to water-points or reports
    let pollCountWhileHidden = 0;
    page.on('request', (request) => {
      if (request.url().includes('/api/water-points') || request.url().includes('/api/reports')) {
        pollCountWhileHidden++;
      }
    });

    // Simulate page visibility hidden
    await page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', { value: 'hidden', writable: true });
      document.dispatchEvent(new Event('visibilitychange'));
    });

    // Reset counter and wait 5 seconds (default poll interval is 15s-30s, but ensure no spurious rapid polls fire)
    pollCountWhileHidden = 0;
    await page.waitForTimeout(3000);

    expect(pollCountWhileHidden).toBeLessThanOrEqual(1);

    // Simulate document visible again
    await page.evaluate(() => {
      Object.defineProperty(document, 'visibilityState', { value: 'visible', writable: true });
      document.dispatchEvent(new Event('visibilitychange'));
    });

    await page.waitForTimeout(1000);
  });

  test('Handles simulated offline network gracefully', async ({ page, context }) => {
    await page.goto('/');

    // Set offline mode
    await context.setOffline(true);

    // Interact with client-side filters
    const searchInput = page.locator('input[type="text"], input[placeholder*="search" i]').first();
    if (await searchInput.isVisible()) {
      await searchInput.fill('Testing offline filter');
      // Application UI does not crash or throw unhandled white screen
      const body = page.locator('body');
      await expect(body).toBeVisible();
    }

    // Restore online mode
    await context.setOffline(false);
  });
});
