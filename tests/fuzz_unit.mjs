// 무작위 입력 시험: 경기 변환(er-api.js)과 분석(analysis.js). 실행: node tests/fuzz_unit.mjs [반복 수] [시드]
import fs from 'node:fs';
import vm from 'node:vm';
import { DATA_V, listFields, normGame, listPatch, extractPlayers, attachDetail } from '../worker/src/er-api.js';

const N = Number(process.argv[2] || 3000);
let seed = Number(process.argv[3] || 12345) * 7919 + 1;
const rnd = () => {
  seed = (seed * 1103515245 + 12345) % 2147483648;
  return seed / 2147483648;
};
const pick = a => a[Math.floor(rnd() * a.length)];
const int = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const fails = [];
const fail = (what, input, extra) => {
  if (fails.length < 20) fails.push({ what, input: JSON.stringify(input).slice(0, 300), extra });
};

const weird = () => pick([undefined, null, 0, -1, 1.5, '', '12', 'abc', NaN, [], {}, true, false, '9'.repeat(20)]);
const maybe = v => (rnd() < 0.15 ? weird() : rnd() < 0.1 ? undefined : v);
const killMap = () => {
  const o = {};
  for (let i = 0; i < int(0, 4); i++) o[int(1, 90)] = int(1, 3);
  return pick([JSON.stringify(o), o, '{broken', '', null, undefined, 5]);
};
function randRow() {
  const mode = pick([2, 3, 3, 3, 6, 8, undefined]);
  const before = int(0, 9000),
    gain = int(-20, 200),
    cost = -int(0, 90);
  return {
    gameId: maybe(int(1, 9e7)),
    matchingMode: mode,
    matchingTeamMode: maybe(3),
    seasonId: maybe(pick([0, 41, 39])),
    startDtm: maybe(pick(['2026-11-12T19:29:31.031+0900', '2026-01-01T00:00:00', '', 'garbage'])),
    characterNum: maybe(int(1, 92)),
    gameRank: maybe(int(1, 8)),
    playerKill: maybe(int(0, 15)),
    playerAssistant: maybe(int(0, 15)),
    playerDeaths: maybe(int(0, 8)),
    teamKill: maybe(int(0, 30)),
    damageToPlayer: maybe(int(0, 60000)),
    damageFromPlayer: maybe(int(0, 60000)),
    damageToMonster: maybe(int(0, 90000)),
    playTime: maybe(int(0, 2000)),
    duration: maybe(int(0, 2000)),
    placeOfStart: maybe(pick(['60', 60, '', 'x', null])),
    deathsPhaseOne: maybe(int(0, 3)),
    deathsPhaseTwo: maybe(int(0, 3)),
    deathsPhaseThree: maybe(int(0, 3)),
    killsPhaseOne: maybe(int(0, 3)),
    mmrBefore: maybe(before),
    mmrAfter: maybe(before + gain + cost),
    rankPoint: maybe(before + gain + cost),
    mmrGainInGame: maybe(gain),
    mmrLossEntryCost: maybe(cost),
    gambit: maybe(rnd() < 0.1),
    mmrGainGambit: maybe(int(-50, 300)),
    mmrAvg: maybe(int(0, 9000)),
    bestWeapon: maybe(int(1, 25)),
    bestWeaponLevel: maybe(int(1, 20)),
    traitFirstCore: maybe(7100501),
    traitFirstSub: maybe([7110101, 7111201]),
    traitSecondSub: maybe([7211401]),
    tacticalSkillGroup: maybe(pick([30, 70, 160])),
    routeIdOfStart: maybe(int(0, 99999)),
    deathDetails: killMap(),
    killDetails: killMap(),
    viewContribution: maybe(int(0, 90)),
    totalGainVFCredit: maybe(int(0, 3000)),
    crGetAnimal: maybe(int(0, 500)),
    teamElimination: maybe(int(0, 5)),
    clutchCount: maybe(int(0, 2)),
    terminateCount: maybe(int(0, 2)),
    teamNumber: maybe(int(1, 8)),
    nickname: maybe(pick(['돛대', 'a"b', 'x\\y', '😀', ''])),
    preMade: maybe(int(1, 3)),
    premadeMatchingType: maybe(int(0, 2)),
    victory: maybe(int(0, 1))
  };
}

