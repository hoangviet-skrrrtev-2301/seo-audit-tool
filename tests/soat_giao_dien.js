// Soát giao diện: mọi mục ở thanh bên × mọi tab, chụp TRỌN trang (không chỉ màn hình đầu),
// tự tìm chữ bị cắt (… / tràn ngang), lỗi Python trong trang, lỗi JS.
// node tests/soat_giao_dien.js <thư mục ra> [http://localhost:8502] [rộng=1440]
const puppeteer = require('puppeteer-core');
const out = process.argv[2];
const base = process.argv[3] || 'http://localhost:8502';
const width = +(process.argv[4] || 1440);
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function waitIdle(page) {
  // chờ Streamlit chạy xong (không còn biểu tượng "Running")
  for (let i = 0; i < 60; i++) {
    const running = await page.$('[data-testid="stStatusWidget"] [data-testid="stStatusWidgetRunningIcon"]');
    if (!running) break;
    await sleep(500);
  }
  await sleep(1500);
}

async function problems(page) {
  return page.evaluate(() => {
    const found = [];
    const main = document.querySelector('[data-testid="stMain"]') || document.body;
    const mw = main.getBoundingClientRect().right;
    const sel = 'p, span, label, h1, h2, h3, h4, li, button, [data-testid="stMetricValue"], [data-testid="stMetricLabel"], ' +
                '[data-testid="stTab"], [data-baseweb="select"] div, code, summary';
    for (const el of document.querySelectorAll(sel)) {
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const cs = getComputedStyle(el);
      const t = (el.innerText || '').trim().slice(0, 80);
      if (!t) continue;
      if (el.scrollWidth > el.clientWidth + 2 && (cs.textOverflow === 'ellipsis' || cs.overflow === 'hidden' || cs.overflowX === 'hidden'))
        found.push('CẮT CHỮ: ' + t);
      if (r.right > Math.max(mw, window.innerWidth) + 4) found.push('TRÀN NGANG: ' + t);
    }
    if (document.documentElement.scrollWidth > window.innerWidth + 2) found.push('TRANG CUỘN NGANG');
    // thanh tab bị cuộn (tab cuối bị khuất)
    for (const tl of document.querySelectorAll('[role="tablist"]'))
      if (tl.scrollWidth > tl.clientWidth + 2) found.push('THANH TAB BỊ KHUẤT: ' + tl.innerText.replace(/\n/g, ' | ').slice(0, 120));
    for (const e of document.querySelectorAll('[data-testid="stException"]')) found.push('LỖI PYTHON: ' + e.innerText.slice(0, 200));
    return [...new Set(found)];
  });
}

async function shoot(page, name) {
  // nới khung nhìn bằng chiều cao nội dung → ảnh chụp trọn trang
  const h = await page.evaluate(() => {
    const m = document.querySelector('[data-testid="stMain"]');
    const blk = document.querySelector('[data-testid="stMainBlockContainer"]') || m;
    return Math.ceil(Math.max(blk ? blk.scrollHeight + 120 : 0, document.body.scrollHeight, 900));
  });
  await page.setViewport({ width, height: Math.min(h, 16000) });
  await sleep(1200);
  await page.screenshot({ path: `${out}/${name}.png` });
  const p = await problems(page);
  await page.setViewport({ width, height: 1000 });
  return p;
}

(async () => {
  const browser = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new' });
  const page = await browser.newPage();
  const jsErr = [];
  page.on('pageerror', e => jsErr.push(e.message));
  await page.setViewport({ width, height: 1000 });
  await page.goto(base, { waitUntil: 'networkidle2', timeout: 90000 });
  await page.waitForSelector('[data-testid="stSidebar"] label', { timeout: 90000 });
  await waitIdle(page);
  const sections = await page.$$eval('[data-testid="stSidebar"] [role="radiogroup"]:nth-of-type(1) label, [data-testid="stSidebar"] label',
    ls => ls.map(l => l.innerText.trim()).filter(t => /Tổng quan|Báo cáo|Website|Quét & lịch sử|Vấn đề|Danh sách URL|Kết quả chi tiết|VI ↔ EN|Liên kết nội bộ|So sánh 2 lần|Tốc độ|Hồ sơ trang|Kiểm tra URL|Search Console|Từ khoá|Theo dõi URL|Cài đặt/.test(t)));
  let n = 0;
  for (const sec of [...new Set(sections)]) {
    const labels = await page.$$('[data-testid="stSidebar"] label');
    for (const l of labels) if ((await l.evaluate(x => x.innerText.trim())) === sec) { await l.evaluate(x => x.click()); break; }
    await waitIdle(page);
    // mở mọi expander
    for (const s of await page.$$('[data-testid="stExpander"] summary')) {
      const open = await s.evaluate(x => x.parentElement.open);
      if (!open) await s.evaluate(x => x.click());
    }
    await sleep(800);
    const tabs = await page.$$('[data-testid="stTab"]');
    const tabNames = await Promise.all(tabs.map(t => t.evaluate(x => x.innerText.trim())));
    const slug = sec.replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-|-$/g, '');
    if (!tabs.length) {
      const p = await shoot(page, `${++n}-${slug}`);
      console.log(`■ ${sec}: ${p.length ? '\n    ' + p.join('\n    ') : 'không phát hiện vấn đề'}`);
      continue;
    }
    for (let i = 0; i < tabNames.length; i++) {
      const curTabs = await page.$$('[data-testid="stTab"]');
      let t = null;
      for (const ct of curTabs) {
        if ((await ct.evaluate(x => x.innerText.trim())) === tabNames[i]) { t = ct; break; }
      }
      if (!t) t = curTabs[i];
      if (!t) continue;
      await t.evaluate(x => x.scrollIntoView({ inline: 'center', block: 'center' })); await t.click();
      await waitIdle(page);
      const p = await shoot(page, `${++n}-${slug}--${tabNames[i].replace(/[^\p{L}\p{N}]+/gu, '-')}`);
      console.log(`■ ${sec} › ${tabNames[i]}: ${p.length ? '\n    ' + p.join('\n    ') : 'không phát hiện vấn đề'}`);
    }
  }
  console.log('Lỗi JS:', jsErr.length ? jsErr : 'không');
  await browser.close();
})();
