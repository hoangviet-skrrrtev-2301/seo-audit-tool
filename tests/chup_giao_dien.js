// Chụp giao diện công cụ SEO (localhost:8501) – từng mục ở thanh bên + lỗi JS
const puppeteer = require('puppeteer-core');
// node tests/chup_giao_dien.js <thư mục ra> [http://localhost:8502]
const out = process.argv[2];
const base = process.argv[3] || 'http://localhost:8501';
const sections = ['Tổng quan', 'Kết quả quét', 'Kiểm tra URL', 'Thay đổi', 'Tốc độ', 'Search Console', 'Lịch sử', 'Cài đặt'];
(async () => {
  const browser = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new' });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.setViewport({ width: 1440, height: 1000 });
  await page.goto(base, { waitUntil: 'networkidle2', timeout: 60000 });
  await page.waitForSelector('[data-testid="stSidebar"]', { timeout: 60000 });
  await new Promise(r => setTimeout(r, 3000));
  for (const [i, name] of sections.entries()) {
    const labels = await page.$$('[data-testid="stSidebar"] label');
    for (const l of labels) {
      const t = await l.evaluate(n => n.innerText);
      if (t.includes(name)) { await l.evaluate(n => n.click()); break; }
    }
    await new Promise(r => setTimeout(r, 4000));
    const exc = await page.$$eval('[data-testid="stException"]', n => n.map(x => x.innerText.slice(0, 200)));
    console.log(name, '– lỗi trong trang:', exc.length ? exc : 'không');
    await page.screenshot({ path: `${out}/${i + 1}-${name.replace(/\s+/g, '-')}.png`, fullPage: true });
  }
  console.log('Lỗi JS:', errors.length ? errors : 'không');
  await browser.close();
})();