// 1) 경기 변환
const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
for (let i = 0; i < N; i++) {
  const g = randRow();
  let f, n, p;
  try {
    f = listFields(g);
    n = normGame(g);
    p = JSON.parse(listPatch(g));
  } catch (e) {
    fail('listFields 예외', g, e.message);
    continue;
  }
  if (typeof f.rpChange !== 'number' || !Number.isFinite(f.rpChange)) fail('rpChange가 숫자가 아님', g, f.rpChange);
  if (g.matchingMode !== 6 && [f.d1, f.d2, f.d3, f.k1, f.k2, f.k3].some(x => x !== null)) fail('코발트가 아닌데 페이즈 값', g);
  if (f.killers !== null && !isObj(f.killers)) fail('killers 형식', g, f.killers);
  if (!Array.isArray(f.subs)) fail('subs 배열 아님', g);
  if (typeof f.surviveMin !== 'number' || Number.isNaN(f.surviveMin)) fail('surviveMin NaN', g, f.surviveMin);
  if (n.mate1 !== '' || n.teamAvgRp !== null) fail('normGame 상세 기본값', g);
  if (p.killerChar !== null || p.deathArea !== null || 'mate1' in p) fail('listPatch 내용', g, p);
  const s = JSON.stringify(n);
  if (JSON.parse(s).v !== DATA_V) fail('직렬화', g);
  if (f.gearAvg !== null && !(typeof f.gearAvg === 'number' && Number.isFinite(f.gearAvg))) fail('gearAvg 형식', g, f.gearAvg);
  if (Number.isFinite(g.mmrAfter) && Number.isFinite(g.mmrBefore) && f.rpChange !== g.mmrAfter - g.mmrBefore)
    fail('RP 변화 = 전후 차이', g, f.rpChange);
}

// 2) 상세 정규식 추출 = 실제 JSON 해석과 같아야 한다
const nickChars = ['a', '가', '"', '\\', '/', '\n', '\t', '😀', ' ', 'é', '\u0001'];
for (let i = 0; i < N / 3; i++) {
  const players = Array.from({ length: int(1, 24) }, () => {
    const o = {
      nickname: Array.from({ length: int(0, 8) }, () => pick(nickChars)).join(''),
      teamNumber: int(1, 8),
      characterNum: int(1, 92)
    };
    if (rnd() < 0.8) o.rankPoint = int(0, 9000);
    if (rnd() < 0.5) o.equipment = { 0: int(1, 9e5) }; // 중첩 객체
    if (rnd() < 0.5) o.creditSource = { KillChicken: rnd() * 30 };
    return o;
  });
  const text = JSON.stringify({ code: 200, message: 'Success', userGames: players }, null, rnd() < 0.5 ? 1 : 0).replace(
    /":/g,
    rnd() < 0.5 ? '": ' : '":'
  );
  let got;
  try {
    got = extractPlayers(text);
  } catch (e) {
    fail('extractPlayers 예외', players, e.message);
    continue;
  }
  if (got.length !== players.length) {
    fail('추출 인원 수', players.length, got.length);
    continue;
  }
  players.forEach((pl, k) => {
    const q = got[k];
    if (
      q.nickname !== pl.nickname ||
      q.teamNumber !== pl.teamNumber ||
      q.characterNum !== pl.characterNum ||
      (q.rankPoint ?? null) !== (pl.rankPoint ?? null)
    )
      fail('추출 값 불일치', pl, q);
  });
  const me = { nickname: players[0].nickname, teamNumber: players[0].teamNumber };
  const n = attachDetail(Object.assign({}, me), got, c => 'C' + c);
  const mates = got.filter(p => p.teamNumber === me.teamNumber && p.nickname !== me.nickname).length;
  if ([n.mate1, n.mate2, n.mate3].filter(Boolean).length !== Math.min(mates, 3)) fail('팀원 수', players, n);
}

