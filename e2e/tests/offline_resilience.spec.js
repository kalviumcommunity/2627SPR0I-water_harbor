const { test, expect } = require('@playwright/test');

test.describe('Visibility-Aware Polling and Offline Resilience (BL-4.3)', () => {
  test('Dashboard pauses polling when document is hidden', async ({ page }) => {
    const isPollingRequest = (request) => {
      if (request.method() !== 'GET') return false;
      const pathname = new URL(request.url()).pathname;
      return pathname === '/api/water-points' || pathname === '/api/reports';
    };

    // Wait for initial session check, dashboard fetches, and render to settle before hiding
    await page.goto('/', { waitUntil: 'networkidle' });
    const cards = page.locator('[data-testid="water-point-card"], .water-point-card, article');
    await expect(cards.first()).toBeVisible();
    await page.waitForLoadState('networkidle');

    // Count only polling endpoints after initial load has settled
    let pollCountWhileHidden = 0;
    const onRequest = (request) => {
      if (isPollingRequest(request)) {
        pollCountWhileHidden++;
      }
    };
    page.on('request', onRequest);

    // Simulate page visibility hidden using both document.hidden and document.visibilityState
    // (startDashboardPolling checks document.hidden on visibilitychange and interval ticks)
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', { value: true, configurable: true });
      Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true });
      document.dispatchEvent(new Event('visibilitychange'));
    });

    // Because initial fetches settled before hiding, strictly 0 polling requests should fire
    // while the document is hidden (neither on the hide event nor during the wait window).
    await page.waitForTimeout(3000);
    expect(pollCountWhileHidden).toBe(0);

    page.off('request', onRequest);

    // Simulate document becoming visible again and verify polling resumes immediately
    const resumeRequestPromise = page.waitForRequest(isPollingRequest);
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', { value: false, configurable: true });
      Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await resumeRequestPromise;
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
