// Zrzuty ekranu do katalogu zrzuty/ (Edge bez okna).
// Najpierw uruchom aplikację:  streamlit run streamlit_app.py --server.headless true --server.port 8599
// Potem (playwright-core poza projektem, np. w katalogu tymczasowym):
//   NODE_PATH=<katalog>/node_modules node testy/zrzuty.js
// Zrzut 10 wymaga działającej Ollamy z modelem czatu; bez niej: POMIN_AI=1.
const path = require('path');
const { chromium } = require('playwright-core');

const URL = process.env.APP_URL || 'http://localhost:8599';
const DIR = path.join(__dirname, '..', 'zrzuty');
const DESKTOP = { viewport: { width: 1440, height: 2300 } };
const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 };

const errors = [];

async function open(browser, options = DESKTOP) {
  const page = await browser.newPage(options);
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(URL);
  await page.getByRole('button', { name: 'Start symulacji' }).waitFor({ timeout: 60000 });
  await idle(page);
  return page;
}

// Streamlit pokazuje widget statusu, dopóki przelicza skrypt; potem dorysowuje wykresy i mapę.
async function idle(page, extra = 2500) {
  await page.waitForTimeout(800);
  await page.locator('[data-testid="stStatusWidget"]').waitFor({ state: 'hidden', timeout: 180000 });
  await page.waitForTimeout(extra);
}

async function weather(page, label) {
  await page.getByTestId('stSelectbox').filter({ hasText: 'Pogoda' }).locator('[data-baseweb="select"]').click();
  // lista trzech lat jest wirtualizowana, więc najpierw zawężamy ją wpisaniem nazwy
  await page.keyboard.type(label);
  await page.getByRole('option', { name: label }).click();
  await idle(page);
}

async function start(page) {
  await page.getByRole('button', { name: 'Start symulacji' }).click();
  await page.getByText('Strata energii [PLN]').first().waitFor({ timeout: 60000 });
  await idle(page, 6000);
}

async function tab(page, name) {
  await page.getByRole('tab', { name }).click();
  await idle(page);
}

async function shot(page, name) {
  await page.evaluate(() => document.querySelector('[data-testid="stMain"]')?.scrollTo(0, 0));
  await page.screenshot({ path: path.join(DIR, name + '.png') });
  const over = await page.evaluate(() => {
    const m = document.querySelector('[data-testid="stMain"]') || document.documentElement;
    return m.scrollWidth - m.clientWidth;
  });
  console.log(name, over > 0 ? `PRZEWIJANIE W POZIOMIE ${over}px` : 'ok');
}

(async () => {
  const browser = await chromium.launch({
    channel: 'msedge',
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  });

  let page = await open(browser);
  await shot(page, '01-start');
  await start(page);
  await shot(page, '02-symulacja-jednorazowa');

  await page.getByRole('button', { name: /rozwiązaniem optymalnym/ }).click();
  const optimal = page.getByText('Koszt + strata (optymalny)');
  await optimal.waitFor({ timeout: 120000 });
  await idle(page);
  await optimal.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(DIR, '03-porownanie-z-solverem.png') });
  console.log('03-porownanie-z-solverem ok');

  await tab(page, /Mentor/);
  await shot(page, '04-mentor');
  await page.getByRole('button', { name: 'Sprawdź moją odpowiedź' }).click();
  await idle(page);
  await shot(page, '05-mentor-eksperyment');
  await tab(page, 'Symulacja wielodniowa');
  await page.getByRole('button', { name: 'Uruchom symulację wielodniową' }).click();
  await page.getByText('Backlog w czasie').waitFor({ timeout: 120000 });
  await idle(page, 4000);
  await shot(page, '06-symulacja-wielodniowa');
  await page.close();

  page = await open(browser, PHONE);
  await start(page);
  await page.getByText('Strata energii [PLN]').first().scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(DIR, '07-telefon.png') });
  console.log('07-telefon ok');
  await page.close();

  for (const [month, name] of [['Styczeń', '08-pogoda-rzeczywista-styczen'], ['Lipiec', '09-pogoda-rzeczywista-lipiec']]) {
    page = await open(browser);
    await weather(page, `Rzeczywista: ${month} 2024`);
    await start(page);
    await shot(page, name);
    if (month === 'Styczeń' && !process.env.POMIN_AI) {
      await tab(page, /Mentor/);
      await page.getByLabel('Twoje pytanie').fill('Dlaczego tyle napraw się nie udało i co mogę zmienić?');
      await page.getByLabel('Twoje pytanie').press('Enter');
      await idle(page);
      await page.getByRole('button', { name: 'Zapytaj mentora AI' }).click();
      await idle(page, 4000); // lokalny model odpowiada nawet minutę
      await shot(page, '10-mentor-ai-pogoda-rzeczywista');
    }
    await page.close();
  }

  await browser.close();
  console.log('błędy JavaScript:', errors.length ? errors : 'brak');
})();