// 3) 분석 함수 (브라우저 전역을 흉내 내서 불러온다)
const ctx = {
  window: {
    ERV_NAMES: { characters: { 22: '루크' }, areas: { 60: '고급 주택가' }, weapons: { 3: '방망이' }, traits: {}, tactical: { 70: '초월' } }
  }
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(new URL('../js/analysis.js', import.meta.url), 'utf8') + ';this.Analysis = Analysis;', ctx);
const A = ctx.Analysis;
A.setNames(ctx.window.ERV_NAMES);
const meta = { characters: { 22: { name: 'Luke', ko: '', range: '근접' } }, areas: {} };
const checkSummary = (s, where) => {
  if (!s.n) return;
  for (const k of ['winRate', 'top3Rate', 'earlyRate', 'lateReach'])
    if (s[k] != null && !(s[k] >= 0 && s[k] <= 1)) fail(`${where}.${k} 범위`, s);
  if (s.conv != null && !(s.conv >= 0 && s.conv <= 1)) fail(`${where}.conv 범위`, s);
  for (const k of ['avgRp', 'avgRank', 'avgRpPure', 'kd', 'dmgPerMin', 'avgSurvive'])
    if (s[k] != null && !Number.isFinite(s[k])) fail(`${where}.${k} NaN`, s);
  if (s.avgRank != null && !(s.avgRank >= 1 && s.avgRank <= 24)) fail(`${where}.avgRank 범위`, s.avgRank);
};
// 등수를 모르는 경기는 승리·TOP3로 세지 않는다
const knownRank = g => Number.isInteger(g.gameRank) && g.gameRank >= 1;
for (let i = 0; i < Math.max(30, N / 50); i++) {
  const raw = Array.from({ length: int(0, 120) }, () => {
    const g = normGame(randRow());
    if (rnd() < 0.2) Object.assign(g, { v: undefined, killerChar: 'Blair', d1: 1, killers: undefined }); // 옛 형식 경기
    if (rnd() < 0.3) g.startDtm = `2026-11-${String(int(1, 19)).padStart(2, '0')} ${String(int(0, 23)).padStart(2, '0')}:00:00`;
    return g;
  });
  try {
    const G = A.enrich(raw, meta, [{ id: 41, start: '2026-10-01 00:00:00', end: '2026-12-31 00:00:00' }]);
    checkSummary(A.summary(G), 'summary');
    G.forEach(g => {
      if (!knownRank(g) && (g.win || g.top3)) fail('등수 없는 경기가 TOP3', g.gameRank);
    });
    for (const f of [
      'byCharacter',
      'byCharWeapon',
      'byCore',
      'byTactical',
      'byStartArea',
      'byRange',
      'byWeek',
      'byHour',
      'byRank',
      'byKiller',
      'bySessionIndex',
      'byTeamGap',
      'byLobbyGap',
      'masteryCurve',
      'survivalBuckets'
    ]) {
      const rows = A[f](G);
      rows.forEach(r => checkSummary(r, f));
      if (
        ['byCharacter', 'byWeek', 'byHour', 'byRank'].includes(f) &&
        rows.reduce((s, r) => s + r.n, 0) !== G.filter(g => (f === 'byRank' ? true : true)).length &&
        f !== 'byRank'
      ) {
        const total = rows.reduce((s, r) => s + r.n, 0);
        if (total !== G.length) fail(`${f} 판수 합계`, { total, all: G.length });
      }
    }
    const be = A.breakEven(G);
    if (be.firstLoss != null && !(be.firstLoss >= 1 && be.firstLoss <= 8)) fail('breakEven 범위', be.firstLoss);
    const ss = A.session(G, '2026-11-19');
    if (ss.games.some(g => g.day !== '2026-11-19')) fail('session 날짜', ss.games.length);
    A.recentVsPrev(G);
  } catch (e) {
    fail('분석 예외', raw.slice(0, 2), e.stack.split('\n').slice(0, 3).join(' | '));
  }
}

