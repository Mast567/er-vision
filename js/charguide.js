/* 실험체 가이드: data/charguide.json(코드와 숫자만, 이름은 서버 이름표)을 읽고, 내 기록과 견줘 맞춤 지침을 만든다.
   기준 자료는 이번 시즌 랭크 표본에서 잰 값이다. 만든 방법은 "ER 지표 관계도" 보고서와 같다. */
const CharGuide = (() => {
  let data = null,
    loading = null;
  const load = () =>
    data
      ? Promise.resolve(data)
      : (loading =
          loading ||
          fetch('data/charguide.json?v=' + ERV.VERSION)
            .then(r => {
              if (!r.ok) throw new Error('가이드 자료를 받지 못했습니다 (' + r.status + ')');
              return r.json();
            })
            .then(d => (data = d)));
  // 공식 역할군(게임 데이터 charArcheType)과 사거리 유형의 한국어 이름 (게임 언어 파일의 표기와 같다)
  const OFFICIAL = { Tanker: '탱커', Warrior: '전사', Assasin: '암살자', Mage: '스킬 딜러', Marksman: '원거리 딜러', Supporter: '지원가' };
  const RANGE = { Melee: '근거리', Range: '원거리', Both: '근거리·원거리' };
  // 실험체+무기 항목. 표본이 적은 무기는 캐릭터 전체 항목으로 대신한다
  function entryFor(code, wpn) {
    const item = data && data.chars[String(code)];
    if (!item) return null;
    const w = item.weapons[String(wpn)];
    if (w) return { item, e: w, wpn: Number(wpn), fallback: false };
    const thin = item.thin[String(wpn)];
    return { item, e: item.all, wpn: Number(wpn), fallback: true, attr: thin ? thin.attr : null, thinN: thin ? thin.n : 0 };
  }
  // 성향 수치: 조합끼리 비교해 많음·보통·적음. 스킬 딜 비율은 평타 위주·혼합·스킬 위주
  function profileLabel(k, v) {
    if (v == null) return '-';
    if (k === 'skillShare') return v < 0.5 ? '평타 위주' : v >= 0.8 ? '스킬 위주' : '평타·스킬 혼합';
    if (k === 'healS' && v < 0.05) return '거의 없음';
    const st = data && data.profileStats && data.profileStats[k];
    if (!st || !st.sd) return '';
    const z = (v - st.mean) / st.sd;
    return z >= 0.5 ? '많음' : z <= -0.5 ? '적음' : '보통';
  }
  const DRIVER = {
    'dpm:toKA': { name: '분당 딜 → 킬+어시', text: '분당 딜이 킬+어시로 이어지는 정도' },
    'trade:toRank': { name: '딜 교환비 → 등수', text: '딜 교환비(준 피해 ÷ 받은 피해)가 등수와 같이 가는 정도' },
    'd1:toRank': { name: '초반 데스 → 등수', text: '초반에 죽는 것이 등수를 깎는 정도 (음수일수록 크게 깎음)' },
    'k1:toRank': { name: '초반 킬 → 등수', text: '초반 킬이 등수로 이어지는 정도' }
  };
  // 내 RP로 티어 구간
  const bandOf = rp => (rp == null ? null : rp < 2400 ? 'low' : rp < 5000 ? 'mid' : 'high');
  // 구간 기준값이 없으면 가까운 구간
  function benchFor(c, band) {
    const order = { low: ['low', 'mid', 'high'], mid: ['mid', 'high', 'low'], high: ['high', 'mid', 'low'] }[band || 'high'];
    for (const b of order) if (c.bench && c.bench[b]) return { band: b, ...c.bench[b] };
    return null;
  }
  // 내 판들의 요약 (같은 캐릭터 랭크 판)
  function mine(L) {
    const n = L.length,
      sum = k => L.reduce((s, g) => s + (Number(g[k]) || 0), 0);
    if (!n) return null;
    const ka = sum('kills') + sum('assists'),
      mins = sum('surviveMin'),
      taken = sum('dmgTaken');
    const vis = L.filter(g => g.vision != null);
    return {
      n,
      avgRank: sum('gameRank') / n,
      win: L.filter(g => g.gameRank === 1).length / n,
      early: L.filter(g => g.early).length / n,
      ka: ka / n,
      kda: ka / Math.max(1, sum('deaths')),
      dpm: mins ? sum('dmgDealt') / mins : null,
      trade: taken ? sum('dmgDealt') / taken : null,
      vision: vis.length ? vis.reduce((s, g) => s + g.vision, 0) / vis.length : null,
      deaths: sum('deaths') / n
    };
  }
  // 빌드 선택(코어 특성·무기·전술 스킬·시작 지역): 표본에서 확실히 나은 선택을 내가 잘 안 쓰거나, 내가 주로 쓰는 것이 확실히 나쁠 때
  function buildTips(opts, L, field, label, nameOf) {
    const out = [],
      n = L.length;
    if (!opts || !opts.length || n < 5) return out;
    const useOf = code => L.filter(g => Number(g[field]) === code).length / n;
    const best = opts.filter(o => o.rankDiff != null && o.rankDiff <= -0.25 && o.sure >= 1).sort((a, b) => a.rankDiff - b.rankDiff)[0];
    if (best && useOf(best.code) < 0.3)
      out.push({
        kind: 'build',
        level: 'tip',
        sure: best.sure,
        weight: -best.rankDiff,
        title: `${label} 추천: ${nameOf(best.code)}`,
        text: `이 캐릭터에서 이 선택을 한 판은 다른 선택보다 평균 ${Math.abs(best.rankDiff).toFixed(2)}등 높았습니다(${best.n}판). 내 판에서 고른 비율은 ${Math.round(useOf(best.code) * 100)}%입니다.`
      });
    const counts = {};
    L.forEach(g => {
      if (g[field] != null) counts[g[field]] = (counts[g[field]] || 0) + 1;
    });
    const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
    const mineOpt = top && top[1] / n >= 0.5 ? opts.find(o => o.code === Number(top[0])) : null;
    if (mineOpt && mineOpt.rankDiff != null && mineOpt.rankDiff >= 0.25 && mineOpt.sure >= 1 && (!best || best.code !== mineOpt.code))
      out.push({
        kind: 'build',
        level: 'warn',
        sure: mineOpt.sure,
        weight: mineOpt.rankDiff,
        title: `${label} 점검: ${nameOf(mineOpt.code)}`,
        text: `내가 주로 고르는 이 선택은 이 캐릭터에서 다른 선택보다 평균 ${mineOpt.rankDiff.toFixed(2)}등 낮았습니다(${mineOpt.n}판). 내 판의 ${Math.round((top[1] / n) * 100)}%가 이 선택입니다.`
      });
    return out;
  }
  // 맞춤 지침: 경고 → 제안 → 잘하는 것 순, 많아야 5개
  function tips(c, L, rp, names) {
    const out = [],
      me = mine(L),
      b = benchFor(c, bandOf(rp));
    const drv = k => (c.drivers.find(d => d.key === k) || {}).r;
    if (!me || me.n < 5)
      return {
        me,
        bench: b,
        tips: [
          {
            level: 'info',
            title: '판수가 더 필요합니다',
            text: `이 캐릭터 랭크 판이 ${me ? me.n : 0}판입니다. 5판부터 내 기록과 비교합니다. 아래 가이드는 표본 선수들의 기록입니다.`
          }
        ]
      };
    const sure = me.n >= 20 ? 1 : 0;
    if (b) {
      if (me.early - b.early >= 0.08)
        out.push({
          level: 'warn',
          sure,
          weight: (me.early - b.early) * 10,
          title: '초반 탈락이 많습니다',
          text: `10분 안에 끝난 판이 ${pct(me.early)}로, 같은 구간 이 캐릭터 선수(${pct(b.early)})보다 많습니다.${drv('d1:toRank') <= -0.08 ? ' 이 캐릭터는 초반 데스가 등수를 깎는 편입니다.' : ''}`
        });
      if (me.dpm != null && b.dpm && me.dpm < b.dpm * 0.85)
        out.push({
          level: 'warn',
          sure,
          weight: (1 - me.dpm / b.dpm) * 5 * (drv('dpm:toKA') || 0.5),
          title: '분당 딜이 낮습니다',
          text: `내 분당 딜 ${Math.round(me.dpm)}은 같은 구간 이 캐릭터 평균(${Math.round(b.dpm)})의 ${Math.round((me.dpm / b.dpm) * 100)}%입니다. 이 캐릭터는 분당 딜이 킬+어시로 이어지는 정도가 ${fmtR(drv('dpm:toKA'))}입니다.`
        });
      if (me.trade != null && b.trade && me.trade < b.trade * 0.9 && (drv('trade:toRank') || 0) >= 0.2)
        out.push({
          level: 'warn',
          sure,
          weight: (1 - me.trade / b.trade) * 4,
          title: '교전에서 더 많이 맞습니다',
          text: `딜 교환비 ${me.trade.toFixed(2)}로 같은 구간 평균(${b.trade.toFixed(2)})보다 낮습니다. 이 캐릭터는 교환비가 등수와 같이 가는 정도가 ${fmtR(drv('trade:toRank'))}로 큰 편입니다.`
        });
      if (me.ka < b.ka * 0.85)
        out.push({
          level: 'warn',
          sure,
          weight: (1 - me.ka / b.ka) * 4,
          title: '킬+어시가 적습니다',
          text: `판당 킬+어시 ${me.ka.toFixed(1)}은 같은 구간 이 캐릭터 평균(${b.ka.toFixed(1)})의 ${Math.round((me.ka / b.ka) * 100)}%입니다. 킬 하나 2.4점, 어시 하나 2.6점입니다.`
        });
    }
    const nm = (kind, fallback) => code => names(kind, code) || fallback + ' ' + code;
    out.push(
      ...buildTips(c.cores, L, 'core', '코어 특성', nm('traits', '특성')),
      ...buildTips(c.weapons, L, 'weapon', '무기', nm('weapons', '무기')),
      ...buildTips(c.tactical, L, 'tactical', '전술 스킬', nm('tactical', '전술')),
      ...buildTips(c.areas, L, 'startArea', '시작 지역', nm('areas', '지역'))
    );
    if (b) {
      const good = [];
      if (me.ka >= b.ka * 1.15) good.push(`킬+어시(${me.ka.toFixed(1)}, 평균 ${b.ka.toFixed(1)})`);
      if (me.dpm != null && b.dpm && me.dpm >= b.dpm * 1.15) good.push(`분당 딜(${Math.round(me.dpm)}, 평균 ${Math.round(b.dpm)})`);
      if (me.early <= b.early - 0.05) good.push(`초반 생존(10분 안 탈락 ${pct(me.early)}, 평균 ${pct(b.early)})`);
      if (good.length) out.push({ level: 'good', sure, weight: 0, title: '같은 캐릭터 선수보다 나은 것', text: good.join(', ') + '.' });
    }
    const rank = { warn: 0, tip: 1, good: 2, info: 3 };
    out.sort((x, y) => rank[x.level] - rank[y.level] || (y.weight || 0) - (x.weight || 0));
    if (!out.length)
      out.push({
        level: 'info',
        title: '같은 캐릭터 선수와 비슷합니다',
        text: '눈에 띄게 낮거나 높은 지표가 없습니다. 아래 빌드 표에서 성적이 좋은 선택을 참고하세요.'
      });
    return { me, bench: b, tips: out.slice(0, 5) };
  }
  // ---- 플레이 리포트: 내 판을 같은 캐릭터·같은 구간 선수와 견줘 "어떻게 플레이하고, 그래서 RP가 어떻게 됐고, 무엇을 바꾸면 되나"
  const PTS = [71.4, 38.8, 28.2, 14.0, 4.0, 5.1, -1.4, 0.8];
  // 지표마다: 이름, 형식, 높을 때·낮을 때 문장(스타일), 할 일(플러스 판 쪽으로)
  const DIM = {
    kpm: {
      name: '분당 킬+어시',
      f: x => x.toFixed(2),
      hi: '교전에 자주 참여합니다',
      lo: '교전 참여가 적습니다',
      act: '교전 참여를 늘리세요. 팀이 싸울 때 함께 있는 판이 플러스로 끝납니다'
    },
    k1: {
      name: '초반 킬',
      f: x => x.toFixed(2),
      hi: '초반부터 킬을 챙깁니다',
      lo: '초반 킬이 적습니다',
      act: '초반(1페이즈)에 이길 수 있는 교전에서 킬을 챙기세요'
    },
    d1: {
      name: '초반 데스',
      f: x => x.toFixed(2),
      hi: '초반에 자주 죽습니다',
      lo: '초반에 잘 죽지 않습니다',
      act: '초반(1페이즈) 교전에서 죽지 않는 것이 먼저입니다'
    },
    killShare: {
      name: '킬+어시 중 킬 비율',
      f: x => Math.round(x * 100) + '%',
      hi: '킬을 직접 마무리하는 편입니다',
      lo: '킬보다 어시를 챙기는 편입니다',
      act: x => (x > 0 ? '마무리를 직접 챙기는 판이 플러스로 끝납니다' : '킬 욕심보다 팀과 같이 싸워 어시를 챙기는 판이 플러스로 끝납니다')
    },
    mpm: {
      name: '분당 사냥 딜',
      f: x => fmtI(x),
      hi: '야생동물 사냥을 많이 합니다',
      lo: '야생동물 사냥이 적습니다',
      act: '사냥으로 성장 속도를 올리세요'
    },
    trade: {
      name: '딜 교환비',
      f: x => x.toFixed(2),
      hi: '교전에서 주는 피해가 받는 피해보다 많습니다',
      lo: '교전에서 받는 피해가 많습니다',
      act: '먼저 맞고 시작하는 싸움, 불리한 싸움을 줄이세요'
    },
    dpm: { name: '분당 딜', f: x => fmtI(x), hi: '딜을 많이 넣습니다', lo: '딜이 적은 편입니다', act: '교전에서 딜을 더 넣어야 합니다' },
    vpm: { name: '분당 시야', f: x => x.toFixed(2), hi: '시야를 많이 봅니다', lo: '시야를 적게 봅니다', act: '시야를 더 챙기세요' },
    early: {
      name: '10분 안 탈락',
      f: x => Math.round(x * 100) + '%',
      hi: '10분 안에 끝나는 판이 많습니다',
      lo: '초반에 거의 탈락하지 않습니다'
    }
  };
  const BADHI = { d1: 1, early: 1 }; // 높을수록 나쁜 지표
  const fmtI = x => Math.round(x).toLocaleString('ko-KR');
  function myPlay(L) {
    const n = L.length,
      m = f => {
        const v = L.map(f).filter(x => x != null && isFinite(x));
        return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
      };
    const per = (g, k) => (g.surviveMin > 0 ? k / g.surviveMin : null);
    const sumD = L.reduce((t, g) => t + (g.dmgDealt || 0), 0),
      sumT = L.reduce((t, g) => t + (g.dmgTaken || 0), 0);
    return {
      n,
      dpm: m(g => per(g, g.dmgDealt || 0)),
      kpm: m(g => per(g, (g.kills || 0) + (g.assists || 0))),
      k1: m(g => g.k1),
      d1: m(g => g.d1),
      killShare: m(g => ((g.kills || 0) + (g.assists || 0) ? (g.kills || 0) / ((g.kills || 0) + (g.assists || 0)) : null)),
      mpm: m(g => (g.monsterDmg == null ? null : per(g, g.monsterDmg))),
      vpm: m(g => (g.vision == null ? null : per(g, g.vision))),
      trade: sumT ? sumD / sumT : null,
      early: m(g => (g.early ? 1 : 0)),
      rankPts: m(g => PTS[(g.gameRank || 8) - 1]),
      killPts: m(g => (g.kills || 0) * 2.42),
      astPts: m(g => (g.assists || 0) * 2.56),
      elimPts: m(g => (g.teamElim == null ? null : g.teamElim * 6.09)),
      entry: m(g => g.entryCost),
      net: m(g => g.rpChange)
    };
  }
  function playFor(c, band) {
    const order = { low: ['low', 'mid', 'high'], mid: ['mid', 'high', 'low'], high: ['high', 'mid', 'low'] }[band || 'high'];
    for (const b of order) if (c.play && c.play[b]) return { band: b, ...c.play[b] };
    return null;
  }
  function report(c, L, rp, charName) {
    const P = playFor(c, bandOf(rp)),
      me = L.length ? myPlay(L) : null,
      out = { band: P && P.band, me, P };
    if (!P) return out;
    const sd = k => (k === 'early' ? Math.sqrt(Math.max(0.01, P.all.early * (1 - P.all.early))) : P.sd[k]);
    // 이 캐릭터로 올리는 판의 특징: 플러스 판과 마이너스 판의 차이(판 하나 표준편차 단위). 탈락·생존 시간은 결과라서 뺀다
    out.recipe = Object.keys(DIM)
      .filter(k => k !== 'early' && P.plus[k] != null && P.minus[k] != null && sd(k))
      .map(k => ({ k, z: (P.plus[k] - P.minus[k]) / sd(k), plus: P.plus[k], minus: P.minus[k] }))
      .filter(r => Math.abs(r.z) >= 0.15)
      .sort((a, b) => Math.abs(b.z) - Math.abs(a.z))
      .slice(0, 4);
    if (!me || me.n < 5) return out;
    // 내 스타일: 같은 구간 이 캐릭터 평균과의 차이, 판수로 나눈 오차 기준
    out.style = Object.keys(DIM)
      .filter(k => me[k] != null && P.all[k] != null && sd(k))
      .map(k => {
        const t = (me[k] - P.all[k]) / (sd(k) / Math.sqrt(me.n)),
          z = (me[k] - P.all[k]) / sd(k);
        return {
          k,
          t,
          z,
          me: me[k],
          avg: P.all[k],
          text: z > 0 ? DIM[k].hi : DIM[k].lo,
          bad: BADHI[k] ? z > 0 : k === 'killShare' || k === 'vpm' || k === 'mpm' ? null : z < 0
        };
      })
      .filter(x => Math.abs(x.z) >= 0.15 && Math.abs(x.t) >= 1)
      .sort((a, b) => Math.abs(b.t) - Math.abs(a.t))
      .slice(0, 4);
    // 결론: 판당 RP와 그 구성. 같은 구간 이 캐릭터 평균과의 차이가 가장 큰 부분
    const parts = [
      ['등수 점수', 'rankPts'],
      ['킬·어시 점수', null],
      ['팀 전멸 점수', 'elimPts'],
      ['입장료', 'entry']
    ]
      .map(([name, k]) => {
        const mine = k ? me[k] : me.killPts + me.astPts,
          avg = k ? P.all[k] : P.all.killPts + P.all.astPts;
        return { name, mine, avg, diff: mine == null || avg == null ? null : mine - avg };
      })
      .filter(x => x.diff != null);
    // 가장 큰 차이는 플레이로 바꿀 수 있는 것(등수·킬어시·팀 전멸) 중에서. 입장료는 티어에 따라 정해진다
    const main = parts.filter(x => x.name !== '입장료').sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff))[0];
    out.verdict = { net: me.net, avgNet: P.all.net, parts, main };
    // 할 일: 올리는 판의 특징 중 내가 마이너스 판 쪽에 있는 것
    out.actions = out.recipe
      .filter(r => me[r.k] != null)
      .map(r => ({ ...r, me: me[r.k], pos: (me[r.k] - r.minus) / (r.plus - r.minus) }))
      .filter(r => r.pos < 0.5)
      .slice(0, 3)
      .map(r => ({
        k: r.k,
        text: typeof DIM[r.k].act === 'function' ? DIM[r.k].act(r.plus - r.minus) : DIM[r.k].act,
        me: r.me,
        plus: r.plus,
        minus: r.minus
      }));
    // 스타일에서 나쁘게 나온 초반 탈락·초반 데스·교환비는, 올린 판 비교에 없더라도 할 일에 넣는다 (평균 쪽으로)
    const ACT_EXTRA = {
      early: '초반 10분을 넘기는 것이 먼저입니다. 첫 교전을 고르고, 불리하면 빠지세요',
      d1: DIM.d1.act,
      trade: DIM.trade.act
    };
    (out.style || [])
      .filter(x => x.bad === true && ACT_EXTRA[x.k] && !out.actions.some(a => a.k === x.k))
      .forEach(x => out.actions.unshift({ k: x.k, text: ACT_EXTRA[x.k], me: x.me, plus: x.avg, target: 'avg' }));
    out.actions = out.actions.slice(0, 4);
    // 결론과 스타일 잇기: 등수 점수를 잃는데 초반 탈락·초반 데스가 많으면 그 때문이라고 말한다
    const bad = k => (out.style || []).some(x => x.k === k && x.bad === true);
    if (main && main.name === '등수 점수' && main.diff < 0)
      out.verdict.why = bad('early')
        ? '10분 안에 끝나는 판이 많아 등수 점수를 잃고 있습니다.'
        : bad('d1')
          ? '초반에 자주 죽어 등수 점수를 잃고 있습니다.'
          : bad('trade')
            ? '교전에서 받는 피해가 많아 끝까지 살아남지 못하는 판이 많습니다.'
            : null;
    if (main && main.name === '킬·어시 점수' && main.diff < 0)
      out.verdict.why = (out.style || []).some(x => x.k === 'kpm' && x.z < 0) ? '교전 참여가 적어 킬·어시 점수가 덜 쌓입니다.' : null;
    out.keep = out.recipe.filter(r => me[r.k] != null && (me[r.k] - r.minus) / (r.plus - r.minus) >= 0.8).map(r => r.k);
    return out;
  }
  const pct = x => (x * 100).toFixed(0) + '%';
  const fmtR = r => (r == null ? '-' : (r > 0 ? '+' : '') + r.toFixed(2));
  // ---- 플레이 습관: 최근 랭크 판을 판마다 "같은 실험체+무기·같은 티어 구간 선수 평균"과 견준다.
  // 기준은 표본의 판당 평균(분당 값은 판마다 나눈 뒤 평균)이라 내 값도 판마다 재서 평균한다.
  // 습관 후보는 2026-12 표본(4,000판)에서 같은 구간·같은 생존 시간(분) 안에서도 등수와 관계가 확인된 것만 넣었다.
  //   weight = 그 순위 상관 (장비 +0.24 · 분당 킬+어시 +0.21 · 사냥 +0.14 · 딜 교환비 +0.10 · 분당 딜 +0.06, 초반 탈락은 그 자체로 큰 손해라 0.3).
  //   시야(+0.05)·킬 관여율(−0.01)·카메라(+0.06)·남긴 크레딧(+0.03)은 생존 시간을 맞추면 관계가 거의 없어 뺐다.
  const perMin = (k, g) => (g[k] == null ? null : (Number(g[k]) || 0) / Math.max(1, Number(g.surviveMin) || 0));
  const KA = g => (Number(g.kills) || 0) + (Number(g.assists) || 0);
  // 장비 등급 차이: 내 장비 평균 등급 − 같은 구간에서 같은 분에 끝난 선수들의 중앙값 (curve[분], 비어 있으면 가까운 분)
  function gearGap(g, curve) {
    if (g.gearAvg == null || !curve || !(Number(g.surviveMin) >= 5)) return null; // 5분 전에는 장비 차이가 의미 없다
    const m = Math.min(curve.length - 1, Math.max(0, Math.floor(Number(g.surviveMin) || 0)));
    for (let k = 0; k < curve.length; k++) {
      const v = curve[m - k] ?? curve[m + k];
      if (v != null) return Number(g.gearAvg) - v;
    }
    return null;
  }
  const HABITS = [
    {
      key: 'early',
      weight: 0.3,
      label: '초반 생존',
      unit: '10분 안 탈락',
      lowerBetter: true,
      x: g => (g.early ? 1 : 0),
      fmt: v => Math.round(v * 100) + '%',
      action: '첫 10분은 싸움보다 장비 완성 먼저',
      passText: '10분 넘게 생존'
    },
    {
      key: 'kpm',
      weight: 0.21,
      label: '교전 참여',
      unit: '분당 킬+어시',
      x: g => KA(g) / Math.max(1, Number(g.surviveMin) || 0),
      fmt: v => v.toFixed(2),
      action: '팀원이 싸우면 빨리 합류하기'
    },
    {
      key: 'dpm',
      weight: 0.06,
      label: '딜 넣기',
      unit: '분당 딜',
      x: g => perMin('dmgDealt', g),
      fmt: v => Math.round(v).toLocaleString('ko-KR'),
      action: '싸울 때 스킬을 아끼지 말고 다 쓰기'
    },
    {
      key: 'trade',
      weight: 0.1,
      label: '딜 교환',
      unit: '딜 교환비',
      x: g => (Number(g.dmgTaken) > 0 ? (Number(g.dmgDealt) || 0) / Number(g.dmgTaken) : null),
      fmt: v => v.toFixed(2),
      action: '맞딜보다 끊어 치고, 밀리면 먼저 빠지기'
    },
    {
      key: 'mpm',
      weight: 0.14,
      label: '사냥 속도',
      unit: '분당 사냥 딜',
      x: g => perMin('monsterDmg', g),
      fmt: v => Math.round(v).toLocaleString('ko-KR'),
      action: '이동하면서 야생동물 사냥을 빼먹지 않기'
    },
    {
      key: 'gear',
      weight: 0.24,
      label: '장비 속도',
      unit: '장비 등급(같은 시간대 대비)',
      x: (g, ctx) => gearGap(g, ctx.curve),
      fmt: v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(2),
      action: '큰 싸움 전에 템 업그레이드 먼저 (장비가 밀리면 교전 피하기)',
      passText: '장비가 같은 시간대 평균 이상'
    }
  ];
  // 같은 실험체+무기의 구간별 플레이 기준. 구간이 없으면 가까운 구간, 무기 표본이 적으면 캐릭터 전체
  function habitBench(d, code, wpn, band) {
    const item = d && d.chars && d.chars[String(code)];
    if (!item) return null;
    const P = playFor((item.weapons && item.weapons[String(wpn)]) || item.all, band);
    return P && P.all ? P : null;
  }
  const meanOf = a => a.reduce((t, x) => t + x, 0) / a.length;
  const sdOf = a => {
    const m = meanOf(a);
    return Math.sqrt(a.reduce((t, x) => t + (x - m) ** 2, 0) / Math.max(1, a.length - 1));
  };
  // 정규분포 위쪽 꼬리 확률 p인 값 (Abramowitz-Stegun 26.2.23)
  const zUpper = p => {
    const t = Math.sqrt(-2 * Math.log(p));
    return t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (1 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t * t * t);
  };
  // R: 랭크 판(시간순), rp: 내 RP. 돌려주는 것: 부족한 습관들(RP 영향이 큰 순) — 첫째가 '플레이 한 줄'
  function habits(R, rp, d = data, opts = {}) {
    const L = R.slice(-(opts.window || 30)),
      minN = opts.minN || 15,
      band = bandOf(rp);
    const sureT = zUpper(0.05 / HABITS.length); // 습관 여러 개를 함께 보므로 문턱을 그 수로 나눈다 (한쪽 5%)
    const out = [];
    const ctx = { curve: d && d.gearCurve ? d.gearCurve[band] || d.gearCurve.high : null };
    HABITS.forEach(h => {
      const rows = [];
      L.forEach(g => {
        const p = habitBench(d, g.characterNum, g.weapon, band);
        const x = h.x(g, ctx);
        if (!p || x == null || !Number.isFinite(x) || p.all[h.key] == null) return;
        rows.push({ g, x, e: p.all[h.key], sd: p.sd && p.sd[h.key] });
      });
      if (rows.length < minN) return;
      const diffs = rows.map(r => (h.lowerBetter ? r.x - r.e : r.e - r.x)); // 양수 = 부족
      const gap = meanOf(diffs),
        se = sdOf(diffs) / Math.sqrt(diffs.length);
      if (gap <= 0 || !se || gap / se < sureT) return;
      const sds = rows.map(r => r.sd).filter(Boolean);
      const gapSd = sds.length ? gap / meanOf(sds) : 0;
      const recent = rows.slice(-10).map(r => ({ g: r.g, ok: h.lowerBetter ? r.x <= r.e : r.x >= r.e }));
      out.push({
        key: h.key,
        label: h.label,
        action: h.action,
        mine: meanOf(rows.map(r => r.x)),
        base: meanOf(rows.map(r => r.e)),
        text: `${h.unit} ${h.fmt(meanOf(rows.map(r => r.x)))} (같은 실험체 선수 ${h.fmt(meanOf(rows.map(r => r.e)))})`,
        passText: h.passText || '같은 실험체 선수 평균 이상',
        score: gapSd * h.weight, // 부족한 정도(표준편차 단위) × 등수와 관련된 정도
        n: rows.length,
        recent,
        kept: recent.filter(x => x.ok).length
      });
    });
    return out.sort((a, b) => b.score - a.score);
  }

  // 상황: 앞서다 역전. 10분 팀 킬이 로비 1~2위(lead10)였던 판 중 5위 이하로 끝난 판을 본다.
  // 2026-12 표본: 앞선 팀의 21%(RP 2,400 미만)·27%(5,000 미만)·35%(그 위)가 역전당했다.
  // 같은 생존 시간 안에서 지킨 쪽과 역전당한 쪽 차이(표준편차): 장비 0.70 · 분당 킬+어시 0.51 · 사냥 0.48 · 딜 교환비 0.19.
  // 시야·카메라·드론은 시간을 맞추면 0.1 안팎이라 뺐다. TOP3 결승 패배·같은 유형에게 죽음은 근거가 약하거나 없어 넣지 않았다.
  const COMEBACK = {
    rate: { low: 0.21, mid: 0.27, high: 0.35 },
    keys: [
      ['gear', 0.7, '앞선 뒤에는 킬로 번 크레딧으로 템 업그레이드부터'],
      ['kpm', 0.51, '앞서 있을 때 흩어지지 말고 팀원 싸움에 같이 들어가기'],
      ['mpm', 0.48, '앞선 뒤에도 이동하면서 사냥을 이어가 성장 유지하기'],
      ['trade', 0.19, '유리할 때 무리한 맞딜 대신 끊어 치고 빠지기']
    ],
    general: '앞선 뒤에는 바로 다음 싸움보다 템 업그레이드·사냥으로 정비 먼저'
  };
  function comeback(R, rp, d = data, opts = {}) {
    const L = R.slice(-(opts.window || 30)),
      band = bandOf(rp);
    const leads = L.filter(g => g.lead10 != null && g.lead10 <= 2 && Number(g.surviveMin) >= 10);
    const lost = leads.filter(g => Number(g.gameRank) >= 5);
    const base = COMEBACK.rate[band] ?? COMEBACK.rate.high;
    if (leads.length < (opts.minLeads || 4) || lost.length < 2 || lost.length / leads.length <= base) return null;
    const ctx = { curve: d && d.gearCurve ? d.gearCurve[band] || d.gearCurve.high : null };
    const causes = [];
    // 역전당한 판이 몇 판뿐이라 우연과 구분되는 차이만 원인으로 짚는다: 판마다 표준편차로 나눈 값의 평균이
    // 네 지표를 함께 보는 한쪽 5% 문턱 / √판수 이상일 때 (판별 값의 퍼짐을 1로 본다)
    const sureT = zUpper(0.05 / COMEBACK.keys.length);
    COMEBACK.keys.forEach(([key, weight, action]) => {
      const h = HABITS.find(x => x.key === key);
      const rows = [];
      lost.forEach(g => {
        const p = habitBench(d, g.characterNum, g.weapon, band);
        const x = h.x(g, ctx);
        const sd = p && p.sd && p.sd[key];
        if (!p || !sd || x == null || !Number.isFinite(x) || p.all[key] == null) return;
        rows.push({ x, e: p.all[key], z: (p.all[key] - x) / sd }); // 양수 = 같은 실험체 선수보다 부족
      });
      if (rows.length < 2) return;
      const z = meanOf(rows.map(r => r.z));
      if (z < sureT / Math.sqrt(rows.length)) return;
      causes.push({
        key,
        label: h.label,
        action,
        z,
        score: z * weight,
        text: `${h.unit} ${h.fmt(meanOf(rows.map(r => r.x)))} (같은 실험체 선수 ${h.fmt(meanOf(rows.map(r => r.e)))})`
      });
    });
    causes.sort((a, b) => b.score - a.score);
    const recent = leads.slice(-10).map(g => ({ g, ok: Number(g.gameRank) <= 4 }));
    return {
      leads: leads.length,
      lost: lost.length,
      base,
      cause: causes[0] || null,
      action: causes[0] ? causes[0].action : COMEBACK.general,
      recent,
      kept: recent.filter(x => x.ok).length
    };
  }

  return {
    load,
    OFFICIAL,
    RANGE,
    entryFor,
    profileLabel,
    DRIVER,
    DIM,
    bandOf,
    benchFor,
    mine,
    tips,
    report,
    habits,
    HABITS,
    comeback,
    fmtR,
    get data() {
      return data;
    }
  };
})();
/* global module */
if (typeof module !== 'undefined') module.exports = CharGuide;
