// Thử 5 thẻ "Tình trạng dữ liệu" bấm được (09/11): bấm từng thẻ ở Tổng quan → kiểm mục + tab đang mở.
// node tests/thu_the_nguon.js <thư mục ảnh> [http://localhost:8502]
const puppeteer = require('puppeteer-core');
const out = process.argv[2];
const base = process.argv[3] || 'http://localhost:8502';
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function waitIdle(page) {
  await sleep(800);
  for (let i = 0; i < 80; i++) {
    const running = await page.$('[data-testid="stStatusWidget"] [data-testid="stStatusWidgetRunningIcon"]');
    if (!running) break;
    await sleep(500);
  }
  await sleep(1500);
}

async function gotoNav(page, name) {
  const labels = await page.$$('[data-testid="stSidebar"] label');
  for (const l of labels) if ((await l.evaluate(x => x.innerText.trim())) === name) { await l.evaluate(x => x.click()); break; }
  await waitIdle(page);
}

const state = page => page.evaluate(() => ({
  nav: document.querySelector('.st-key-nav input:checked')?.closest('label')?.innerText.trim(),
  tab: [...document.querySelectorAll('[data-testid="stTab"][aria-selected="true"]')].map(t => t.innerText.trim()),
  y: Math.round((document.querySelector('[data-testid="stMain"]') || document.scrollingElement).scrollTop || window.scrollY),
  neo: (() => { const e = document.getElementById('neo-lich-su-quet'); return e ? Math.round(e.getBoundingClientRect().top) : null; })(),
  err: [...document.querySelectorAll('[data-testid="stException"]')].map(e => e.innerText.slice(0, 200)),
}));

(async () => {
  const browser = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new' });
  const page = await browser.newPage();
  const jsErr = [];
  page.on('pageerror', e => jsErr.push(e.message));
  await page.setViewport({ width: 1440, height: 1000 });
  await page.goto(base, { waitUntil: 'networkidle2', timeout: 90000 });
  await page.waitForSelector('[data-testid="stSidebar"] label', { timeout: 90000 });
  await waitIdle(page);
  const cases = [['quet', 'ov'], ['gsc', 'ov'], ['ga4', 'ov'], ['psi', 'ov'], ['index', 'ov'], ['quet', 'scan'], ['ga4', 'ov'], ['index', 'ov']];
  for (const [ma, k] of cases) {
    await gotoNav(page, k === 'ov' ? '🏠 Tổng quan' : '🔍 Quét & lịch sử');
    const card = await page.$(k === "ov" ? `.st-key-ngd-${k}-${ma}` : `.st-key-ngd-${k}-${ma}`);
    if (!card) { console.log(ma, k, 'KHÔNG THẤY THẺ'); continue; }
    await card.evaluate(e => e.scrollIntoView({ block: 'center' }));
    await sleep(300);
    if (ma === 'gsc' && k === 'ov') {
      await card.hover(); await sleep(400);
      await card.screenshot({ path: `${out}/the-hover.png` });
      const cur = await page.evaluate(e => { const r = e.getBoundingClientRect(); const el = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return getComputedStyle(el).cursor; }, card);
      console.log('con trỏ khi rê:', cur);
    }
    const bb = await card.boundingBox();
    await page.mouse.click(bb.x + bb.width / 2, bb.y + bb.height / 2);   // bấm giữa thẻ (chuột thật)
    await waitIdle(page);
    await sleep(1500);
    const s = await state(page);
    console.log(`${k}/${ma} →`, JSON.stringify(s));
    await page.screenshot({ path: `${out}/sau-${k}-${ma}.png` });
  }
  // bấm tab khác 2 lần liên tiếp sau khi được chuyển tới (không bị nuốt lần bấm)
  const tabs = await page.$$('[data-testid="stTab"]');
  for (const name of ['Trang & từ khoá', 'Chuyên sâu', 'GA4']) {
    const t = (await page.$$('[data-testid="stTab"]'));
    for (const x of t) if ((await x.evaluate(e => e.innerText.trim())) === name) { await x.click(); break; }
    await waitIdle(page);
    console.log('bấm tab', name, '→', (await state(page)).tab);
  }
  console.log('Lỗi JS:', jsErr.length ? jsErr : 'không');
  await page.screenshot({ path: `${out}/the-tong-quan.png` });
  await browser.close();
})();
