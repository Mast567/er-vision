import { sleep, toInt } from './util.js';

export class BudgetError extends Error {
  constructor() {
    super('이번 실행의 호출 예산을 다 썼습니다');
    this.budget = true;
  }
}

// 게임 API: 키 하나에 초당 10회 제한(Personal). 요청 사이 간격은 SLEEP_MS. 한 실행에서 보낼 수 있는 요청 수(cap)를 넘기면 BudgetError로 멈추고 다음 실행이 이어 받는다.
export class ErApi {
  constructor(env, cap) {
    this.env = env;
    this.base = env.API_BASE || 'https://open-api.bser.io';
    this.gap = toInt(env.SLEEP_MS, 400);
    this.left = cap;
    this.last = 0;
  }
  async raw(url, headers) {
    if (this.left <= 0) throw new BudgetError();
    for (let attempt = 0; attempt < 3; attempt++) {
      const wait = this.last + this.gap - Date.now();
      if (wait > 0) await sleep(wait);
      this.left--;
      this.last = Date.now();
      const r = await fetch(url, { headers });
      if (r.status === 429) {
        const after = Number(r.headers.get('Retry-After'));
        await sleep(
          Math.min(
            r.headers.get('Retry-After') !== null && Number.isFinite(after) && after >= 0 ? Math.max(after * 1000, 500) : 3000,
            10000
          )
        );
        if (this.left <= 0) throw new BudgetError();
        continue;
      }
      return r;
    }
    const e = new Error('게임 API 요청이 너무 많습니다(429). 잠시 뒤 다시 시도하세요.');
    e.status = 429;
    throw e;
  }
  async text(path) {
    const r = await this.raw(this.base + path, { 'x-api-key': this.env.ER_API_KEY || '', accept: 'application/json' });
    if (!r.ok) {
      const e = new Error(`게임 API 오류 ${r.status} : ${path}`);
      e.status = r.status;
      throw e;
    }
    return r.text();
  }
  async get(path) {
    const j = JSON.parse(await this.text(path));
    if (j.code !== 200) {
      const e = new Error(`게임 API 응답 ${j.code} ${j.message} : ${path}`);
      e.apiCode = j.code;
      throw e;
    }
    return j;
  }
  // 경기 상세는 한 판에 약 190KB라 전체를 JSON.parse 하면 CPU 한도(10ms)를 넘는다. 필요한 칸만 정규식으로 뽑는다.
  async players(gameId) {
    const t = await this.text(`/v1/games/${gameId}`);
    const head = t.slice(0, 40).match(/"code"\s*:\s*(\d+)/);
    if (head && head[1] !== '200') return [];
    return extractPlayers(t);
  }
}

// 실제 API는 콜론 뒤에 공백을 둔다
const PLAYER_RE =
  /"(nickname|teamNumber|characterNum|rankPoint|playTime|totalTKPerMin)"\s*:\s*(?:"((?:[^"\\]|\\.)*)"|(-?\d+(?:\.\d+)?)|\[([^\]]*)\])/g;
export function extractPlayers(text) {
  const out = [];
  let cur = null,
    m;
  PLAYER_RE.lastIndex = 0;
  while ((m = PLAYER_RE.exec(text))) {
    if (m[1] === 'nickname') {
      cur = { nickname: JSON.parse('"' + (m[2] || '') + '"') };
      out.push(cur);
    } else if (cur && m[3] !== undefined) cur[m[1]] = Number(m[3]);
    else if (cur && m[1] === 'totalTKPerMin' && m[4] !== undefined) {
      // 분마다 쌓인 팀 킬. 10분 값만 남긴다
      const v = m[4].split(',')[9];
      cur.tk10 = v !== undefined && /^\s*\d+\s*$/.test(v) ? Number(v) : null;
    }
  }
  return out;
}

const num = v => {
  const s = String(v ?? '');
  return /^\d+$/.test(s) ? Number(s) : null;
};
const avg = arr => {
  const a = arr.filter(x => typeof x === 'number');
  return a.length ? Math.round(a.reduce((s, x) => s + x, 0) / a.length) : null;
};

export const DATA_V = 3; // 경기 모양이 바뀌면 올린다. 낮은 버전의 경기는 목록을 다시 받아 채운다.
// API 값이 숫자가 아니어도(문자열·빈 값) 계산이 오염되지 않게 한다
const toNum = v =>
  typeof v === 'number' ? (Number.isFinite(v) ? v : null) : typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v.trim()) ? Number(v) : null;
const z = v => toNum(v) ?? 0;
const opt = toNum;
const isMap = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const parseMap = v => {
  if (isMap(v)) return v;
  if (typeof v !== 'string' || !v) return null;
  try {
    const o = JSON.parse(v);
    return isMap(o) ? o : null;
  } catch {
    return null;
  }
};
// 등수는 1 이상 정수. 한 로비는 최대 24명이라 그보다 큰 등수는 잘못된 값이다.
const rankOf = v => {
  const n = toNum(v);
  return Number.isInteger(n) && n >= 1 && n <= 24 ? n : null;
};
const codes = v => (Array.isArray(v) ? v : []).map(toNum).filter(x => x !== null);

