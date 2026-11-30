/* 실험체 가이드: data/charguide.json(코드와 숫자만, 이름은 서버 이름표)을 읽고, 내 기록과 견줘 맞춤 지침을 만든다.
   기준 자료는 이번 시즌 랭크 표본에서 잰 값이다. 만든 방법은 "ER 지표 관계도" 보고서와 같다. */
const CharGuide = (() => {
  let data = null, loading = null;
  const load = () => data ? Promise.resolve(data) : (loading = loading || fetch('data/charguide.json').then(r => { if (!r.ok) throw new Error('가이드 자료를 받지 못했습니다 (' + r.status + ')'); return r.json(); }).then(d => (data = d)));
  const ARCH = { carry: '딜러', tank: '탱커', support: '서포터', bruiser: '브루저', balanced: '균형' };
  const ARCH_TEXT = {
    carry: '팀 딜의 큰 몫을 맡고 덜 맞는 캐릭터입니다.',
    tank: '팀이 받는 피해를 많이 받아 주는 캐릭터입니다.',
    support: '킬보다 어시 비중이 크거나 시야를 많이 보는 캐릭터입니다.',
    bruiser: '딜도 많이 하고 피해도 많이 받는 캐릭터입니다.',
    balanced: '팀 안에서 딜·피해·시야 몫이 고른 캐릭터입니다.'
  };
  const DRIVER = {
    'dpm:toKA': { name: '분당 딜 → 킬+어시', text: '분당 딜이 킬+어시로 이어지는 정도' },
    'trade:toRank': { name: '딜 교환비 → 등수', text: '딜 교환비(준 피해 ÷ 받은 피해)가 등수와 같이 가는 정도' },
    'd1:toRank': { name: '초반 데스 → 등수', text: '초반에 죽는 것이 등수를 깎는 정도 (음수일수록 크게 깎음)' },
    'k1:toRank': { name: '초반 킬 → 등수', text: '초반 킬이 등수로 이어지는 정도' }
  };
  // 내 RP로 티어 구간
  const bandOf = rp => rp == null ? null : rp < 2400 ? 'low' : rp < 5000 ? 'mid' : 'high';
  // 구간 기준값이 없으면 가까운 구간
  function benchFor(c, band) {
    const order = { low: ['low', 'mid', 'high'], mid: ['mid', 'high', 'low'], high: ['high', 'mid', 'low'] }[band || 'high'];
    for (const b of order) if (c.bench && c.bench[b]) return { band: b, ...c.bench[b] };
    return null;
  }
  // 내 판들의 요약 (같은 캐릭터 랭크 판)
  function mine(L) {
    const n = L.length, sum = k => L.reduce((s, g) => s + (Number(g[k]) || 0), 0);
    if (!n) return null;
    const ka = sum('kills') + sum('assists'), mins = sum('surviveMin'), taken = sum('dmgTaken');
    const vis = L.filter(g => g.vision != null);
    return {
      n, avgRank: sum('gameRank') / n, win: L.filter(g => g.gameRank === 1).length / n, early: L.filter(g => g.early).length / n,
      ka: ka / n, kda: ka / Math.max(1, sum('deaths')), dpm: mins ? sum('dmgDealt') / mins : null, trade: taken ? sum('dmgDealt') / taken : null,
      vision: vis.length ? vis.reduce((s, g) => s + g.vision, 0) / vis.length : null, deaths: sum('deaths') / n
    };
  }
  // 빌드 선택(코어 특성·무기·전술 스킬·시작 지역): 표본에서 확실히 나은 선택을 내가 잘 안 쓰거나, 내가 주로 쓰는 것이 확실히 나쁠 때
  function buildTips(opts, L, field, label, nameOf) {
    const out = [], n = L.length;
    if (!opts || !opts.length || n < 5) return out;
    const useOf = code => L.filter(g => Number(g[field]) === code).length / n;
    const best = opts.filter(o => o.rankDiff != null && o.rankDiff <= -0.25 && o.sure >= 1).sort((a, b) => a.rankDiff - b.rankDiff)[0];
    if (best && useOf(best.code) < 0.3) out.push({ level: 'tip', sure: best.sure, weight: -best.rankDiff,
      title: `${label} 추천: ${nameOf(best.code)}`,
      text: `이 캐릭터에서 이 선택을 한 판은 다른 선택보다 평균 ${Math.abs(best.rankDiff).toFixed(2)}등 높았습니다(${best.n}판). 내 판에서 고른 비율은 ${Math.round(useOf(best.code) * 100)}%입니다.` });
    const counts = {}; L.forEach(g => { if (g[field] != null) counts[g[field]] = (counts[g[field]] || 0) + 1; });
    const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
    const mineOpt = top && top[1] / n >= 0.5 ? opts.find(o => o.code === Number(top[0])) : null;
    if (mineOpt && mineOpt.rankDiff != null && mineOpt.rankDiff >= 0.25 && mineOpt.sure >= 1 && (!best || best.code !== mineOpt.code)) out.push({ level: 'warn', sure: mineOpt.sure, weight: mineOpt.rankDiff,
      title: `${label} 점검: ${nameOf(mineOpt.code)}`,
      text: `내가 주로 고르는 이 선택은 이 캐릭터에서 다른 선택보다 평균 ${mineOpt.rankDiff.toFixed(2)}등 낮았습니다(${mineOpt.n}판). 내 판의 ${Math.round(top[1] / n * 100)}%가 이 선택입니다.` });
    return out;
  }
  // 맞춤 지침: 경고 → 제안 → 잘하는 것 순, 많아야 5개
  function tips(c, L, rp, names) {
    const out = [], me = mine(L), b = benchFor(c, bandOf(rp));
    const drv = k => (c.drivers.find(d => d.key === k) || {}).r;
    if (!me || me.n < 5) return { me, bench: b, tips: [{ level: 'info', title: '판수가 더 필요합니다', text: `이 캐릭터 랭크 판이 ${me ? me.n : 0}판입니다. 5판부터 내 기록과 비교합니다. 아래 가이드는 표본 선수들의 기록입니다.` }] };
    const sure = me.n >= 20 ? 1 : 0;
    if (b) {
      if (me.early - b.early >= 0.08) out.push({ level: 'warn', sure, weight: (me.early - b.early) * 10, title: '초반 탈락이 많습니다',
        text: `10분 안에 끝난 판이 ${pct(me.early)}로, 같은 구간 이 캐릭터 선수(${pct(b.early)})보다 많습니다.${drv('d1:toRank') <= -0.08 ? ' 이 캐릭터는 초반 데스가 등수를 깎는 편입니다.' : ''}` });
      if (me.dpm != null && b.dpm && me.dpm < b.dpm * 0.85) out.push({ level: 'warn', sure, weight: (1 - me.dpm / b.dpm) * 5 * (drv('dpm:toKA') || 0.5), title: '분당 딜이 낮습니다',
        text: `내 분당 딜 ${Math.round(me.dpm)}은 같은 구간 이 캐릭터 평균(${Math.round(b.dpm)})의 ${Math.round(me.dpm / b.dpm * 100)}%입니다. 이 캐릭터는 분당 딜이 킬+어시로 이어지는 정도가 ${fmtR(drv('dpm:toKA'))}입니다.` });
      if (me.trade != null && b.trade && me.trade < b.trade * 0.9 && (drv('trade:toRank') || 0) >= 0.2) out.push({ level: 'warn', sure, weight: (1 - me.trade / b.trade) * 4, title: '교전에서 더 많이 맞습니다',
        text: `딜 교환비 ${me.trade.toFixed(2)}로 같은 구간 평균(${b.trade.toFixed(2)})보다 낮습니다. 이 캐릭터는 교환비가 등수와 같이 가는 정도가 ${fmtR(drv('trade:toRank'))}로 큰 편입니다.` });
      if (me.ka < b.ka * 0.85) out.push({ level: 'warn', sure, weight: (1 - me.ka / b.ka) * 4, title: '킬+어시가 적습니다',
        text: `판당 킬+어시 ${me.ka.toFixed(1)}은 같은 구간 이 캐릭터 평균(${b.ka.toFixed(1)})의 ${Math.round(me.ka / b.ka * 100)}%입니다. 킬 하나 2.4점, 어시 하나 2.6점입니다.` });
    }
    const nm = (kind, fallback) => code => names(kind, code) || fallback + ' ' + code;
    out.push(...buildTips(c.cores, L, 'core', '코어 특성', nm('traits', '특성')), ...buildTips(c.weapons, L, 'weapon', '무기', nm('weapons', '무기')),
      ...buildTips(c.tactical, L, 'tactical', '전술 스킬', nm('tactical', '전술')), ...buildTips(c.areas, L, 'startArea', '시작 지역', nm('areas', '지역')));
    if (b) {
      const good = [];
      if (me.ka >= b.ka * 1.15) good.push(`킬+어시(${me.ka.toFixed(1)}, 평균 ${b.ka.toFixed(1)})`);
      if (me.dpm != null && b.dpm && me.dpm >= b.dpm * 1.15) good.push(`분당 딜(${Math.round(me.dpm)}, 평균 ${Math.round(b.dpm)})`);
      if (me.early <= b.early - 0.05) good.push(`초반 생존(10분 안 탈락 ${pct(me.early)}, 평균 ${pct(b.early)})`);
      if (good.length) out.push({ level: 'good', sure, weight: 0, title: '같은 캐릭터 선수보다 나은 것', text: good.join(', ') + '.' });
    }
    const rank = { warn: 0, tip: 1, good: 2, info: 3 };
    out.sort((x, y) => rank[x.level] - rank[y.level] || (y.weight || 0) - (x.weight || 0));
    if (!out.length) out.push({ level: 'info', title: '같은 캐릭터 선수와 비슷합니다', text: '눈에 띄게 낮거나 높은 지표가 없습니다. 아래 빌드 표에서 성적이 좋은 선택을 참고하세요.' });
    return { me, bench: b, tips: out.slice(0, 5) };
  }
  const pct = x => (x * 100).toFixed(0) + '%';
  const fmtR = r => r == null ? '-' : (r > 0 ? '+' : '') + r.toFixed(2);
  return { load, ARCH, ARCH_TEXT, DRIVER, bandOf, benchFor, mine, tips, fmtR, get data() { return data; } };
})();
if (typeof module !== 'undefined') module.exports = CharGuide;