// ---- 진단(insight.js): 일부러 심은 약점(새벽 판 −40)을 1순위로 찾고, 계산이 맞아떨어지는지
vm.runInContext(fs.readFileSync(new URL('../js/insight.js', import.meta.url), 'utf8') + ';this.Insight = Insight;', ctx);
const I = ctx.Insight;
// 한국어 조사
{
  const cases = [
    ['미스릴', '은는', '미스릴은'],
    ['다이아몬드', '은는', '다이아몬드는'],
    ['플래티넘', '은는', '플래티넘은'],
    ['현우', '으로로', '현우로'],
    ['에스텔', '으로로', '에스텔로'],
    ['일레븐', '으로로', '일레븐으로'],
    ['에스텔 (도끼)', '으로로', '에스텔 (도끼)로'],
    ['근거리', '이가', '근거리가'],
    ['원거리 딜러', '을를', '원거리 딜러를'],
    ['3', '을를', '3을'],
    ['Bob', '이가', 'Bob이(가)']
  ];
  cases.forEach(([w, p, want]) => {
    const got = I.josa(w, p);
    if (got !== want) fail('조사', { w, p, got, want });
  });
}
// 다중 비교: 아무 약점도 심지 않은 무작위 기록에서는 '확실'이 거의 나오지 않아야 한다 (전체 10% 문턱 → 40번 중 많아야 몇 번)
{
  let falseSure = 0;
  for (let rep = 0; rep < 40; rep++) {
    const G = [];
    for (let i = 0; i < 300; i++) {
      const rank = int(1, 8),
        rp = I.BENCH.tiers.diamond.rankNet[rank - 1] + int(-20, 20);
      G.push({
        gameId: i,
        day: `2026-11-${String(1 + (i % 25)).padStart(2, '0')}`,
        hour: int(0, 23),
        gameRank: rank,
        rpChange: rp,
        rpGain: rp + 49,
        entryCost: -49,
        kills: int(0, 8),
        assists: int(0, 8),
        teamElim: int(0, 5),
        startAreaName: pick(['항구', '학교', '숲', '공장', '성당', '호텔']),
        charName: pick(['아야', '재키', '나딘', '현우']),
        characterNum: 1,
        early: rnd() < 0.1,
        top3: rank <= 3,
        win: rank === 1
      });
    }
    const d = I.diagnose(G);
    if (d.losses.concat(d.strengths).some(r => r.sure)) falseSure++;
  }
  if (falseSure > 8) fail('진단: 약점이 없는 기록에서 확실이 너무 자주 나옴 (다중 비교)', falseSure);
}
let diagRuns = 0,
  diagNotFirst = 0;
