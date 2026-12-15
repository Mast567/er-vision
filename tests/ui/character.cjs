const { chromium } = require('playwright');
(async () => {
  const { W, TOK, OUT } = process.env;
  const b = await chromium.launch();
  const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.addInitScript(
    ([w, t]) => {
      localStorage.setItem('ervision.apiOverride', w);
      localStorage.setItem('ervision.session', t);
      window.__csp = [];
      document.addEventListener('securitypolicyviolation', e => window.__csp.push('CSP 위반: ' + e.violatedDirective + ' ' + e.blockedURI));
    },
    [W, TOK]
  );
  const pg = await ctx.newPage();
  const S = 'http://127.0.0.1:8765/';
  pg.on('pageerror', e => errs.push(String(e)));
  pg.on('console', m => {
    if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errs.push(m.text());
  });
  await pg.goto(S + '#/character');
  await pg.waitForSelector('.cg-wtabs', { timeout: 60000 });
  await pg.waitForTimeout(1200);
  console.log(
    '첫 탭들:',
    JSON.stringify(await pg.locator('.cg-wtabs a').allInnerTexts()),
    '안내:',
    (
      await pg
        .locator('.empty')
        .first()
        .innerText()
        .catch(() => '')
    ).slice(0, 80)
  );
  await pg.screenshot({ path: `${OUT}/notice.png` });
  await pg
    .locator('.cg-wtabs a', { hasText: '표본 1' })
    .first()
    .click()
    .catch(() => pg.locator('.cg-wtabs a').first().click());
  await pg.waitForSelector('.cg-viewtabs .seg-btn.on', { timeout: 30000 });
  await pg.waitForTimeout(800);
  await pg.screenshot({ path: `${OUT}/character.png`, fullPage: true });
  // 가이드 보기 탭: 각 탭을 눌러 내용이 바뀌는지 확인한다
  const viewTabs = await pg.locator('.cg-viewtabs .seg-btn').allInnerTexts();
  for (const [i, t] of viewTabs.entries()) {
    await pg.locator('.cg-viewtabs .seg-btn').nth(i).click();
    await pg.waitForTimeout(300);
    const on = await pg.locator('.cg-viewtabs .seg-btn.on').innerText();
    const heads = await pg.locator('.cg-viewtabs + .stack .card-head h2').allInnerTexts();
    console.log('가이드 탭', t, '선택됨:', on === t, '카드:', JSON.stringify(heads));
    if (i) await pg.screenshot({ path: `${OUT}/character-tab${i}.png`, fullPage: true });
  }
  if (await pg.locator('.rp-sec').count()) console.log('RP 구성 카드 있음');
  await pg.locator('.cg-viewtabs .seg-btn').first().click();
  await pg.locator('.cg-wtabs').screenshot({ path: OUT + '/tabs.png' });
  const opt = await pg.locator('.cg-pick select option').nth(3).getAttribute('value');
  console.log('무기 탭:', JSON.stringify(await pg.locator('.cg-wtabs a').allInnerTexts()));
  await pg.selectOption('.cg-pick select', opt);
  await pg.waitForTimeout(1500);
  console.log('주소', pg.url().replace(/^.*#/, '#'));
  console.log(
    '바꾼 뒤 선택된 가이드 탭:',
    await pg
      .locator('.cg-viewtabs .seg-btn.on')
      .innerText()
      .catch(() => '(가이드 없음)')
  );
  await pg.screenshot({ path: `${OUT}/character-other.png`, fullPage: false });
  errs.push(...(await pg.evaluate(() => window.__csp || []).catch(() => [])));
  console.log('오류', JSON.stringify(errs));
  await b.close();
})().catch(e => {
  console.error(e);
  process.exit(1);
});
