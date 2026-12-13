import { expect, test } from "@playwright/test";

test("sharakussonne Lite loads, searches a position and plays on", async ({ page }) => {
  await page.goto("/web/index.html");
  const result = await page.evaluate(() => window.demo);
  expect(result.name).toBe("sharakussonne Lite 1.0");
  const visits = result.analysis.candidates.map((c) => c.visits);
  expect(visits.reduce((a, b) => a + b, 0)).toBe(64);
  expect(visits[0]).toBe(Math.max(...visits));
  expect(result.legal).toContain(result.analysis.candidates[0].move);
  expect(result.analysis.candidates.length).toBe(result.legal.length);
  // the same position with the Python package on a CPU: GOLDEN (other arithmetic, so not to the last digit)
  expect(Math.abs(result.analysis.winrate - GOLDEN_WINRATE)).toBeLessThan(0.02);
  expect(result.played).toBe(6);
  await expect(page.locator("#moves tbody tr")).toHaveCount(5);
});

const GOLDEN_WINRATE = 0.5196;