for (let rep = 0; rep < 20; rep++) {
  try {
    const G = [];
    for (let i = 0; i < 200; i++) {
      const hour = int(0, 23),
        late = hour >= 1 && hour < 6,
        rank = int(1, 8);
      const rp = I.BENCH.tiers.diamond.rankNet[rank - 1] + (late ? -40 : 0) + int(-15, 15);
      G.push({
        gameId: i,
        day: `2026-11-${String(1 + (i % 25)).padStart(2, '0')}`,
        hour,
        gameRank: rank,
        rpChange: rp,
        rpGain: rp + 49,
        entryCost: -49,
        kills: int(0, 8),
        assists: int(0, 8),
        teamElim: int(0, 5),
        startAreaName: pick(['항구', '학교', '숲', '공장']),
        charName: pick(['아야', '재키', '나딘']),
        characterNum: 1,
        early: rnd() < 0.1,
        top3: rank <= 3,
        win: rank === 1
      });
    }
    const d = I.diagnose(G);
    const lateShare = G.filter(g => g.hour >= 1 && g.hour < 6).length / G.length;
    // 심은 약점은 늘 목록에 있어야 하고, 1순위는 대부분(20번 중 16번 이상)이면 된다. 운으로 다른 묶음이 앞설 수 있다
    if (lateShare > 0.12) {
      diagRuns++;
      if (!d.losses.some(x => x.key === 'late'))
        fail(
          '진단: 심은 약점을 못 찾음',
          d.losses.map(x => x.key)
        );
      else if (d.losses[0].key !== 'late') diagNotFirst++;
    }
    d.losses.concat(d.strengths).forEach(r => {
      if (!(r.impact >= 0) || r.n < 10) fail('진단 값 범위', { key: r.key, impact: r.impact, n: r.n });
    });
    const e = I.explain(G[0]);
    if (Math.abs(e.rank + e.combat + (e.elim || 0) + (e.lobby || 0) + e.other - e.inGame) > 1e-9) fail('판 해설 합계', e);
    // 로비 보정: 팀·로비 평균을 알면 나눠서 보이고, 합계는 그대로. 강한 팀일수록 깎인다
    const eL = I.explain(Object.assign({}, G[0], { teamAvgRp: 7600, lobbyAvgRp: 7200 })),
      eW = I.explain(Object.assign({}, G[0], { teamAvgRp: 6800, lobbyAvgRp: 7200 }));
    if (eL.lobby == null || Math.abs(eL.rank + eL.combat + (eL.elim || 0) + eL.lobby + eL.other - eL.inGame) > 1e-9)
      fail('판 해설 합계(로비 보정)', eL);
    if (!(eL.lobby < 0 && eW.lobby > 0)) fail('로비 보정 방향', [eL.lobby, eW.lobby]);
    const p = I.reshape(I.rankDist(G), 0.2, 0.25, 0.2);
    if (Math.abs(p.reduce((a, b) => a + b, 0) - 1) > 1e-9) fail('계산기 비율 합 1 아님', p);
    const gr = I.grade('avgRank', 3.5, 200);
    if (!gr || gr.level !== 4) fail('등급: 평균 3.5등은 매우 좋음', gr);
    // 전투 등급: 티어 평균 대비. 데스는 적을수록 좋음
    const tc = I.tierCombat('다이아몬드');
    const lv = (m, v) => (I.grade(m, v, 300, { base: tc[m] }) || {}).level;
    if (lv('ka', tc.ka * 1.25) !== 4 || lv('ka', tc.ka) !== 2 || lv('ka', tc.ka * 0.75) !== 0)
      fail('등급: 킬+어시 ±25%', [lv('ka', tc.ka * 1.25), lv('ka', tc.ka), lv('ka', tc.ka * 0.75)]);
    if (lv('deaths', tc.deaths * 0.75) !== 4 || lv('deaths', tc.deaths * 1.25) !== 0)
      fail('등급: 데스는 적을수록 좋음', [lv('deaths', tc.deaths * 0.75), lv('deaths', tc.deaths * 1.25)]);
    if (lv('kp', tc.kp + 0.1) !== 4 || lv('kp', tc.kp - 0.05) !== 1)
      fail('등급: 킬 관여율 %p', [lv('kp', tc.kp + 0.1), lv('kp', tc.kp - 0.05)]);
    if (I.grade('kda', 3, 5, { base: tc.kda }) !== null) fail('등급: 10판 미만은 판정 안 함');
    if (lv('dpm', tc.dpm * 1.25) !== 4 || lv('dpm', tc.dpm * 0.85) !== 1)
      fail('등급: 분당 딜', [lv('dpm', tc.dpm * 1.25), lv('dpm', tc.dpm * 0.85)]);
    if (I.grade('top3Rate', 0.4, 5) !== null) fail('등급: 10판 미만은 판정 안 함');
  } catch (e) {
    fail('진단 예외', null, e.stack.split('\n').slice(0, 3).join(' | '));
  }
}
if (diagNotFirst > diagRuns * 0.2) fail('진단: 심은 약점이 1순위가 아닌 경우가 너무 많음', { diagRuns, diagNotFirst });

