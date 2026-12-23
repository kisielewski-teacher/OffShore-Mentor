// Film demonstracyjny zrzuty/demo.mp4 (bez dźwięku, z podpisami).
// Najpierw uruchom aplikację:  streamlit run streamlit_app.py --server.headless true --server.port 8599
// Potem:  NODE_PATH=<katalog>/node_modules node testy/wideo.js
// Wymaga Edge, playwright-core i programu ffmpeg w PATH.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright-core');

const URL = process.env.APP_URL || 'http://localhost:8599';
const OUT = path.join(__dirname, '..', 'zrzuty', 'demo.mp4');
const SIZE = { width: 1280, height: 720 };

const errors = [];

async function idle(page, extra = 1500) {
  await page.waitForTimeout(800);
  await page.locator('[data-testid="stStatusWidget"]').waitFor({ state: 'hidden', timeout: 180000 });
  await page.waitForTimeout(extra);
}

async function caption(page, text) {
  await page.evaluate((t) => {
    let box = document.getElementById('demo-caption');
    if (!box) {
      box = document.createElement('div');
      box.id = 'demo-caption';
      box.style.cssText = 'position:fixed;left:50%;top:8px;transform:translateX(-50%);z-index:999999;'
        + 'background:#0F2A3D;color:#fff;font:600 20px/1.4 sans-serif;padding:8px 22px;border-radius:12px;'
        + 'width:max-content;max-width:1150px;text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.25);pointer-events:none';
      document.body.appendChild(box);
    }
    box.textContent = t;
  }, text);
}

// Płynne przewinięcie tak, żeby element znalazł się u góry ekranu.
async function scrollTo(page, locator, offset = 80) {
  await locator.first().evaluate((el, off) => {
    const main = document.querySelector('[data-testid="stMain"]');
    main.scrollTo({ top: main.scrollTop + el.getBoundingClientRect().top - off, behavior: 'smooth' });
  }, offset);
  await page.waitForTimeout(1200);
}

const heading = (page, name) => page.getByRole('heading', { name });

async function scenario(page) {
  await caption(page, 'Offshore Mentor: planowanie serwisu morskich farm wiatrowych na Bałtyku');
  await page.waitForTimeout(4500);

  await caption(page, 'Prawdziwa pogoda: fala i wiatr ze stycznia 2024');
  await page.getByTestId('stSelectbox').filter({ hasText: 'Pogoda' }).getByRole('combobox').click();
  await page.keyboard.type('Rzeczywista: Styczeń 2024');
  await page.getByRole('option', { name: 'Rzeczywista: Styczeń 2024' }).click();
  await idle(page);
  await page.getByRole('button', { name: 'Start symulacji' }).click();
  await page.getByText('Strata energii [PLN]').first().waitFor({ timeout: 60000 });
  await idle(page, 2500);

  await scrollTo(page, heading(page, /Kluczowe wskaźniki/));
  await caption(page, 'Plan 40 napraw: koszt statków i wartość energii, której nie wyprodukowały turbiny');
  await page.waitForTimeout(5500);

  await scrollTo(page, heading(page, /Pogoda i okna/));
  await caption(page, 'Statek wypływa tylko w oknach pogodowych: zielone pasy');
  await page.waitForTimeout(5500);

  await scrollTo(page, heading(page, /Mapa turbin/), 70);
  await caption(page, 'Farma wiatrowa i port bazowy w Ustce');
  await page.waitForTimeout(4500);

  await page.getByRole('button', { name: /Start animacji/ }).click();
  await page.waitForTimeout(1500);
  await scrollTo(page, heading(page, /Animacja ruchu/), 70);
  await caption(page, 'Rejs statku serwisowego z portu do turbiny i z powrotem');
  await page.waitForTimeout(9000);
  await page.getByRole('button', { name: /Stop animacji/ }).click();
  await idle(page);

  await scrollTo(page, heading(page, /Harmonogram napraw/));
  await caption(page, 'Harmonogram: trzy statki, limity czasu pracy i odpoczynku załóg');
  await page.waitForTimeout(5000);

  await scrollTo(page, heading(page, /Porównanie z rozwiązaniem/));
  await caption(page, 'Czy da się lepiej? Porównanie z solverem optymalizacyjnym');
  await page.getByRole('button', { name: /rozwiązaniem optymalnym/ }).click();
  await page.getByText('Koszt + strata (optymalny)').waitFor({ timeout: 120000 });
  await idle(page);
  await scrollTo(page, heading(page, /Porównanie z rozwiązaniem/));
  await page.waitForTimeout(5500);

  await caption(page, 'Symulacja wielodniowa: czy flota nadąża za nowymi usterkami?');
  await page.getByRole('tab', { name: 'Symulacja wielodniowa' }).click();
  await idle(page, 500);
  await page.getByRole('button', { name: 'Uruchom symulację wielodniową' }).click();
  await page.getByText('Backlog w czasie').waitFor({ timeout: 120000 });
  await idle(page, 2500);
  await scrollTo(page, heading(page, /Backlog w czasie/));
  await caption(page, 'Symulacja wielodniowa: czy flota nadąża za nowymi usterkami?');
  await page.waitForTimeout(6000);

  await page.getByRole('tab', { name: /Mentor/ }).click();
  await idle(page);
  await scrollTo(page, heading(page, /Dlaczego niektóre naprawy/));
  await caption(page, 'Mentor wyjaśnia, dlaczego części napraw nie udało się zaplanować');
  await page.waitForTimeout(6000);
  await scrollTo(page, heading(page, /Najpierw zgadnij/));
  await caption(page, 'Uczeń najpierw zgaduje skutek zmiany, potem sprawdza go w symulacji');
  await page.waitForTimeout(2000);
  await page.getByRole('button', { name: 'Sprawdź moją odpowiedź' }).click();
  await idle(page);
  await scrollTo(page, heading(page, /Najpierw zgadnij/));
  await page.waitForTimeout(6000);

  await caption(page, 'Offshore Mentor: naucz się planować zieloną energię');
  await page.waitForTimeout(4000);
}

