import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";

const repository = "wenhao13947/22408-math";
const ref = process.env.T24_RENDER_REF ?? "master";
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
  { name: "A02-01", file: "做题方法/01-高数/A02-一元函数微分学/01-导数定义几何意义与基本计算.md", needsMath: true },
  { name: "A02-02", file: "做题方法/01-高数/A02-一元函数微分学/02-复合隐函数与参数方程求导.md", needsMath: true },
  { name: "A02-03", file: "做题方法/01-高数/A02-一元函数微分学/03-高阶导数与Leibniz公式.md", needsMath: true },
  { name: "A02-04", file: "做题方法/01-高数/A02-一元函数微分学/04-微分与中值定理.md", needsMath: true },
  { name: "A02-05", file: "做题方法/01-高数/A02-一元函数微分学/05-单调性极值与最值.md", needsMath: true },
  { name: "A02-06", file: "做题方法/01-高数/A02-一元函数微分学/06-凹凸性拐点与渐近线.md", needsMath: true },
  { name: "A02-07", file: "做题方法/01-高数/A02-一元函数微分学/07-不等式证明与方程根问题.md", needsMath: true },
  { name: "A03-01", file: "做题方法/01-高数/A03-一元函数积分学/01-原函数与不定积分基本方法.md", needsMath: true },
  { name: "A03-02", file: "做题方法/01-高数/A03-一元函数积分学/02-换元积分法.md", needsMath: true },
  { name: "A03-03", file: "做题方法/01-高数/A03-一元函数积分学/03-分部积分与循环积分.md", needsMath: true },
  { name: "A03-04", file: "做题方法/01-高数/A03-一元函数积分学/04-有理函数与三角积分.md", needsMath: true },
  { name: "A03-05", file: "做题方法/01-高数/A03-一元函数积分学/05-定积分计算与性质.md", needsMath: true },
  { name: "A03-06", file: "做题方法/01-高数/A03-一元函数积分学/06-对称性周期性与区间变换.md", needsMath: true },
  { name: "A03-07", file: "做题方法/01-高数/A03-一元函数积分学/07-变上限积分与积分求导.md", needsMath: true },
  { name: "A03-08", file: "做题方法/01-高数/A03-一元函数积分学/08-定积分应用.md", needsMath: true },
  { name: "A03-09", file: "做题方法/01-高数/A03-一元函数积分学/09-积分等式与积分不等式证明.md", needsMath: true },
  { name: "A03-10", file: "做题方法/01-高数/A03-一元函数积分学/10-反常积分敛散判别.md", needsMath: true },
  { name: "A04-report", file: "做题方法/01-高数/A04-多元函数微分学/A04-模块交叉验收报告.md", needsMath: true },
  { name: "A06-J05", file: "做题方法/01-高数/A06-常微分方程/05-可降阶微分方程.md", needsMath: true },
  { name: "A06-J01", file: "做题方法/01-高数/A06-常微分方程/01-可分离变量方程.md", needsMath: true },
  { name: "A06-J02", file: "做题方法/01-高数/A06-常微分方程/02-一阶线性微分方程.md", needsMath: true },
  { name: "A06-J03", file: "做题方法/01-高数/A06-常微分方程/03-齐次方程与变量代换.md", needsMath: true },
  { name: "A06-J04", file: "做题方法/01-高数/A06-常微分方程/04-二阶常系数线性微分方程.md", needsMath: true },
  { name: "A06-report", file: "做题方法/01-高数/A06-常微分方程/A06-模块交叉验收报告.md", needsMath: true },
  { name: "A06-J06", file: "做题方法/01-高数/A06-常微分方程/06-微分方程应用题.md", needsMath: true },
  { name: "linear-algebra-report", file: "做题方法/02-线性代数/线性代数模块交叉验收报告.md", needsMath: true },
  { name: "linear-equations", file: "做题方法/02-线性代数/05-线性方程组解的判定与通解.md", needsMath: true },
  { name: "2010-2013-objective-mapping", file: "做题方法/03-验证与复盘/2010-2013客观题逐题来源映射.md", needsMath: true },
  { name: "2013-solution-report", file: "做题方法/03-验证与复盘/2013-数学二真题模板化解题报告.md", needsMath: true },
  { name: "2024-batch1", file: "做题方法/03-验证与复盘/2024-数学二真题逐题验证-第一批.md", needsMath: true },
  { name: "2024-batch2", file: "做题方法/03-验证与复盘/2024-数学二真题逐题验证-第二批.md", needsMath: true },
  { name: "2024-batch3", file: "做题方法/03-验证与复盘/2024-数学二真题逐题验证-第三批.md", needsMath: true },
  { name: "2024-template-review", file: "做题方法/03-验证与复盘/2024-数学二真题薄弱法模板化复核.md", needsMath: true },
  { name: "LA02-note", file: "做题方法/02-线性代数/02-矩阵运算与逆矩阵.md", needsMath: true },
  { name: "LA01-note", file: "做题方法/02-线性代数/01-行列式性质展开与计算.md", needsMath: true },
  { name: "LA05-note", file: "做题方法/02-线性代数/05-线性方程组解的判定与通解.md", needsMath: true },
  { name: "LA06-note", file: "做题方法/02-线性代数/06-特征值与特征向量.md", needsMath: true },
  { name: "LA07-note", file: "做题方法/02-线性代数/07-相似矩阵与对角化.md", needsMath: true },
  { name: "LA03-note", file: "做题方法/02-线性代数/03-矩阵的秩.md", needsMath: true },
  { name: "LA04-note", file: "做题方法/02-线性代数/04-向量组线性相关与等价.md", needsMath: true },
  { name: "LA08-note", file: "做题方法/02-线性代数/08-二次型标准形与正定性.md", needsMath: true },
  { name: "LA-PDF-audit", file: "做题方法/03-验证与复盘/线性代数PDF与专项笔记覆盖对照报告.md", needsMath: true },
  { name: "LA-module-audit", file: "做题方法/02-线性代数/线性代数模块交叉验收报告.md", needsMath: true },
  { name: "A06-module-audit", file: "做题方法/01-高数/A06-常微分方程/A06-模块交叉验收报告.md", needsMath: true },
  { name: "A01-01", file: "做题方法/01-高数/A01-极限与连续/01-极限计算总流程.md", needsMath: true },
  { name: "A01-02", file: "做题方法/01-高数/A01-极限与连续/02-等价无穷小与阶数比较.md", needsMath: true },
  { name: "A01-03", file: "做题方法/01-高数/A01-极限与连续/03-泰勒展开与主导项抵消.md", needsMath: true },
  { name: "A01-04", file: "做题方法/01-高数/A01-极限与连续/04-洛必达法则.md", needsMath: true },
  { name: "A01-05", file: "做题方法/01-高数/A01-极限与连续/05-夹逼定理与有界性.md", needsMath: true },
  { name: "A01-06", file: "做题方法/01-高数/A01-极限与连续/06-数列极限与单调有界.md", needsMath: true },
  { name: "A01-07", file: "做题方法/01-高数/A01-极限与连续/07-极限定义、性质与基本计算.md", needsMath: true },
  { name: "A01-08", file: "做题方法/01-高数/A01-极限与连续/08-未定式与常用变形.md", needsMath: true },
  { name: "A01-09", file: "做题方法/01-高数/A01-极限与连续/09-参数型极限.md", needsMath: true },
  { name: "A01-10", file: "做题方法/01-高数/A01-极限与连续/10-无穷远极限与渐近线.md", needsMath: true },
  { name: "A01-11", file: "做题方法/01-高数/A01-极限与连续/11-含积分表达式的极限.md", needsMath: true },
  { name: "A01-12", file: "做题方法/01-高数/A01-极限与连续/12-连续性与间断点.md", needsMath: true },
  { name: "A01-module-audit", file: "做题方法/01-高数/A01-极限与连续/A01-模块交叉验收报告.md", needsMath: true },
  { name: "A02-module-audit", file: "做题方法/01-高数/A02-一元函数微分学/A02-模块交叉验收报告.md", needsMath: true },
  { name: "T18-template-audit", file: "做题方法/03-验证与复盘/模板真题回归与失效条件审计报告.md", needsMath: true },
  { name: "2025-batch2", file: "做题方法/03-验证与复盘/2025-数学二真题逐题验证-第二批.md", needsMath: true },
  { name: "2025-batch3", file: "做题方法/03-验证与复盘/2025-数学二真题逐题验证-第三批.md", needsMath: true },
  { name: "2025-template-review", file: "做题方法/03-验证与复盘/2025-数学二真题薄弱法模板化复核.md", needsMath: true },
  { name: "2021-batch1", file: "做题方法/03-验证与复盘/2021-数学二真题逐题验证-第一批.md", needsMath: true },
  { name: "2021-batch2", file: "做题方法/03-验证与复盘/2021-数学二真题逐题验证-第二批.md", needsMath: true },
  { name: "2021-batch3", file: "做题方法/03-验证与复盘/2021-数学二真题逐题验证-第三批.md", needsMath: true },
  { name: "2021-template-review", file: "做题方法/03-验证与复盘/2021-数学二真题薄弱法模板化复核.md", needsMath: true },
  { name: "2011-solution-report", file: "做题方法/03-验证与复盘/2011-数学二真题模板化解题报告.md", needsMath: true },
  { name: "2026-batch1", file: "做题方法/03-验证与复盘/2026-数学二真题逐题验证-第一批.md", needsMath: true },
  { name: "2026-batch2", file: "做题方法/03-验证与复盘/2026-数学二真题逐题验证-第二批.md", needsMath: true },
  { name: "2026-batch3", file: "做题方法/03-验证与复盘/2026-数学二真题逐题验证-第三批.md", needsMath: true },
  { name: "2026-template-review", file: "做题方法/03-验证与复盘/2026-数学二真题薄弱法模板化复核.md", needsMath: true },
  { name: "2026-source-conflict", file: "做题方法/03-验证与复盘/2026-数学二真题来源冲突核验.md", needsMath: true },
  { name: "2024-2026-high-risk", file: "做题方法/03-验证与复盘/06-2024至2026高风险缺陷回归报告.md", needsMath: true },
  { name: "2022-batch1", file: "做题方法/03-验证与复盘/2022-数学二真题逐题验证-第一批.md", needsMath: true },
  { name: "2022-batch2", file: "做题方法/03-验证与复盘/2022-数学二真题逐题验证-第二批.md", needsMath: true },
  { name: "2022-batch3", file: "做题方法/03-验证与复盘/2022-数学二真题逐题验证-第三批.md", needsMath: true },
  { name: "2022-template-review", file: "做题方法/03-验证与复盘/2022-数学二真题薄弱法模板化复核.md", needsMath: true },
  { name: "2023-batch1", file: "做题方法/03-验证与复盘/2023-数学二真题逐题验证-第一批.md", needsMath: true },
  { name: "2023-batch2", file: "做题方法/03-验证与复盘/2023-数学二真题逐题验证-第二批.md", needsMath: true },
  { name: "2023-batch3", file: "做题方法/03-验证与复盘/2023-数学二真题逐题验证-第三批.md", needsMath: true },
  { name: "2023-template-review", file: "做题方法/03-验证与复盘/2023-数学二真题薄弱法模板化复核.md", needsMath: true },
  { name: "2025-batch1", file: "做题方法/03-验证与复盘/2025-数学二真题逐题验证-第一批.md", needsMath: true },
  { name: "2010-2013-audit-report", file: "做题方法/03-验证与复盘/2010-2013真题来源与解答复核总报告.md", needsMath: true },
  { name: "exam-report", file: "exam/真题逐年校验报告-2010-2026.md", needsMath: true },
  { name: "exam-quick-reference", file: "做题方法/04-考场速查/01-通用考场解题流程.md", needsMath: false },
];

