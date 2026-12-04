import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { resolve, sep, extname } from 'node:path';
import { chromium } from 'playwright';

const examRoot = resolve(process.cwd(), 'exam');
const source = await readFile(resolve(examRoot, 'exam_data.js'), 'utf8');
const jsonStart = source.indexOf('=') + 1;
const jsonEnd = source.lastIndexOf(';');
assert.ok(jsonStart > 0 && jsonEnd > jsonStart, 'exam_data.js must contain a JSON array assignment');
const data = JSON.parse(source.slice(jsonStart, jsonEnd).trim());
assert.ok(Array.isArray(data) && data.length > 0, 'EXAM_DATA must be a non-empty array');
for (const [index, row] of data.entries()) {
  assert.equal(row.length, 6, `row ${index} must have six fields`);
  assert.ok(String(row[0]).trim(), `row ${index} must have a year`);
  assert.ok(String(row[1]).trim(), `row ${index} must have a type`);
  assert.ok(String(row[3]).trim(), `row ${index} must have a question`);
  assert.ok(String(row[4]).trim() || String(row[5]).trim(), `row ${index} must have an answer or solution`);
}

const countFor = (year, type = 'all') => data.filter(row =>
  (year === 'all' || row[0] === year) && (type === 'all' || row[1] === type)
).length;
const totalPages = Math.ceil(data.length / 20);

const mime = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8' };
const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://127.0.0.1');
    const relative = decodeURIComponent(url.pathname.slice(1)) || 'index.html';
    const file = resolve(examRoot, relative);
    if (file !== examRoot && !file.startsWith(examRoot + sep)) {
      res.writeHead(403).end('Forbidden');
      return;
    }
    const body = await readFile(file);
    res.writeHead(200, { 'content-type': mime[extname(file)] || 'application/octet-stream' });
    res.end(body);
  } catch {
    res.writeHead(404).end('Not found');
  }
});
await new Promise(resolveListen => server.listen(4173, '127.0.0.1', resolveListen));

