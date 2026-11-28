import { chromium, expect } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

const [origin, actorId, tagId, tagName, tagSlug] = process.argv.slice(2);
const browser = await chromium.launch();
try {
  for (const width of [1280, 390]) {
    const page = await browser.newPage({viewport: {width, height: 900}});
    await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
    await page.goto(`${origin}/public/actors/`);
    const card = page.locator(`.results a.card[href="/public/actors/id/${actorId}/"]`);
    await expect(card).toHaveCount(1);
    await expect(card.locator('.mini-pill.tag')).toHaveText(tagName);
    await expect(page.locator('body')).not.toContainText('PRIVATE');
    const api = await page.request.get(`${origin}/api/public/actors/id/${actorId}/`);
    expect(api.status()).toBe(200);
    const actor = await api.json();
    expect(actor.tags).toEqual([{id: Number(tagId), name: tagName, slug: tagSlug}]);
    for (const field of ['note', 'internal_tags', 'tenant', 'assignments']) expect(actor).not.toHaveProperty(field);
    await page.locator('.carousel[aria-label="Tags"] a').filter({hasText: tagName}).click();
    await expect(page).toHaveURL(new RegExp(`tag=${tagSlug}`));
    await expect(card).toHaveCount(1);
    await card.click();
    await expect(page).toHaveURL(`${origin}/public/actors/id/${actorId}/`);
    await expect(page.locator('main .pill.tag')).toHaveText(tagName);
    await expect(page.locator('body')).not.toContainText('PRIVATE');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    if (process.env.CANONICAL_PUBLIC_BROWSER_EVIDENCE_DIR) {
      fs.mkdirSync(process.env.CANONICAL_PUBLIC_BROWSER_EVIDENCE_DIR, {recursive: true});
      await page.screenshot({path: path.join(process.env.CANONICAL_PUBLIC_BROWSER_EVIDENCE_DIR, `canonical-public-${width}.png`), fullPage: true});
    }
    await page.close();
  }
  process.stdout.write('CANONICAL_PUBLIC_BROWSER_PASS desktop=1280 mobile=390\n');
} finally {
  await browser.close();
}