// ---- 실험체 가이드 맞춤 지침(charguide.js): 일부러 만든 상황에서 맞는 지침이 나오는지
vm.runInContext(fs.readFileSync(new URL('../js/charguide.js', import.meta.url), 'utf8') + ';this.CharGuide = CharGuide;', ctx);
const CG = ctx.CharGuide;
{
  const bench = {
    high: { n: 200, ka: 8, kda: 2.5, dpm: 900, vision: 24, trade: 1.0, deaths: 3, early: 0.08, avgRank: 4.2, win: 0.13, rpIn: 65 }
  };
  const c = {
    n: 800,
    arch: 'carry',
    bench,
    drivers: [
      { key: 'dpm:toKA', r: 0.55 },
      { key: 'trade:toRank', r: 0.36 },
      { key: 'd1:toRank', r: -0.1 },
      { key: 'k1:toRank', r: 0.02 }
    ],
    cores: [
      { code: 1, n: 500, share: 0.6, avgRank: 4.4, rankDiff: 0.4, sure: 2 },
      { code: 2, n: 300, share: 0.4, avgRank: 3.9, rankDiff: -0.5, sure: 2 }
    ],
    weapons: [],
    tactical: [],
    areas: []
  };
  const game = o =>
    Object.assign(
      {
        gameRank: 4,
        kills: 4,
        assists: 4,
        deaths: 3,
        surviveMin: 18,
        dmgDealt: 16200,
        dmgTaken: 16000,
        vision: 24,
        early: false,
        core: 1,
        mode: 3
      },
      o
    );
  const names = () => null;
  // 초반 탈락 많음 + 분당 딜 낮음 + 나쁜 코어 주로 씀 + 좋은 코어 안 씀
  const bad = Array.from({ length: 30 }, (_, i) => game({ early: i < 9, dmgDealt: 9000 }));
  const t = CG.tips(c, bad, 6000, names)
    .tips.map(x => x.title)
    .join(' / ');
  ['초반 탈락', '분당 딜', '코어 특성 추천: 특성 2', '코어 특성 점검: 특성 1'].forEach(w => {
    if (!t.includes(w)) fail('가이드: 지침 빠짐 ' + w, t);
  });
  // 잘하는 사람은 경고 없이 "나은 것"
  const good = Array.from({ length: 30 }, () => game({ kills: 7, assists: 5, dmgDealt: 22000, core: 2 }));
  const r = CG.tips(c, good, 6000, names).tips;
  if (r.some(x => x.level === 'warn') || !r.some(x => x.level === 'good'))
    fail(
      '가이드: 잘하는 경우',
      r.map(x => x.title)
    );
  // 판수가 적으면 비교하지 않음
  if (CG.tips(c, bad.slice(0, 3), 6000, names).tips[0].level !== 'info') fail('가이드: 5판 미만');
  // 플레이 리포트: 초반에 자주 죽고 교환비가 낮은 사람 → 스타일·할 일에 그게 나오고, 음전 결론
  const st = o =>
    Object.assign(
      {
        dpm: 900,
        kpm: 0.4,
        k1: 0.4,
        d1: 0.5,
        killShare: 0.37,
        mpm: 4000,
        vpm: 1.2,
        kp: 0.75,
        early: 0.1,
        mins: 18,
        trade: 1.4,
        rankPts: 21,
        killPts: 6.5,
        astPts: 11,
        elimPts: 23,
        entry: -50,
        net: 11,
        n: 500
      },
      o
    );
  c.play = {
    high: {
      all: st({}),
      plus: st({ d1: 0.4, trade: 1.6, kpm: 0.47 }),
      minus: st({ d1: 0.6, trade: 1.2, kpm: 0.33 }),
      plusRate: 0.44,
      sd: { dpm: 360, kpm: 0.2, k1: 0.65, d1: 0.6, killShare: 0.23, mpm: 1300, vpm: 0.5, kp: 0.2, early: 0.3, mins: 6, trade: 0.46 }
    }
  };
  const weak = Array.from({ length: 30 }, (_, i) =>
    game({
      d1: 1,
      k1: 0,
      dmgDealt: 9000,
      dmgTaken: 14000,
      kills: 2,
      assists: 3,
      gameRank: 6,
      rpChange: -40,
      entryCost: -50,
      teamElim: 2,
      monsterDmg: 70000
    })
  );
  const rep = CG.report(c, weak, 6000, '가');
  if (!rep.verdict || rep.verdict.net >= 0) fail('리포트: 음전 결론', rep.verdict);
  const sk = (rep.style || []).map(x => x.k);
  if (!sk.includes('d1') || !sk.includes('trade')) fail('리포트: 스타일에 초반 데스·교환비', sk);
  const ak = (rep.actions || []).map(x => x.k);
  if (!ak.includes('d1') || !ak.includes('trade')) fail('리포트: 할 일에 초반 데스·교환비', ak);
  if (CG.report(c, weak.slice(0, 3), 6000, '가').verdict) fail('리포트: 5판 미만은 결론 없음');
  if (CG.bandOf(2000) !== 'low' || CG.bandOf(3000) !== 'mid' || CG.bandOf(7000) !== 'high') fail('가이드: 티어 구간');
  if (CG.benchFor(c, 'low').band !== 'high') fail('가이드: 없는 구간은 가까운 구간으로');
}

