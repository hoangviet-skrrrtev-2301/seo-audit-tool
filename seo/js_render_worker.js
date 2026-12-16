// Worker đọc HTML sau khi chạy JavaScript (dùng cho web React / Vue / Angular SPA).
// Giao tiếp 1-dòng-JSON qua stdin -> stdout, tái sử dụng 1 trình duyệt Chrome duy nhất cho cả phiên quét.
const readline = require("readline");
const puppeteer = require("puppeteer-core");

const chromePath = process.env.CHROME_PATH || "";
const ignoreHttpsErrors = process.env.IGNORE_HTTPS_ERRORS === "1";

let browser = null;

async function ensureBrowser() {
  if (browser && browser.connected) return browser;
  const args = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-networking",
    "--mute-audio",
  ];
  browser = await puppeteer.launch({
    executablePath: chromePath,
    headless: "new",
    ignoreHTTPSErrors: ignoreHttpsErrors,
    args,
  });
  return browser;
}

async function renderUrl(req) {
  const url = String(req.url || "");
  const timeoutMs = Math.max(5000, Math.min(120000, Number(req.timeout_ms) || 20000));
  const waitMs = Math.max(0, Math.min(15000, Number(req.wait_ms ?? 1500)));
  const userAgent = req.user_agent ? String(req.user_agent) : "";

  const b = await ensureBrowser();
  const page = await b.newPage();
  try {
    await page.setViewport({ width: 1366, height: 900 });
    if (userAgent) await page.setUserAgent(userAgent);
    await page.setExtraHTTPHeaders({ "Accept-Language": "vi,en;q=0.8" });

    // Chặn tải ảnh, font, video để tiết kiệm băng thông & tăng tốc 3x (vẫn giữ HTML/JS/CSS/XHR/fetch)
    await page.setRequestInterception(true);
    page.on("request", (r) => {
      const rt = r.resourceType();
      if (rt === "image" || rt === "media" || rt === "font") {
        r.abort().catch(() => {});
      } else {
        r.continue().catch(() => {});
      }
    });

    try {
      await page.goto(url, { waitUntil: "networkidle2", timeout: timeoutMs });
    } catch (e) {
      // Nếu trang có polling/websocket liên tục làm quá hạn networkidle2 nhưng DOM đã tải → vẫn lấy HTML hiện có
      const msg = String((e && e.message) || e);
      if (!/timeout/i.test(msg)) throw e;
    }

    if (waitMs > 0) {
      await new Promise((r) => setTimeout(r, waitMs));
    }

    const html = await page.content();
    const finalUrl = page.url();
    return { ok: true, html, final_url: finalUrl };
  } finally {
    await page.close().catch(() => {});
  }
}

async function shutdown() {
  if (browser) {
    await browser.close().catch(() => {});
    browser = null;
  }
  process.exit(0);
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
let chain = Promise.resolve();

rl.on("line", (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  chain = chain.then(async () => {
    let req;
    try {
      req = JSON.parse(trimmed);
    } catch (e) {
      process.stdout.write(JSON.stringify({ ok: false, error: "JSON không hợp lệ" }) + "\n");
      return;
    }
    if (req.cmd === "quit") {
      await shutdown();
      return;
    }
    try {
      const res = await renderUrl(req);
      process.stdout.write(JSON.stringify(res) + "\n");
    } catch (e) {
      const msg = String((e && e.message) || e).slice(0, 300);
      process.stdout.write(JSON.stringify({ ok: false, error: msg }) + "\n");
    }
  });
});

rl.on("close", () => {
  chain.then(() => shutdown());
});
