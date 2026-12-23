// Zakładka „Mentor”: telefon i komputer, kontrast i reguły WCAG (axe-core),
// przewijanie w poziomie, cele dotykowe, błędy JavaScript.
// Uruchamianie jak w testy/zrzuty.js; potrzebne też axe-core w NODE_PATH.
const path = require('path');
const { chromium } = require('playwright-core');

const URL = process.env.APP_URL || 'http://localhost:8599';
const SHOTS = process.env.SHOTS_DIR;

async function idle(page, extra = 1500) {
  await page.waitForTimeout(800);
  await page.locator('[data-testid="stStatusWidget"]').waitFor({ state: 'hidden', timeout: 180000 });
  await page.waitForTimeout(extra);
}

(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  let failed = 0;
  for (const [width, height] of [[320, 700], [390, 844], [1440, 900]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(URL);
    await page.getByRole('button', { name: 'Start symulacji' }).click({ timeout: 60000 });
    await idle(page, 3000);
    await page.getByRole('tab', { name: /Mentor/ }).click();
    await idle(page);
    await page.getByRole('button', { name: 'Sprawdź moją odpowiedź' }).click();
    await idle(page);
    await page.getByRole('button', { name: 'Sprawdź flotę' }).click();
    await idle(page);
    await page.getByRole('button', { name: 'Sprawdź quiz' }).click();
    await idle(page);

    await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') });
    const violations = await page.evaluate(async () => {
      const res = await window.axe.run(document.querySelector('[role="tabpanel"]:not([hidden])'), {
        runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa'],
      });
      return res.violations.map((v) => `${v.id} (${v.nodes.length}): ${v.nodes.slice(0, 2).map((n) => n.target).join(' ; ')}`);
    });
    const layout = await page.evaluate(() => {
      const main = document.querySelector('[data-testid="stMain"]');
      const panel = document.querySelector('[role="tabpanel"]:not([hidden])');
      const small = [...panel.querySelectorAll('button, [role="radiogroup"] label, input[type="number"], [data-testid="stSelectbox"] button')]
        .map((e) => [e.getBoundingClientRect(), (e.textContent || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 30)])
        // pasek narzędzi tabeli (pojawia się po najechaniu) pochodzi ze Streamlita
        .filter(([, t]) => !/^(Show\/hide columns|Download as CSV|Search|Fullscreen)$/.test(t))
        .filter(([r]) => r.width && (r.height < 43.5 || r.width < 43.5))
        .map(([r, t]) => `${t} ${Math.round(r.width)}x${Math.round(r.height)}`);
      return { overflow: main.scrollWidth - main.clientWidth, small: [...new Set(small)] };
    });
    console.log(`--- ${width}px`);
    console.log('  axe:', violations.length ? violations : 'ok');
    console.log('  przewijanie w poziomie:', layout.overflow > 0 ? layout.overflow : 'brak');
    console.log('  cele < 44px:', layout.small.length ? layout.small : 'brak');
    const lang = await page.evaluate(() => document.documentElement.lang);
    const links = await page.getByRole('tabpanel').getByRole('link', { name: 'Link to heading' }).count();
    console.log('  język strony:', lang, '| angielskie odnośniki przy nagłówkach:', links);
    failed += (lang !== 'pl') + links;
    console.log('  błędy JS:', errors.length ? errors : 'brak');
    failed += violations.length + (layout.overflow > 0) + layout.small.length + errors.length;
    if (SHOTS) {
      for (const [name, text] of [['zadania', '4. Zadania z celem'], ['quiz', '5. Quiz']]) {
        await page.getByText(text).first().evaluate((e) => e.scrollIntoView());
        await page.waitForTimeout(500);
        await page.screenshot({ path: path.join(SHOTS, `${name}-${width}.png`) });
      }
    }
    await page.close();
  }
  await browser.close();
  process.exitCode = failed ? 1 : 0;
})();