function countDisplayMathBlocks(markdown) {
  const lines = markdown.split(/\r?\n/);
  let fenceChar = null;
  let fenceLength = 0;
  let isMathFence = false;
  let mathFenceHasContent = false;
  let blockOpen = false;
  let blockHasContent = false;
  let count = 0;

  for (const line of lines) {
    const fence = line.match(/^\s{0,3}([\x60~]{3,})(.*)$/);
    if (fence) {
      const marker = fence[1];
      if (fenceChar === null) {
        fenceChar = marker[0];
        fenceLength = marker.length;
        isMathFence = fence[2].trim().toLowerCase() === "math";
        mathFenceHasContent = false;
      } else if (marker[0] === fenceChar && marker.length >= fenceLength) {
        if (isMathFence && mathFenceHasContent) count += 1;
        fenceChar = null;
        fenceLength = 0;
        isMathFence = false;
        mathFenceHasContent = false;
      }
      continue;
    }

    if (fenceChar !== null) {
      if (isMathFence && line.trim()) mathFenceHasContent = true;
      continue;
    }

    if (line.trim() === "$$") {
      if (blockOpen) {
        if (blockHasContent) count += 1;
        blockOpen = false;
        blockHasContent = false;
      } else {
        blockOpen = true;
        blockHasContent = false;
      }
      continue;
    }
    if (blockOpen && line.trim()) blockHasContent = true;
  }
  return count;
}

