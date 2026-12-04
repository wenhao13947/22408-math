import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const repository = "wenhao13947/22408-math";
const ref = process.env.GITHUB_SHA ?? "master";
const base = `https://github.com/${repository}/blob/${ref}/`;
const output = "t24-rendered-pages";
fs.mkdirSync(output, { recursive: true });

const pages = [
  { name: "root-readme", file: "README.md", needsMath: false },
  { name: "method-readme", file: "做题方法/README.md", needsMath: false },
  { name: "quality-standard", file: "做题方法/00-总纲/00-资料编写与质量验收统一标准.md", needsMath: false },
  { name: "A05-report", file: "做题方法/01-高数/A05-二重积分/A05-模块交叉验收报告.md", needsMath: true },
  { name: "A05-J01", file: "做题方法/01-高数/A05-二重积分/J01-直角坐标计算.md", needsMath: true },
  { name: "A05-J03", file: "做题方法/01-高数/A05-二重积分/J03-极坐标计算.md", needsMath: true },
  { name: "A05-J04", file: "做题方法/01-高数/A05-二重积分/J04-对称性计算.md", needsMath: true },
  { name: "A05-J05", file: "做题方法/01-高数/A05-二重积分/J05-复杂区域分割.md", needsMath: true },
  { name: "A05-J06", file: "做题方法/01-高数/A05-二重积分/J06-二重积分综合题.md", needsMath: true },
  { name: "A03-report", file: "做题方法/01-高数/A03-一元函数积分学/A03-模块交叉验收报告.md", needsMath: true },
  { name: "A04-report", file: "做题方法/01-高数/A04-多元函数微分学/A04-模块交叉验收报告.md", needsMath: true },
  { name: "A06-J05", file: "做题方法/01-高数/A06-常微分方程/05-可降阶微分方程.md", needsMath: true },
  { name: "A06-report", file: "做题方法/01-高数/A06-常微分方程/A06-模块交叉验收报告.md", needsMath: true },
  { name: "A06-J06", file: "做题方法/01-高数/A06-常微分方程/06-微分方程应用题.md", needsMath: true },
  { name: "linear-algebra-report", file: "做题方法/02-线性代数/线性代数模块交叉验收报告.md", needsMath: true },
  { name: "linear-equations", file: "做题方法/02-线性代数/05-线性方程组解的判定与通解.md", needsMath: true },
  { name: "exam-report", file: "exam/真题逐年校验报告-2010-2026.md", needsMath: true },
  { name: "exam-quick-reference", file: "做题方法/04-考场速查/01-通用考场解题流程.md", needsMath: false },
];

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({
  viewport: { width: 1440, height: 1000 },
  deviceScaleFactor: 1,
});
const results = [];

try {
  for (const item of pages) {
    const url = base + item.file.split("/").map(encodeURIComponent).join("/");
    const response = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 });
    if (!response || response.status() !== 200) {
      throw new Error(`${item.name}: HTTP ${response?.status() ?? "no response"} at ${url}`);
    }

    const body = page.locator("article.markdown-body, div.markdown-body").first();
    await body.waitFor({ state: "visible", timeout: 30000 });
    const heading = (await body.locator("h1").first().innerText()).trim();
    const textLength = (await body.innerText()).length;
    if (!heading || textLength < 80) {
      throw new Error(`${item.name}: rendered Markdown body appears incomplete`);
    }

    await page.screenshot({
      path: path.join(output, `${item.name}-top.png`),
      fullPage: false,
    });

    if (item.needsMath) {
      await page.waitForFunction(
        () => document.querySelectorAll("mjx-container, .katex, math").length > 0,
        { timeout: 15000 },
      );
    }
    const rawMarkers = await body.evaluate((element) => {
      const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
      let dollar = 0;
      let strong = 0;
      const examples = [];
      while (walker.nextNode()) {
        const node = walker.currentNode;
        const parent = node.parentElement;
        if (!parent || parent.closest("code, pre, mjx-container, .katex, math, [aria-hidden='true']")) {
          continue;
        }
        const mathWrapper = parent.closest("[class~='math'], [class*='math-'], [data-math-style]");
        if (mathWrapper && mathWrapper.querySelector("mjx-container, .katex, math")) {
          continue;
        }
        const style = getComputedStyle(parent);
        if (style.display === "none" || style.visibility === "hidden") continue;
        const value = node.nodeValue || "";
        const dollarMatches = value.match(/(?<!\\)\$\$?/g) || [];
        const strongMatches = value.match(/\*\*[^*\n]+\*\*|__[^_\n]+__/g) || [];
        dollar += dollarMatches.length;
        strong += strongMatches.length;
        if (dollarMatches.length || strongMatches.length) {
          examples.push({
            text: value.slice(0, 180),
            parent: parent.tagName,
            className: String(parent.className || ""),
            mathWrapper: mathWrapper ? String(mathWrapper.className || "") : null,
            hasRenderedMath: Boolean(mathWrapper?.querySelector("mjx-container, .katex, math")),
          });
        }
      }
      return { dollar, strong, examples: examples.slice(0, 20) };
    });
    if (rawMarkers.dollar > 0 || rawMarkers.strong > 0) {
      throw new Error(
        item.name + ": unrendered Markdown markers remain " +
        JSON.stringify(rawMarkers),
      );
    }

    const mathNodes = body.locator("mjx-container, .katex, math");
    let mathCount = await mathNodes.count();
    if (item.needsMath) {
      if (mathCount < 1) {
        throw new Error(item.name + ": expected rendered math nodes, found " + mathCount);
      }

      let processed = 0;
      for (let pass = 0; pass < 4; pass++) {
        mathCount = await mathNodes.count();
        for (; processed < mathCount; processed++) {
          await mathNodes.nth(processed).scrollIntoViewIfNeeded();
          await page.waitForTimeout(20);
        }
        await page.waitForTimeout(250);
        const afterPass = await mathNodes.count();
        if (afterPass === processed) break;
      }
      mathCount = await mathNodes.count();

      const sampleIndices = [...new Set([0, Math.floor((mathCount - 1) / 2), mathCount - 1])];
      for (let sample = 0; sample < sampleIndices.length; sample++) {
        const index = sampleIndices[sample];
        await mathNodes.nth(index).scrollIntoViewIfNeeded();
        await page.waitForTimeout(150);
        const suffix = sample === 0 ? "formula" : sample === 1 ? "formula-middle" : "formula-last";
        await page.screenshot({
          path: path.join(output, item.name + "-" + suffix + ".png"),
          fullPage: false,
        });
      }
    }

    results.push({
      name: item.name,
      file: item.file,
      http_status: response.status(),
      heading,
      rendered_text_characters: textLength,
      rendered_math_nodes: mathCount,
    });
    console.log(JSON.stringify(results[results.length - 1]));
  }

  fs.writeFileSync(
    path.join(output, "render-summary.json"),
    JSON.stringify(results, null, 2) + "\n",
    "utf8",
  );
} finally {
  await browser.close();
}
