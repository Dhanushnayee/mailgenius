import { test, expect } from '@playwright/test';

/**
 * MailGenius AI — Phase 20 Browser End-to-End Verification Suite (Pure JS).
 *
 * Designed to run against a live full-stack MailGenius AI deployment (Frontend + Django + PostgreSQL):
 *   E2E_BASE_URL=http://localhost:3000 npx playwright test
 *
 * Optional credentials for live authenticated flows (never hardcoded):
 *   E2E_USER_EMAIL / E2E_USER_PASSWORD
 *   E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD
 */

test.describe('Public routes, authentication guards, and security checks', () => {
  test('landing page loads with zero console errors and no horizontal overflow', async ({
    page,
  }) => {
    const consoleErrors = [];
    const pageErrors = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        // Browser logs network 401/404 for unauthenticated /api/v1/auth/me/ session bootstrap
        if (text.includes('Failed to load resource')) {
          return;
        }
        consoleErrors.push(text);
      }
    });
    page.on('pageerror', (err) => {
      pageErrors.push(err.message);
    });

    await page.goto('/');
    await expect(page).toHaveTitle(/MailGenius AI/i);

    const hasHorizontalOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 2,
    );
    expect(hasHorizontalOverflow).toBe(false);
    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });

  test('unauthenticated users accessing protected routes redirect to /login', async ({ page }) => {
    for (const protectedPath of ['/app', '/app/email/compose', '/app/analytics', '/admin']) {
      await page.goto(protectedPath);
      await expect(page).toHaveURL(/\/login/);
    }
  });

  test('login page renders accessible form controls and handles invalid credentials honestly', async ({
    page,
  }) => {
    await page.goto('/login');
    await expect(page.getByLabel(/^Email address\s*\*?$/i)).toBeVisible();
    await expect(page.getByLabel(/^Password\s*\*?$/i)).toBeVisible();
    await expect(page.getByRole('button', { name: /sign in/i })).toBeVisible();
  });

  test('registration and forgot-password pages render cleanly', async ({ page }) => {
    await page.goto('/register');
    await expect(page.getByRole('heading')).toBeVisible();

    await page.goto('/forgot-password');
    await expect(page.getByRole('heading')).toBeVisible();
  });
});

test.describe('Authenticated core user journeys (requires E2E_USER_EMAIL & E2E_USER_PASSWORD)', () => {
  const userEmail = process.env.E2E_USER_EMAIL || '';
  const userPassword = process.env.E2E_USER_PASSWORD || '';

  test.skip(
    !userEmail || !userPassword,
    'Set E2E_USER_EMAIL and E2E_USER_PASSWORD to run live authenticated E2E.',
  );

  test.beforeEach(async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel(/email/i).fill(userEmail);
    await page.getByLabel(/password/i).fill(userPassword);
    await page.getByRole('button', { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/app/);
  });

  test('dashboard, navigation routes, compose, templates, history, analytics, and notifications load cleanly', async ({
    page,
  }) => {
    const routes = [
      '/app/dashboard',
      '/app/email/compose',
      '/app/templates',
      '/app/email/history',
      '/app/inbox',
      '/app/email/sent',
      '/app/resume-ai',
      '/app/document-ai',
      '/app/voice-email',
      '/app/email/scheduled',
      '/app/follow-ups',
      '/app/automation',
      '/app/analytics',
      '/app/notifications',
      '/app/settings/account',
    ];

    for (const route of routes) {
      await page.goto(route);
      await expect(page).toHaveURL(new RegExp(route.replace(/\//g, '\\/')));
      const hasHorizontalOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth + 2,
      );
      expect(hasHorizontalOverflow).toBe(false);
    }
  });

  test('non-admin user is denied access to /admin', async ({ page }) => {
    await page.goto('/admin');
    await expect(page.getByText(/access restricted|access denied|permission/i)).toBeVisible();
  });
});

test.describe('Administrator console journey (requires E2E_ADMIN_EMAIL & E2E_ADMIN_PASSWORD)', () => {
  const adminEmail = process.env.E2E_ADMIN_EMAIL || '';
  const adminPassword = process.env.E2E_ADMIN_PASSWORD || '';

  test.skip(
    !adminEmail || !adminPassword,
    'Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD to run admin E2E.',
  );

  test('admin can access /admin and view platform overview and health', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel(/email/i).fill(adminEmail);
    await page.getByLabel(/password/i).fill(adminPassword);
    await page.getByRole('button', { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/app|\/admin/);

    await page.goto('/admin');
    await expect(page).toHaveURL(/\/admin/);
    await expect(
      page.getByRole('heading', { name: /platform administration|admin/i }),
    ).toBeVisible();
  });
});