function countInlineMathExpressions(markdown) {
  let visible = markdown.replace(/\x60{3}[\s\S]*?\x60{3}/g, "");
  visible = visible.replace(/\x60[^\x60\n]*\x60/g, "");
  visible = visible.replace(/^\s*\$\$\s*$/gm, "");
  const matches = visible.match(/(?<!\\)\$(?!\$)[^$\n]+(?<!\\)\$(?!\$)/g) || [];
  return matches.length;
}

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

    if (item.name === "A05-J01") {
      const target = body.locator("p").filter({ hasText: "把外层变量视为常数" }).first();
      if (await target.count()) {
        await target.scrollIntoViewIfNeeded();
        await page.screenshot({
          path: path.join(output, "A05-J01-inline-math-debug.png"),
          fullPage: false,
        });
      }
    }
    if (item.name === "A03-report") {
      const target = body.locator("li").filter({ hasText: "三角代换" }).first();
      if (await target.count()) {
        await target.scrollIntoViewIfNeeded();
        await page.screenshot({
          path: path.join(output, "A03-report-inline-math-debug.png"),
          fullPage: false,
        });
      }
    }

    if (item.needsMath) {
      await page.waitForFunction(
        () => document.querySelectorAll("mjx-container, .katex, math").length > 0,
        { timeout: 15000 },
      );
    }
    const rawMarkers = await body.evaluate((element) => {
      const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
      let strong = 0;
      let math = 0;
      const strongSamples = [];
      const mathSamples = [];
      while (walker.nextNode()) {
        const node = walker.currentNode;
        const parent = node.parentElement;
        if (!parent || parent.closest("code, pre, mjx-container, .katex, math, .js-inline-math, .js-display-math, [class~='math'], [class*='math-'], [data-math-style], [aria-hidden='true']")) {
          continue;
        }
        const style = getComputedStyle(parent);
        if (style.display === "none" || style.visibility === "hidden") continue;
        const value = node.nodeValue || "";
        const strongMatches = value.match(/\*\*[^*\n]+\*\*|__[^_\n]+__/g) || [];
        strong += strongMatches.length;
        if (strongMatches.length && strongSamples.length < 10) {
          strongSamples.push({
            value: value.slice(0, 180),
            parent: parent.tagName + "." + String(parent.className || ""),
            grandparent: parent.parentElement ? parent.parentElement.tagName + "." + String(parent.parentElement.className || "") : "",
          });
        }
        const mathMatches = value.match(/(?<!\\)\$\$?/g) || [];
        math += mathMatches.length;
        if (mathMatches.length && mathSamples.length < 10) {
          mathSamples.push({
            value: value.slice(0, 160),
            parent: parent.tagName + "." + String(parent.className || ""),
            grandparent: parent.parentElement ? parent.parentElement.tagName + "." + String(parent.parentElement.className || "") : "",
          });
        }
      }
      return { strong, strongSamples, math, mathSamples };
    });
    if (rawMarkers.strong > 0) {
      throw new Error(item.name + ": unrendered emphasis markers remain " + JSON.stringify(rawMarkers));
    }
    if (rawMarkers.math > 0) {
      throw new Error(item.name + ": unrendered math delimiters remain " + JSON.stringify(rawMarkers));
    }

    const mathNodes = body.locator("mjx-container, .katex, math");
    const mathCount = await mathNodes.count();
    const displayNodes = body.locator("mjx-container[display], .katex-display, math[display]");
    const displayCount = await displayNodes.count();
    const markdownSource = fs.readFileSync(item.file, "utf8");
    const expectedDisplayBlocks = countDisplayMathBlocks(markdownSource);
    const expectedInlineMath = countInlineMathExpressions(markdownSource);
    const expectedMathExpressions = expectedDisplayBlocks + expectedInlineMath;
    if (expectedDisplayBlocks > 0) {
      const mathDebug = await mathNodes.evaluateAll((nodes) => nodes.slice(0, 30).map((node) => ({
        tag: node.tagName,
        className: String(node.className || ""),
        display: node.getAttribute("display"),
        parentClass: String(node.parentElement?.className || ""),
      })));
      console.log(item.name + ": math node debug " + JSON.stringify(mathDebug));
    }
    if (item.needsMath && mathCount === 0) {
      throw new Error(item.name + ": expected rendered math, but found no math nodes");
    }
    // GitHub may group adjacent inline expressions into fewer MathML nodes.
    // The raw-delimiter check above is the per-expression rendering guard.

    const renderedInlineMathCount = mathCount - displayCount;

    const sampleLocator = displayCount > 0 ? displayNodes : mathNodes;
    const sampleCount = displayCount > 0 ? displayCount : mathCount;
    if (item.needsMath && sampleCount > 0) {
      const sampleIndices = [...new Set([0, Math.floor((sampleCount - 1) / 2), sampleCount - 1])];
      for (let sample = 0; sample < sampleIndices.length; sample++) {
        const index = sampleIndices[sample];
        await sampleLocator.nth(index).scrollIntoViewIfNeeded();
        await page.waitForTimeout(150);
        const suffix = sample === 0 ? "formula" : sample === 1 ? "formula-middle" : "formula-last";
        await page.screenshot({
          path: path.join(output, item.name + "-" + suffix + ".png"),
          fullPage: false,
        });
      }
    }

    if (item.name === "2010-2013-objective-mapping") {
      await page.screenshot({
        path: path.join(output, item.name + "-full-diagnostic.png"),
        fullPage: true,
      });
      for (let index = 0; index < displayCount; index++) {
        await displayNodes.nth(index).scrollIntoViewIfNeeded();
        await page.waitForTimeout(100);
        await page.screenshot({
          path: path.join(output, item.name + "-display-" + (index + 1) + ".png"),
          fullPage: false,
        });
      }
    }
    if (item.needsMath && expectedDisplayBlocks > 0 && displayCount < expectedDisplayBlocks) {
      const displayMathDebug = await displayNodes.evaluateAll((nodes) => nodes.map((node, index) => ({
        index: index + 1,
        ariaLabel: node.getAttribute("aria-label"),
        text: String(node.textContent || "").slice(0, 160),
        parentText: String(node.parentElement?.textContent || "").slice(0, 120),
        parentClass: String(node.parentElement?.className || ""),
      })));
      const unrenderedMathCodeBlocks = await body.locator("pre code.language-math").allTextContents();
      await page.screenshot({
        path: path.join(output, item.name + "-full-diagnostic.png"),
        fullPage: true,
      });
      console.log(item.name + ": unrendered math code blocks=" + JSON.stringify(unrenderedMathCodeBlocks));
      throw new Error(
        item.name + ": expected at least " + expectedDisplayBlocks +
        " rendered display blocks, found " + displayCount +
        "; rendered display-node samples=" + JSON.stringify(displayMathDebug),
      );
    }

    results.push({
      name: item.name,
      file: item.file,
      http_status: response.status(),
      heading,
      rendered_text_characters: textLength,
      rendered_math_nodes: mathCount,
      expected_display_math_blocks: expectedDisplayBlocks,
      expected_inline_math_expressions: expectedInlineMath,
      expected_math_expressions: expectedMathExpressions,
      rendered_display_math_nodes: displayCount,
      rendered_inline_math_nodes: renderedInlineMathCount,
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