(async () => {
  const frames = fs.mkdtempSync(path.join(os.tmpdir(), 'offshore-demo-'));
  const browser = await chromium.launch({ channel: 'msedge', headless: false });
  const page = await browser.newPage({ viewport: SIZE });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(URL);
  await page.getByRole('button', { name: 'Start symulacji' }).waitFor({ timeout: 60000 });
  await idle(page, 2500);

  // Edge wysyła klatkę tylko po zmianie obrazu, więc czas każdej bierzemy z jej znacznika.
  const shots = [];
  const cdp = await page.context().newCDPSession(page);
  cdp.on('Page.screencastFrame', async ({ data, metadata, sessionId }) => {
    const file = path.join(frames, `${String(shots.length).padStart(6, '0')}.jpg`);
    shots.push({ file, time: metadata.timestamp });
    fs.writeFileSync(file, Buffer.from(data, 'base64'));
    await cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 85, maxWidth: SIZE.width, maxHeight: SIZE.height });
  await scenario(page);
  const end = Date.now() / 1000;
  await cdp.send('Page.stopScreencast');
  await browser.close();

  const list = shots.map((s, i) => {
    const duration = Math.max((i + 1 < shots.length ? shots[i + 1].time : end) - s.time, 0.02);
    return `file '${s.file.replace(/\\/g, '/')}'\nduration ${duration.toFixed(3)}`;
  });
  list.push(`file '${shots[shots.length - 1].file.replace(/\\/g, '/')}'`);
  const listFile = path.join(frames, 'klatki.txt');
  fs.writeFileSync(listFile, list.join('\n'));
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', listFile,
    '-vf', 'fps=25,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p',
    '-c:v', 'libx264', '-crf', '26', '-movflags', '+faststart', OUT]);
  fs.rmSync(frames, { recursive: true, force: true });
  console.log(`${OUT}: ${shots.length} klatek, ${(fs.statSync(OUT).size / 1e6).toFixed(1)} MB`);
  console.log('błędy JavaScript:', errors.length ? errors : 'brak');
})();