let browser;
const pageErrors = [];
try {
  browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.on('pageerror', error => pageErrors.push(error.message));
  page.route('https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js', route =>
    route.fulfill({
      status: 200,
      contentType: 'application/javascript',
      body: 'window.MathJax.typesetPromise = () => Promise.resolve();'
    })
  );

  await page.goto('http://127.0.0.1:4173/index.html', { waitUntil: 'load' });
  await page.evaluate(() => showSection('exambank'));
  await page.waitForSelector('#yearScroll .year-btn');
  await page.waitForSelector('#examQuestions .q-card');

  const title = await page.locator('#sec-exambank h2').textContent();
  assert.ok(title.includes(`共${data.length}题`), 'displayed total must come from EXAM_DATA');

  const initialCount = countFor('2025');
  await page.waitForFunction(count => document.querySelector('#examStats').textContent.includes(`共 ${count} 题`), initialCount);
  assert.equal(await page.locator('#examQuestions .q-card').count(), Math.min(20, initialCount));

  await page.locator('#yearScroll .year-btn').filter({ hasText: '全部年份' }).click();
  await page.waitForFunction(count => document.querySelector('#examStats').textContent.includes(`共 ${count} 题`), data.length);
  assert.equal(await page.locator('#examQuestions .q-card').count(), 20);
  assert.ok((await page.locator('#examStats').textContent()).includes(`第 1/${totalPages} 页`));

  await page.locator('#examQuestions .year-btn').filter({ hasText: /^2$/ }).click();
  await page.waitForFunction(() => document.querySelector('#examStats').textContent.includes('第 2/'));
  assert.equal(await page.locator('#examQuestions .q-card').count(), 20);

  await page.locator('#yearScroll .year-btn').filter({ hasText: /^2026$/ }).click();
  const year2026Count = countFor('2026');
  await page.waitForFunction(count => document.querySelector('#examStats').textContent.includes(`共 ${count} 题`), year2026Count);
  assert.ok((await page.locator('#examStats').textContent()).includes('第 1/'), 'changing year must reset pagination to page 1');

  await page.locator('#sec-exambank .type-btn').filter({ hasText: '选择题' }).click();
  const year2026ChoiceCount = countFor('2026', '选择题');
  await page.waitForFunction(count => document.querySelector('#examStats').textContent.includes(`共 ${count} 题`), year2026ChoiceCount);
  assert.equal(await page.locator('#examQuestions .q-card').count(), year2026ChoiceCount);

  await page.locator('#yearScroll .year-btn').filter({ hasText: '全部年份' }).click();
  const allYearChoiceCount = countFor('all', '选择题');
  await page.waitForFunction(count => document.querySelector('#examStats').textContent.includes(`共 ${count} 题`), allYearChoiceCount);
  assert.equal(await page.locator('#examQuestions .q-card').count(), Math.min(20, allYearChoiceCount), 'combined year/type filter must show the expected first page');

  await page.locator('#sec-exambank .type-btn').first().click();
  const resetState = await page.evaluate(() => ({ stats: document.querySelector('#examStats')?.textContent, activeYear: document.querySelector('#yearScroll .year-btn.active')?.textContent, activeType: document.querySelector('#sec-exambank .type-btn.active')?.textContent }));
  console.log('filter_reset_state=' + JSON.stringify(resetState));
  await page.waitForFunction(count => document.querySelector('#examStats').textContent.includes(`共 ${count} 题`), data.length);
  const answerButton = page.locator('#examQuestions .q-toggle').first();
  await answerButton.click();
  const answerState = await page.locator('#examQuestions .q-card').first().evaluate(card => ({
    buttonText: card.querySelector('.q-toggle')?.textContent,
    hiddenClass: card.querySelector('.q-header')?.nextElementSibling?.nextElementSibling?.className,
    hiddenExists: Boolean(card.querySelector('.q-header')?.nextElementSibling?.nextElementSibling)
  }));
  console.log('answer_toggle_state=' + JSON.stringify(answerState));
  assert.equal(answerState.buttonText, '收起解答', 'answer button label should change after click');
  assert.equal(answerState.hiddenClass?.includes('q-hidden'), false, 'answer panel should be expanded');

  await page.evaluate(() => showSection('exercises'));
  await page.locator('#exerciseTabs .tab-btn').nth(1).click();
  assert.equal(await page.locator('#ex-t2').evaluate(el => el.classList.contains('active')), true);
  assert.equal(await page.locator('#exerciseTabs .tab-btn').nth(1).evaluate(el => el.classList.contains('active')), true);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload({ waitUntil: 'load' });
  await page.evaluate(() => showSection('exambank'));
  const mobileLayout = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    main: document.querySelector('.main').getBoundingClientRect().width,
    card: (() => { const el = document.querySelector('#sec-exambank .card'); const r = el.getBoundingClientRect(); return { left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth }; })(),
    filter: (() => { const el = document.querySelector('#yearScroll').parentElement; const r = el.getBoundingClientRect(); return { left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, overflowX: getComputedStyle(el).overflowX }; })(),
    yearScroll: (() => { const el = document.querySelector('#yearScroll'); const r = el.getBoundingClientRect(); return { left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, overflowX: getComputedStyle(el).overflowX }; })(),
    cardChildren: Array.from(document.querySelector('#sec-exambank .card').children).map(el => { const r = el.getBoundingClientRect(); return { tag: el.tagName, id: el.id, className: String(el.className || ''), left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, overflowX: getComputedStyle(el).overflowX }; }),
    questionCards: Array.from(document.querySelectorAll('#examQuestions .q-card')).map((el, i) => { const r = el.getBoundingClientRect(); return { index: i, left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, overflowX: getComputedStyle(el).overflowX }; }).sort((a,b) => b.scrollWidth-a.scrollWidth).slice(0, 6),
    questionChildren: Array.from(document.querySelector('#examQuestions').children).map(el => { const r = el.getBoundingClientRect(); return { tag: el.tagName, className: String(el.className || ''), left: Math.round(r.left), right: Math.round(r.right), width: Math.round(r.width), clientWidth: el.clientWidth, scrollWidth: el.scrollWidth, overflowX: getComputedStyle(el).overflowX }; }),
    offenders: Array.from(document.querySelectorAll('body *')).map(el => {
      const rect = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      return { tag: el.tagName, id: el.id, className: String(el.className || ''), right: Math.round(rect.right), width: Math.round(rect.width), overflowX: style.overflowX };
    }).filter(item => item.right > window.innerWidth + 1 && item.width > 0).slice(0, 12)
  }));
  console.log('mobile_layout_state=' + JSON.stringify(mobileLayout));
  assert.ok(mobileLayout.document <= mobileLayout.viewport + 1, `mobile page overflows horizontally: ${JSON.stringify(mobileLayout)}`);

  assert.deepEqual(pageErrors, [], `browser page errors: ${pageErrors.join('; ')}`);
  console.log(JSON.stringify({
    status: 'passed',
    totalQuestions: data.length,
    year2025Count: initialCount,
    year2026Count,
    year2026ChoiceCount,
    allYearPages: totalPages,
    mobileLayout,
    browserPageErrors: pageErrors
  }, null, 2));
} finally {
  if (browser) await browser.close();
  await new Promise(resolveClose => server.close(resolveClose));
}

// Keep this file as the executable regression entrypoint for the T22 browser workflow.