// 경기 목록 한 줄에서 사이트가 쓰는 칸만 뽑는다. 기준: 공식 Open API 문서 BattleUserResult.
// 사망 지역·킬러 캐릭터·사망 원인은 문서상 지원이 끊긴 값이라 쓰지 않는다.
// 페이즈별 킬·데스는 문서상 코발트 전용이라 코발트에서만 담는다.
// 장비 등급 평균: equipmentGrade = {칸: 등급}. 숫자 칸만, 없으면 null. 소수 둘째 자리까지
function gradeAvg(eg) {
  const v =
    eg && typeof eg === 'object' && !Array.isArray(eg)
      ? Object.values(eg)
          .map(toNum)
          .filter(x => x !== null)
      : [];
  return v.length ? Math.round((v.reduce((a, b) => a + b, 0) / v.length) * 100) / 100 : null;
}
export function listFields(g) {
  const gain = z(g.mmrGainInGame),
    cost = z(g.mmrLossEntryCost);
  const rp = opt(g.mmrAfter ?? g.rankPoint),
    rpBefore = opt(g.mmrBefore);
  // 실제 RP 변화: 경기 전후 RP가 있으면 그 차이(갬빗 포함), 없으면 게임 내 획득 + 입장료
  const rpChange = rp !== null && rpBefore !== null ? rp - rpBefore : gain + cost;
  const mode = toNum(g.matchingMode),
    cobalt = mode === 6;
  const phase = v => (cobalt ? z(v) : null);
  return {
    v: DATA_V,
    gameId: toNum(g.gameId),
    startDtm: String(g.startDtm ?? '')
      .substring(0, 19)
      .replace('T', ' '),
    seasonId: z(g.seasonId),
    mode,
    teamMode: opt(g.matchingTeamMode),
    characterNum: opt(g.characterNum),
    weapon: opt(g.bestWeapon),
    weaponLv: opt(g.bestWeaponLevel),
    core: opt(g.traitFirstCore),
    subs: codes(g.traitFirstSub).concat(codes(g.traitSecondSub)),
    tactical: opt(g.tacticalSkillGroup),
    route: opt(g.routeIdOfStart) || null,
    startArea: num(g.placeOfStart),
    gameRank: rankOf(g.gameRank),
    victory: g.victory ? 1 : 0,
    kills: z(g.playerKill),
    assists: z(g.playerAssistant),
    deaths: z(g.playerDeaths),
    teamKill: z(g.teamKill),
    teamElim: opt(g.teamElimination),
    clutch: opt(g.clutchCount),
    terminate: opt(g.terminateCount),
    killers: parseMap(g.deathDetails),
    victims: parseMap(g.killDetails),
    dmgDealt: z(g.damageToPlayer),
    dmgTaken: z(g.damageFromPlayer),
    monsterDmg: opt(g.damageToMonster),
    vision: opt(g.viewContribution),
    gearAvg: gradeAvg(g.equipmentGrade), // 장비 다섯 칸 등급 평균 (끝난 때 = 1등이 아니면 마지막으로 죽은 때)
    credits: opt(g.totalGainVFCredit),
    creditAnimal: opt(g.crGetAnimal),
    surviveMin: Math.round(z(g.playTime) / 6) / 10,
    durationMin: Math.round(z(g.duration) / 6) / 10,
    d1: phase(g.deathsPhaseOne),
    d2: phase(g.deathsPhaseTwo),
    d3: phase(g.deathsPhaseThree),
    k1: phase(g.killsPhaseOne),
    k2: phase(g.killsPhaseTwo),
    k3: phase(g.killsPhaseThree),
    rpChange,
    rpGain: gain,
    entryCost: cost,
    gambit: g.gambit === true || g.gambit === 1 ? 1 : 0,
    rp,
    rpBefore,
    teamMmr: opt(g.mmrAvg),
    teamNumber: opt(g.teamNumber),
    nickname: typeof g.nickname === 'string' ? g.nickname : '',
    premade: opt(g.preMade),
    premadeType: opt(g.premadeMatchingType)
  };
}
// 경기 상세(/v1/games)에서만 얻는 칸. 새 경기는 빈 값으로 시작한다.
const DETAIL_DEFAULTS = { mate1: '', mate2: '', mate3: '', teamAvgRp: null, lobbyAvgRp: null, lead10: null };
export const normGame = g => Object.assign(listFields(g), DETAIL_DEFAULTS);
// 이미 저장된 경기를 새 모양으로 덮을 때 쓰는 JSON 패치. 상세에서 얻은 칸은 남기고, 지원이 끊긴 옛 칸은 지운다.
export const listPatch = g =>
  JSON.stringify(Object.assign(listFields(g), { killerChar: null, causeOfDeath: null, deathArea: null, gambitRp: null }));
// 10분 팀 킬 로비 순위 (1 = 1위, 같으면 같은 순위). 10분까지 살아 있던 팀끼리만 비교하고, 우리 팀이 그 전에 끝났거나 값이 없으면 null
export function lead10(players, teamNumber) {
  const T = new Map();
  players.forEach(p => {
    if (p.tk10 == null || !(p.playTime >= 600)) return;
    T.set(p.teamNumber, Math.max(T.get(p.teamNumber) ?? 0, p.tk10));
  });
  if (!T.has(teamNumber)) return null;
  const mine = T.get(teamNumber);
  return 1 + [...T.values()].filter(v => v > mine).length;
}
export function attachDetail(n, players, charName) {
  if (!players.length) return n; // 상세를 못 받았으면 전에 채운 값을 그대로 둔다
  const team = players.filter(p => p.teamNumber === n.teamNumber);
  const mates = team.filter(p => p.nickname !== n.nickname).map(p => charName(p.characterNum));
  n.mate1 = mates[0] || '';
  n.mate2 = mates[1] || '';
  n.mate3 = mates[2] || '';
  n.teamAvgRp = avg(team.map(p => p.rankPoint));
  n.lobbyAvgRp = avg(players.map(p => p.rankPoint));
  n.lead10 = lead10(players, n.teamNumber);
  return n;
}