// ---- 플레이 습관(CharGuide.habits): 심은 약점은 찾고, 평균대로 한 기록에서는 거의 짚지 않아야 한다
{
  const W = { early: 0.106, kpm: 0.444, dpm: 792, trade: 0.73, mpm: 4084, gear: 0 };
  const curve = Array.from({ length: 31 }, (_, m) => (m < 3 ? null : Math.min(5.4, 3.6 + m * 0.08)));
  const U = () => 0.6 + rnd() * 0.8; // 평균 1
  const game = (i, o = {}) => {
    const surviveMin = 12 + rnd() * 12,
      early = rnd() < (o.early ?? W.early) ? 1 : 0;
    const ka = Math.max(0, Math.round(W.kpm * (o.kpm || 1) * surviveMin * U() * 4) / 4);
    const dmgDealt = W.dpm * (o.dpm || 1) * surviveMin * U();
    return {
      gameId: i,
      startDtm: '2026-11-01 10:00:00',
      characterNum: 1,
      weapon: 1,
      early,
      kills: ka / 2,
      assists: ka / 2,
      surviveMin,
      dmgDealt,
      dmgTaken: dmgDealt / (W.trade * (o.trade || 1) * U()),
      monsterDmg: W.mpm * (o.mpm || 1) * surviveMin * U(),
      gearAvg: curve[Math.floor(surviveMin)] + (o.gear || 0) + (rnd() - 0.5) * 0.8
    };
  };
  // 기준표: 같은 생성기로 만든 큰 표본의 판당 평균 (습관 정의와 똑같이 잰다). RP 오른 판이 모든 습관에서 0.5 표준편차 낫다고 둔다
  const ref = Array.from({ length: 6000 }, (_, i) => game(i));
  const all = {},
    sd = {},
    plus = {},
    minus = {};
  const ctx = { curve };
  CG.HABITS.forEach(h => {
    const xs = ref.map(g => h.x(g, ctx)).filter(x => x != null && Number.isFinite(x));
    const m = xs.reduce((t, x) => t + x, 0) / xs.length;
    all[h.key] = m;
    sd[h.key] = Math.sqrt(xs.reduce((t, x) => t + (x - m) ** 2, 0) / xs.length);
    const dir = h.lowerBetter ? -1 : 1;
    plus[h.key] = m + dir * 0.25 * sd[h.key];
    minus[h.key] = m - dir * 0.25 * sd[h.key];
  });
  const D = { gearCurve: { high: curve }, chars: { 1: { all: { play: { high: { all, sd, plus, minus } } }, weapons: {}, thin: {} } } };
  const run = o =>
    CG.habits(
      Array.from({ length: 30 }, (_, i) => game(i, o)),
      7000,
      D
    );
  if (CG.habits([game(0, { early: 0.9 })], 7000, D).length) fail('습관: 15판 미만은 짚지 않음');
  if (
    CG.habits(
      Array.from({ length: 30 }, (_, i) => game(i)),
      7000,
      { chars: {} }
    ).length
  )
    fail('습관: 가이드에 없는 캐릭터는 건너뜀');
  const plant = {
    early: { early: 0.5 },
    kpm: { kpm: 0.55 },
    dpm: { dpm: 0.6 },
    trade: { trade: 0.6 },
    mpm: { mpm: 0.6 },
    gear: { gear: -0.45 }
  };
  Object.entries(plant).forEach(([key, o]) => {
    let first = 0;
    for (let rep = 0; rep < 30; rep++) {
      const r = run(o);
      if (r[0] && r[0].key === key) first++;
      if (r[0] && (r[0].recent.length !== 10 || r[0].kept !== r[0].recent.filter(x => x.ok).length)) fail('습관: 최근 10판', r[0].key);
    }
    if (first < 24) fail('습관: 심은 약점을 1순위로 못 찾음 ' + key, { first });
  });
  // 습관마다 표본에서 확인한 등수 관계(weight)가 있어야 한다
  if (CG.HABITS.some(h => !(h.weight > 0))) fail('습관: 관계 확인 안 된 습관이 있음');
  // 설계상 잘못 짚을 확률은 5% 안팎. 200번 중 9%를 넘으면 문턱이 잘못된 것
  let noise = 0;
  for (let rep = 0; rep < 200; rep++) if (run({}).length) noise++;
  if (noise > 18) fail('습관: 평균대로 한 기록에서 너무 자주 짚음', { noise });

  // ---- 상황: 앞서다 역전 (CharGuide.comeback)
  // 30판 중 앞선 판(lead10 1~2) 8판. lostN판은 5위 이하, 그 판들에만 o를 심는다
  const cbRun = (lostN, o = {}, extra = {}) =>
    CG.comeback(
      Array.from({ length: 30 }, (_, i) => {
        const lead = i % 4 === 0 ? (i % 8 === 0 ? 1 : 2) : i % 5 === 0 ? null : 4; // null = 상세 없음
        const lostGame = lead <= 2 && i / 4 < lostN;
        const g = game(i, lostGame ? o : {});
        return Object.assign(g, { lead10: lead, gameRank: lostGame ? 6 : lead != null && lead <= 2 ? 2 : 4 }, extra);
      }),
      7000,
      D
    );
  if (cbRun(1)) fail('역전: 역전당한 판이 1판이면 짚지 않음');
  if (cbRun(2)) fail('역전: 같은 구간 보통 비율(35%) 이하면 짚지 않음');
  if (cbRun(6, {}, { surviveMin: 8 })) fail('역전: 10분 전에 끝난 판은 앞선 판으로 세지 않음');
  const plantCb = { gear: { gear: -0.6 }, kpm: { kpm: 0.5 }, mpm: { mpm: 0.5 } };
  Object.entries(plantCb).forEach(([key, o]) => {
    let hit = 0;
    for (let rep = 0; rep < 30; rep++) {
      const r = cbRun(5, o);
      if (!r || r.leads !== 8 || r.lost !== 5) fail('역전: 앞선 판·역전 판 수', r && { leads: r.leads, lost: r.lost });
      if (r && r.cause && r.cause.key === key) hit++;
      if (r && r.kept !== r.recent.filter(x => x.ok).length) fail('역전: 최근 점 수');
    }
    if (hit < 22) fail('역전: 심은 원인을 못 찾음 ' + key, { hit });
  });
  // 원인을 심지 않으면 일반 처방 (설계상 잘못 짚을 확률 5% 안팎)
  let cbNoise = 0;
  for (let rep = 0; rep < 100; rep++) if (cbRun(5).cause) cbNoise++;
  if (cbNoise > 12) fail('역전: 원인 없는 기록에서 원인을 너무 자주 짚음', { cbNoise });
}

console.log(fails.length ? `실패 ${fails.length}건` : `통과: 변환 ${N}회, 추출 ${Math.floor(N / 3)}회, 분석 ${Math.max(30, N / 50)}회`);
fails.forEach(f => console.log('-', f.what, '|', f.extra !== undefined ? JSON.stringify(f.extra).slice(0, 200) : '', '|', f.input));
process.exit(fails.length ? 1 : 0);
