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
  const shot = async (n, full = true) => {
    await pg.waitForTimeout(800);
    await pg.screenshot({ path: `${OUT}/${n}.png`, fullPage: full });
  };
  // 기본 세 화면
  await pg.goto(S + '#/home');
  await pg.waitForSelector('.goal', { timeout: 30000 });
  await pg.waitForTimeout(2500);
  await shot('home');
  await pg.goto(S + '#/strategy');
  await shot('strategy');
  await pg.goto(S + '#/records');
  await pg.waitForTimeout(600);
  await pg.locator('.rec-row').nth(1).click();
  await shot('records', false);
  await pg.goto(S + '#/account');
  await shot('account');
  await pg.goto(S + '#/companions');
  await pg.waitForTimeout(600);
  await pg
    .locator('table')
    .nth(1)
    .locator('tbody tr')
    .first()
    .click()
    .catch(() => {});
  await shot('companions');
  // 거르기 → 새로고침해도 유지되는지
  await pg.goto(S + '#/records');
  await pg.waitForTimeout(600);
  await pg.getByRole('button', { name: 'RP 잃은 판' }).click();
  await pg.waitForTimeout(300);
  await pg.locator('.rec-row').first().click();
  await pg.waitForTimeout(300);
  errs.push(...(await pg.evaluate(() => window.__csp || [])));
  const before = pg.url();
  await pg.reload();
  await pg.waitForSelector('.rec-row', { timeout: 30000 });
  await pg.waitForTimeout(800);
  console.log(
    '거르기 후 주소',
    before.replace(/^.*#/, '#'),
    '· 새로고침 후 켜진 거르기:',
    await pg.locator('.chip-btn.on').innerText(),
    '· 펼친 판 수:',
    await pg.locator('.rec-row.open').count()
  );
  await shot('records-reload', false);
  // 조건에 맞는 판이 없을 때
  const c = await pg.evaluate(() => {
    const G = ERV.S.games.filter(g => g.mode === 3);
    const cs = [...new Set(G.map(g => g.charName))];
    return cs.find(x => !G.some(g => g.charName === x && g.gameRank === 1));
  });
  await pg.goto(S + '#/records?f=win&c=' + encodeURIComponent(c));
  await pg.reload();
  await pg.waitForTimeout(1500);
  await shot('records-empty', false);
  // 전 시즌 기록 실패
  await pg.route(
    u => u.href.includes('action=seasonHistory'),
    r => r.fulfill({ status: 500, body: 'x' })
  );
  await pg.goto(S + '#/home');
  await pg.reload();
  await pg.waitForTimeout(3000);
  await pg.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await shot('history-error', false);
  await pg.unroute(u => u.href.includes('action=seasonHistory'));
  // 첫 화면 불러오는 중
  await pg.route(
    u => u.href.includes('action=bootstrap'),
    async r => {
      await new Promise(x => setTimeout(x, 4000));
      r.continue();
    }
  );
  pg.goto(S + '?r=1#/home').catch(() => {});
  await pg.waitForTimeout(2000);
  await shot('boot-loading', false);
  await pg.waitForTimeout(4000);
  await pg.unroute(u => u.href.includes('action=bootstrap'));
  // 서버 응답 없음
  await pg.route(
    u => u.href.includes('action=bootstrap'),
    r => r.fulfill({ status: 503, body: 'down' })
  );
  await pg.goto(S + '#/home');
  await pg.reload();
  await pg.waitForTimeout(1500);
  await shot('boot-error', false);
  errs.push(...(await pg.evaluate(() => window.__csp || []).catch(() => [])));
  console.log('오류', JSON.stringify(errs));
  await b.close();
})().catch(e => {
  console.error(e);
  process.exit(1);
});
