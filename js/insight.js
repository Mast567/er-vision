/* 평가 기준과 진단 (랭크 전용).
   기준값은 2026-11-25 실측: 랭크 경기 300판(선수 기록 6,906줄)과 선수 132명의 시즌 12 공식 통계.
   10분 안 탈락 비율·등수별 평균 RP 변화(rankNet)·로비 기대 등수(lobbyRank)는 2026-12-15에 이번 시즌 랭크 4,000판
   (선수 기록 91,901줄, research/data/games_v2.jsonl)으로 다시 쟀다.
   시즌이 바뀌거나 점수 규칙이 바뀌면 같은 방법으로 다시 재서 BENCH만 바꾼다. 근거: "ER Vision 평가 기준" 문서. */
/* exported Insight */
const Insight = (() => {
  const BENCH = {
    measuredAt: '2026-11-25',
    remeasuredAt: '2026-12-15', // early·rankNet·lobbyRank
    // 게임 안 RP = 등수 점수 + 킬 점수 + 기타. 표는 1~8등 순서
    // 킬 점수 = 제거 단가 × 제거(teamElimination) + 제거 단가 × 0.5 × 제거 가능 빈사(teamDownCanEliminate)
    //   + 1일차 빈사 단가 × 제거 불가 빈사(teamDownCanNotEliminate) + 3 × 브레이크(breakCount)
    // 시즌 13 랭크 814판(RP 4,650~10,178)으로 확인: 평균 오차 0.85, 94%가 3점 이내. 남는 차이(주로 1등 +10·+20·+30, 원인 모름)는 기타
    // 2026-12 4,000판(research/data/games_v2.jsonl)으로 다시 보면 3점 이내가 RP 7,000 이상 93%, 4,650~7,000 78%, 4,650 미만 59%.
    //   낮은 RP일수록 같은 팀 안에서도 사람마다 다른 배율이 붙어 기타가 커진다
    rankPts: [40, 25, 20, 10, 5, 5, 0, 0],
    elimPts: [10, 9, 8, 7, 6, 6, 4, 4],
    day1DownPts: [3, 3, 3, 3, 2, 2, 2, 2],
    breakPts: 3,
    // 티어별: 입장료, 선수 한 판 평균 킬·어시, 10분 안 탈락 비율, 등수별 평균 RP 변화
    // (10분 안 탈락·등수별 평균 RP 변화는 2026-12-15 4,000판. 예전 300판 값은 아이언 탈락 0.26·메테오라이트 4등 −2 등이 어긋나 있었다)
    tiers: {
      iron: { entry: 0, kills: 2.38, assists: 3.17, early: 0.342, rankNet: [204, 104, 75, 46, 27, 22, 9, 7] },
      bronze: { entry: 12, kills: 2.55, assists: 3.34, early: 0.27, rankNet: [174, 88, 60, 36, 17, 10, -1, -2] },
      silver: { entry: 22, kills: 2.48, assists: 3.4, early: 0.22, rankNet: [152, 72, 47, 23, 7, 2, -11, -12] },
      gold: { entry: 30, kills: 2.88, assists: 3.67, early: 0.184, rankNet: [143, 67, 40, 16, -3, -10, -21, -24] },
      platinum: { entry: 40, kills: 3.14, assists: 4.03, early: 0.149, rankNet: [125, 58, 31, 7, -11, -17, -29, -31] },
      diamond: { entry: 49, kills: 3.28, assists: 4.12, early: 0.118, rankNet: [120, 56, 25, 5, -16, -24, -36, -38] },
      meteorite: { entry: 54, kills: 3.22, assists: 4.2, early: 0.106, rankNet: [113, 53, 25, 1, -19, -27, -42, -45] },
      mithril: { entry: 58, kills: 4.43, assists: 4.25, early: 0.103, rankNet: [101, 48, 21, -5, -26, -33, -48, -49] }
    },
    // 선수 분포(30판 이상, 시즌 12): 하위 10% · 하위 25% · 가운데 · 상위 25% · 상위 10% (좋은 쪽이 오른쪽)
    players: {
      winRate: [0.091, 0.108, 0.135, 0.159, 0.183],
      top3Rate: [0.34, 0.37, 0.4, 0.44, 0.49],
      avgRank: [4.59, 4.43, 4.26, 4.02, 3.91],
      avgKills: [2.0, 2.4, 3.1, 3.7, 4.3]
    },
    // 우리 팀 평균 MMR − 로비 평균 MMR(둘 다 경기 전) → 기대 평균 등수. 2026-12-15 4,000판·팀 30,634개
    // (예전 300판 표는 +200~300 칸이 +100~200보다 나빠 순서가 뒤집혀 있었다)
    // 서버가 저장하는 teamAvgRp·lobbyAvgRp도 경기 전 RP로 잰다(avgBasis 'before'). 옛 기준(경기 후 RP) 값은 서버가 비운다
    lobbyRank: [
      [-200, 4.81],
      [-100, 4.59],
      [0, 4.38],
      [100, 4.3],
      [200, 4.18],
      [300, 4.04],
      [Infinity, 3.73]
    ],
    sd: { rank: 2.22, rp: 60.8 },
    // 티어별 한 판 전투 기록 (같은 300판 표본). ka 킬+어시 · deaths 데스 · kda (킬+어시)÷데스 · kp 킬 관여율(킬+어시 ÷ 팀 킬)
    // dmg 딜량 · dpm 분당 딜 · vision 시야 점수 · taken 받은 피해 · credits 크레딧 (2026-11-29 같은 300판을 다시 받아 잼)
    // 같은 등수·같은 티어 안에서 게임 안 RP와의 순위 상관(2026-11-29 "ER 지표 관계도"): 킬+어시 +0.82 · KDA +0.60 · 딜량 +0.48 · 분당 딜 +0.42
    //   · 크레딧 +0.42 · 받은 피해 +0.34 · 시야 +0.16 · 데스 −0.03 · 킬 관여율 −0.05. 딜량·시야·크레딧·받은 피해는 생존 시간과 0.57~0.93으로 묶여 있다
    // (11-29 이전에 적었던 시야 −0.22·딜량 +0.10은 티어를 섞어 잰 잘못된 값)
    combat: {
      iron: {
        ka: 5.55,
        deaths: 2.33,
        kda: 2.38,
        kp: 0.767,
        dmg: 9952,
        dpm: 674,
        vision: 10.7,
        taken: 11234,
        credits: 769,
        trade: 0.886,
        lowTrade: 0.51
      },
      bronze: {
        ka: 5.89,
        deaths: 2.39,
        kda: 2.46,
        kp: 0.76,
        dmg: 10915,
        dpm: 719,
        vision: 12.6,
        taken: 11730,
        credits: 811,
        trade: 0.93,
        lowTrade: 0.466
      },
      silver: {
        ka: 5.87,
        deaths: 2.32,
        kda: 2.53,
        kp: 0.753,
        dmg: 11219,
        dpm: 742,
        vision: 14.1,
        taken: 12381,
        credits: 827,
        trade: 0.906,
        lowTrade: 0.456
      },
      gold: {
        ka: 6.55,
        deaths: 2.58,
        kda: 2.54,
        kp: 0.78,
        dmg: 13251,
        dpm: 836,
        vision: 16.4,
        taken: 13848,
        credits: 901,
        trade: 0.957,
        lowTrade: 0.43
      },
      platinum: {
        ka: 7.17,
        deaths: 2.75,
        kda: 2.6,
        kp: 0.751,
        dmg: 14826,
        dpm: 883,
        vision: 19.8,
        taken: 15322,
        credits: 994,
        trade: 0.968,
        lowTrade: 0.379
      },
      diamond: {
        ka: 7.4,
        deaths: 3.03,
        kda: 2.45,
        kp: 0.755,
        dmg: 15238,
        dpm: 853,
        vision: 24.0,
        taken: 16149,
        credits: 1044,
        trade: 0.944,
        lowTrade: 0.401
      },
      meteorite: {
        ka: 7.43,
        deaths: 3.17,
        kda: 2.34,
        kp: 0.743,
        dmg: 15191,
        dpm: 864,
        vision: 25.7,
        taken: 16989,
        credits: 1049,
        trade: 0.894,
        lowTrade: 0.466
      },
      mithril: {
        ka: 8.68,
        deaths: 2.89,
        kda: 3.0,
        kp: 0.801,
        dmg: 20410,
        dpm: 1168,
        vision: 30.8,
        taken: 15617,
        credits: 1106,
        trade: 1.307,
        lowTrade: 0.207
      }
    },
    // 전투 등급 경계: 같은 티어 평균 대비. 선수 132명의 판당 킬+어시가 가운데 값의 ±10%(25·75%)와 ±20%(10·90%)에 퍼져 있어서 그 폭을 쓴다.
    // 킬 관여율은 선수 사이 분포 자료가 없어 ±4%p·±8%p (추정 기준)
    // 분당 딜은 선수 사이 분포 자료가 없어 킬+어시와 같은 폭(추정 기준)
    combatSteps: { ka: [0.1, 0.2], deaths: [0.1, 0.2], kda: [0.12, 0.25], kp: [0.04, 0.08], dpm: [0.1, 0.2] },
    combatSd: { ka: 4.6, deaths: 1.45, dpm: 380.7 }
  };
  const tierCombat = tierName => BENCH.combat[TIER_KEY[tierName]] || BENCH.combat.diamond;
  const TIER_KEY = {
    아이언: 'iron',
    브론즈: 'bronze',
    실버: 'silver',
    골드: 'gold',
    플래티넘: 'platinum',
    다이아몬드: 'diamond',
    메테오라이트: 'meteorite',
    미스릴: 'mithril',
    데미갓: 'mithril',
    이터니티: 'mithril'
  };
  const tierBench = tierName => BENCH.tiers[TIER_KEY[tierName]] || BENCH.tiers.diamond;
  const breakEvenRank = tb => tb.rankNet.reduce((last, v, i) => (v >= 0 ? i + 1 : last), 0);
  const lobbyExpect = gap => BENCH.lobbyRank.find(([lim]) => gap < lim)[1];

  const mean = a => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);
  const variance = a => {
    const m = mean(a);
    return a.length > 1 ? a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - 1) : 0;
  };

  // ---- 등급. level: 0 매우 나쁨 · 1 나쁨 · 2 보통 · 3 좋음 · 4 매우 좋음
  const LEVELS = ['매우 나쁨', '나쁨', '보통', '좋음', '매우 좋음'];
  // 경계: 분포 다섯 점(나쁜 쪽부터) 중 10%·25%·75%·90% 지점
  const levelByDist = (v, d, lowerBetter) => {
    const cut = [d[0], d[1], d[3], d[4]];
    const ok = (x, c) => (lowerBetter ? x <= c : x >= c);
    if (ok(v, cut[3])) return 4;
    if (ok(v, cut[2])) return 3;
    if (ok(v, cut[1])) return 2;
    if (ok(v, cut[0])) return 1;
    return 0;
  };
  const levelByDelta = (d, steps) => (d >= steps[1] ? 4 : d >= steps[0] ? 3 : d > -steps[0] ? 2 : d > -steps[1] ? 1 : 0);
  // 한 판당 흔들림(표준편차). 비율 지표는 p에서 계산한다
  const sdOf = (metric, v) =>
    metric === 'avgRank'
      ? BENCH.sd.rank
      : metric === 'avgRp'
        ? BENCH.sd.rp
        : metric === 'avgKills'
          ? 2.2
          : BENCH.combatSd[metric] ||
            (metric === 'kda' ? v * 0.6 : metric === 'kp' ? 0.25 : Math.sqrt(Math.max(v, 0.01) * (1 - Math.min(v, 0.99))));
  // metric: winRate·top3Rate·avgRank·avgKills(선수 분포), avgRp(0 기준), early(티어 평균 기준), plusRate(손익분기 기대 기준)
  function grade(metric, value, n, ctx = {}) {
    if (value == null || n < 10) return null;
    const err = sdOf(metric, value) / Math.sqrt(n);
    const levelAt = v => {
      if (BENCH.players[metric]) return levelByDist(v, BENCH.players[metric], metric === 'avgRank');
      if (metric === 'avgRp') return levelByDelta(v, [5, 15]);
      if (metric === 'early') return levelByDelta(ctx.tierEarly - v, [0.04, 0.08]);
      if (metric === 'plusRate') return levelByDelta(v - ctx.expected, [0.05, 0.1]);
      // 전투: ctx.base = 같은 티어 평균. 데스는 적을수록 좋음, 킬 관여율은 차이(%p), 나머지는 비율
      if (metric === 'kp') return levelByDelta(v - ctx.base, BENCH.combatSteps.kp);
      if (BENCH.combatSteps[metric])
        return levelByDelta(metric === 'deaths' ? 1 - v / ctx.base : v / ctx.base - 1, BENCH.combatSteps[metric]);
      return 2;
    };
    const level = levelAt(value);
    const sure = n >= 50 && levelAt(value - err) === level && levelAt(value + err) === level;
    return { level, label: LEVELS[level], sure, err };
  }

  // ---- 판 하나 풀어 보기: 게임 안 RP = 등수 점수 + 킬 점수(제거·빈사·브레이크) + 기타
  const rankIdx = g => Math.min(Math.max((g.gameRank || 8) - 1, 0), 7);
  // 재료 칸이 하나라도 없는 옛 경기는 null(0이 아니라 모름). 그 몫은 기타에 들어간다
  function killPtsOf(g) {
    if (g.teamElim == null || g.teamDownCanEliminate == null || g.teamDownCanNotEliminate == null || g.breakCount == null) return null;
    const i = rankIdx(g);
    return (
      BENCH.elimPts[i] * g.teamElim +
      BENCH.elimPts[i] * 0.5 * g.teamDownCanEliminate +
      BENCH.day1DownPts[i] * g.teamDownCanNotEliminate +
      BENCH.breakPts * g.breakCount
    );
  }
  function explain(g) {
    const rank = BENCH.rankPts[rankIdx(g)];
    const kill = killPtsOf(g);
    const inGame = g.rpGain ?? g.rpChange - (g.entryCost || 0);
    return {
      rank,
      kill,
      other: inGame - rank - (kill || 0),
      inGame,
      entry: g.entryCost || 0,
      total: g.rpChange
    };
  }
  // 여러 판 평균과, 같은 티어 선수의 평균(실측)
  function decompose(G, tierName) {
    const E = G.map(explain),
      tb = tierBench(tierName);
    const avg = k => mean(E.map(e => e[k]));
    const known = E.filter(e => e.kill != null);
    // 킬 점수 재료가 있는 판이 80% 미만이면 비교하지 않는다 (없는 판은 0이 아니라 모름)
    const kill = known.length >= E.length * 0.8 ? mean(known.map(e => e.kill)) : null;
    // 기타: 킬 점수를 보여 줄 때는 재료가 없는 판의 킬 점수를 아는 판 평균으로 채우고, 보여 주지 않을 때는 킬 점수를 모두 기타에 넣는다.
    // 그래야 등수 점수 + 킬 점수 + 기타가 게임 안 RP 평균과 맞는다
    const other = mean(E.map(e => e.inGame - e.rank - (kill == null ? 0 : (e.kill ?? kill))));
    const rankAvg = mean(BENCH.rankPts);
    return {
      mine: { rank: avg('rank'), kill, other, entry: avg('entry'), total: avg('total') },
      tier: {
        rank: rankAvg,
        // 같은 티어 평균 킬 점수 = 등수별 평균 RP 변화의 평균 + 입장료 − 등수 점수 평균.
        // 측정값에서 거꾸로 구한 것이라 기타(1등 +10 등, 낮은 RP의 배율)가 섞여 있다
        kill: kill == null ? null : mean(tb.rankNet) + tb.entry - rankAvg,
        entry: -tb.entry
      }
    };
  }

  // ---- 등수 분포와 "이렇게 바뀌면" 계산
  const rankDist = G => {
    const c = Array(8).fill(0);
    G.forEach(g => {
      if (g.gameRank >= 1 && g.gameRank <= 8) c[g.gameRank - 1]++;
    });
    const n = c.reduce((a, b) => a + b, 0) || 1;
    return c.map(x => x / n);
  };
  const expectedRp = (p, tb) => p.reduce((s, x, i) => s + x * tb.rankNet[i], 0);
  // p1: 1등, p23: 2·3등, p78: 7·8등 비율(0~1). 4~6등은 나머지를 원래 비율대로 나눈다
  function reshape(base, p1, p23, p78) {
    const mid = base[3] + base[4] + base[5] || 1,
      rest = Math.max(0, 1 - p1 - p23 - p78);
    const b23 = base[1] + base[2] || 1,
      b78 = base[6] + base[7] || 1;
    return [
      p1,
      (p23 * base[1]) / b23,
      (p23 * base[2]) / b23,
      (rest * base[3]) / mid,
      (rest * base[4]) / mid,
      (rest * base[5]) / mid,
      (p78 * base[6]) / b78,
      (p78 * base[7]) / b78
    ];
  }

  // ---- 진단: 묶음마다 "이 묶음을 평소처럼 했다면 판당 RP가 얼마나 달라지나"
  // 차이 = 나머지 평균 − 묶음 평균, 효과 = 묶음 비중 × 차이. 우연 범위(표준오차)보다 작은 차이는 버린다.
  function candidates(G) {
    const out = [];
    const add = (type, key, label, filter, extra = {}) => out.push(Object.assign({ type, key, label, filter }, extra));
    add('time', 'late', '새벽 1시 이후에 시작한 판', g => g.hour >= 1 && g.hour < 6, { action: '1시가 넘으면 그날은 끝내기' });
    // 하루 N판째 이후 (같은 날 안의 순서)
    const order = new Map(),
      days = new Map();
    G.forEach(g => {
      const d = days.get(g.day) || 0;
      days.set(g.day, d + 1);
      order.set(g.gameId, d + 1);
    });
    [6, 8].forEach(k =>
      add('session', 'from' + k, `하루 ${k}판째 이후`, g => order.get(g.gameId) >= k, { action: `하루 ${k - 1}판에서 멈추기` })
    );
    const uniq = f => [...new Set(G.map(f).filter(Boolean))];
    uniq(g => g.startAreaName).forEach(a => add('area', 'a:' + a, `${a} 시작`, g => g.startAreaName === a, { area: a }));
    uniq(g => g.charName).forEach(c =>
      add('char', 'c:' + c, c, g => g.charName === c, { char: c, charCode: (G.find(g => g.charName === c) || {}).characterNum })
    );
    uniq(g => (g.charName && g.startAreaName ? g.charName + '|' + g.startAreaName : null)).forEach(k => {
      const [c, a] = k.split('|');
      add('charArea', 'ca:' + k, `${josa(c, '으로로')} ${a} 시작`, g => g.charName === c && g.startAreaName === a, {
        char: c,
        area: a,
        charCode: (G.find(g => g.charName === c) || {}).characterNum
      });
    });
    add(
      'lobby',
      'lobbyHard',
      '로비가 우리 팀보다 200 이상 셀 때',
      g => g.teamAvgRp != null && g.lobbyAvgRp != null && g.teamAvgRp - g.lobbyAvgRp <= -200,
      { unavoidable: true, action: '킬보다 생존 우선, 4등 안을 목표로' }
    );
    return out;
  }
  // 정규분포에서 위쪽 꼬리 확률이 p인 값 (Abramowitz-Stegun 26.2.23, 오차 0.0005 이내)
  const zUpper = p => {
    const t = Math.sqrt(-2 * Math.log(p));
    return t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (1 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t * t * t);
  };
  // 묶음 수십 개를 한꺼번에 비교하면 운으로 나빠 보이는 묶음이 섞인다(다중 비교).
  // 그래서 보여 주는 문턱은 t ≥ 1.5, '확실'은 비교한 묶음 수로 나눈 엄격한 문턱(본페로니, 전체 10%)을 넘을 때만 붙인다.
  // 선수 220명 기록(2026-12)에서 앞 절반의 1순위 나쁜 묶음 35건은 앞 31.0 RP → 뒤 절반 −1.6 RP로 재현되지 않았고 '확실'은 0건이었다.
  // 그래서 홈 '오늘의 한 줄'과 전략 '이번 주 과제'는 '확실'만 쓰고, "고치면 판당 +x" 같은 예측은 보여 주지 않는다.
  const SHOW_T = 1.5,
    FAMILY_ALPHA = 0.1;
  function diagnose(G, opts = {}) {
    const minN = opts.minN || 10;
    const all = G.map(g => g.rpChange),
      n = all.length;
    if (n < 40) return { losses: [], strengths: [], n, tooFew: true };
    const tested = [];
    candidates(G).forEach(c => {
      const A = [],
        B = [];
      G.forEach(g => (c.filter(g) ? A : B).push(g.rpChange));
      if (A.length < minN || B.length < minN) return;
      const ma = mean(A),
        mb = mean(B),
        diff = mb - ma;
      const se = Math.sqrt(variance(A) / A.length + variance(B) / B.length);
      tested.push({ c, A, ma, mb, diff, t: se ? Math.abs(diff) / se : 0 });
    });
    const sureT = zUpper(FAMILY_ALPHA / 2 / Math.max(1, tested.length));
    const res = tested
      .filter(x => x.t >= SHOW_T)
      .map(({ c, A, ma, mb, diff, t }) => {
        const share = A.length / n;
        return Object.assign({}, c, {
          n: A.length,
          share,
          groupAvg: ma,
          restAvg: mb,
          diff,
          impact: share * Math.abs(diff),
          sure: t >= sureT && A.length >= 30,
          t,
          games: G.filter(c.filter)
        });
      });
    // '확실'이 먼저, 그다음 효과가 큰 순. 겹치는 묶음은 앞선 쪽 하나만 (예: "하루 6판째 이후"와 "8판째 이후", "재키"와 "재키로 주택가 시작")
    const pick = list => {
      const chosen = [];
      list
        .sort((a, b) => b.sure - a.sure || b.impact - a.impact)
        .forEach(r => {
          const clash = chosen.some(
            c =>
              (c.type === r.type && r.type === 'session') ||
              (c.char && r.char === c.char) ||
              (c.area && r.area === c.area && (c.type === 'area' || r.type === 'area'))
          );
          if (!clash && chosen.length < 3) chosen.push(r);
        });
      return chosen;
    };
    const losses = pick(res.filter(r => r.diff > 0)),
      strengths = pick(res.filter(r => r.diff < 0));
    // 지역·캐릭터 처방: 같은 종류에서 가장 좋은 대안을 붙인다
    const bestOf = (type, except) => res.filter(r => r.type === type && r.diff < 0 && r.key !== except).sort((a, b) => a.diff - b.diff)[0];
    losses.forEach(r => {
      if (r.action) return;
      if (r.type === 'area') {
        const b = bestOf('area', r.key);
        r.action = b ? `${r.area} 대신 ${b.area}에서 시작 (그곳은 판당 ${sign(b.groupAvg)})` : `${r.area} 시작을 줄이기`;
      } else if (r.type === 'char') r.action = `${josa(r.char, '은는')} 잠시 쉬고 주력으로 하기`;
      else if (r.type === 'charArea') r.action = `${r.char}일 때는 ${r.area} 말고 다른 곳에서 시작`;
    });
    strengths.forEach(r => {
      r.action =
        r.type === 'char'
          ? `${josa(r.char, '을를')} 주력으로 유지`
          : r.type === 'area'
            ? `${r.area} 시작을 우선`
            : r.type === 'session'
              ? '길게 해도 흔들리지 않음. 판수를 억지로 줄일 필요 없음'
              : '계속 유지';
    });
    return { losses, strengths, n, tested: tested.length, sureT };
  }
  // 한국어 조사: 앞말 끝 글자의 받침에 맞춰 붙인다. josa('미스릴', '은는') → '미스릴은', josa('현우', '으로로') → '현우로'
  // 끝의 괄호·따옴표는 건너뛰고 읽는다("에스텔 (도끼)" → 도끼). 숫자는 읽는 소리로, 영문 등 알 수 없으면 "이(가)"처럼 둘 다 쓴다.
  const DIGIT_FINAL = { 0: 21, 1: 8, 2: 0, 3: 16, 4: 0, 5: 0, 6: 1, 7: 8, 8: 8, 9: 0 };
  function josa(word, pair) {
    const w = String(word == null ? '' : word),
      m = w.match(/([가-힣0-9A-Za-z])[\s)\]}'"’”·.]*$/);
    const [a, b] = pair === '으로로' ? ['으로', '로'] : [pair[0], pair[1]];
    let fin = null;
    if (m && /[가-힣]/.test(m[1])) fin = (m[1].charCodeAt(0) - 0xac00) % 28;
    else if (m && /[0-9]/.test(m[1])) fin = DIGIT_FINAL[m[1]];
    if (fin == null) return w + `${a}(${b})`;
    if (pair === '으로로') return w + (fin === 0 || fin === 8 ? b : a); // ㄹ 받침은 '로'
    return w + (fin ? a : b);
  }
  const sign = (x, d = 0) => (x == null ? '-' : (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x).toFixed(d));

  // 이번 주(월~일) 과제를 지켰는지: 그날 그 묶음에 들어가는 판이 없으면 지킨 날
  function weekTrack(G, filter, now = new Date()) {
    const day = d => d.toLocaleDateString('sv-SE');
    const monday = new Date(now);
    monday.setHours(0, 0, 0, 0);
    monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7));
    return ['월', '화', '수', '목', '금', '토', '일'].map((name, i) => {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      const key = day(d),
        L = G.filter(g => g.day === key);
      const future = d > now;
      return { name, played: L.length, kept: L.length && !future ? !L.some(filter) : null, future };
    });
  }

  return {
    BENCH,
    LEVELS,
    tierBench,
    tierCombat,
    breakEvenRank,
    lobbyExpect,
    grade,
    explain,
    decompose,
    rankDist,
    expectedRp,
    reshape,
    diagnose,
    weekTrack,
    sign,
    josa
  };
})();
