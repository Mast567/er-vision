# 실험체 가이드 분석 (v0.7.5, 실험체+무기 조합 단위). 입력: data/chars_games2.jsonl. 출력: rel/charguide.json (코드만, 이름 없음)
# 역할 이름은 공식 역할군을 그대로 쓰고, 실제로 하는 일은 성향 수치(팀 안 딜·받은 피해·팀원 회복·CC 몫, 스킬 딜 비율)로 보여 준다.
# 판수가 적은 조합의 지표 관계는 같은 공식 1순위 역할군 평균 쪽으로 당겨서(축소) 쓴다.
# 방법 요약
#  - 성향: 같은 팀 세 명 안에서 내 몫(딜·받은 피해·킬+어시·시야)과 어시 비중을 캐릭터마다 평균 → 전체 캐릭터 안에서 표준화해 성향 이름을 붙인다
#  - 성능: 같은 티어 평균과의 차이(게임 안 RP, 등수, 1등·TOP3, 10분 안 탈락)
#  - 무엇이 갈랐나: 같은 티어 안에서 지표 ↔ 등수, 같은 등수·티어 안에서 지표 ↔ 킬+어시. 판수가 적으면 같은 성향 평균 쪽으로 당겨서(축소) 쓴다
#  - 빌드: 코어 특성·무기·전술 스킬·시작 지역별 판수와 평균 등수·게임 안 RP. 그 캐릭터 평균과의 차이와 표준오차로 확실/참고를 나눈다
#  - 기준값: 티어 구간(낮음·중간·높음)별 그 캐릭터 선수들의 평균 (사이트에서 내 기록과 비교)
import json, sys, pandas as pd, numpy as np
SRC = sys.argv[1] if len(sys.argv) > 1 else 'data/chars_games2.jsonl'
CH = {c['code']: c for c in json.load(open('official/Character.json'))}
WMAP = {'Glove': 1, 'Tonfa': 2, 'Bat': 3, 'Whip': 4, 'HighAngleFire': 5, 'DirectFire': 6, 'Bow': 7, 'CrossBow': 8, 'Pistol': 9, 'AssaultRifle': 10, 'SniperRifle': 11, 'Hammer': 13, 'Axe': 14, 'OneHandSword': 15, 'TwoHandSword': 16, 'Polearm': 17, 'DualSword': 18, 'Spear': 19, 'Nunchaku': 20, 'Rapier': 21, 'Guitar': 22, 'Camera': 23, 'Arcana': 24, 'VFArm': 25}
ATT = {(a['characterCode'], WMAP.get(a['mastery'])): a for a in json.load(open('official/CharacterAttributes.json'))}
rows = []
for l in open(SRC):
    g = json.loads(l)
    for r in g['rows']:
        r = dict(r); r['gameId'] = g['gameId']; rows.append(r)
d = pd.DataFrame(rows)
d = d[(d.playTime > 0) & d.mmrBefore.notna() & d.characterNum.notna()].copy()
d = d[d.bestWeapon.notna()].copy()
d['char'] = d.characterNum.astype(int); d['wpn'] = d.bestWeapon.astype(int); d['mins'] = d.playTime / 60
num = lambda c: pd.to_numeric(d[c], errors='coerce').fillna(0)
_b, _s = num('damageToPlayer_basic'), num('damageToPlayer_skill') + num('damageToPlayer_uniqueSkill')
d['skillShare'] = _s / (_b + _s).replace(0, np.nan)
d['K'] = d.playerKill; d['A'] = d.playerAssistant; d['D'] = d.playerDeaths; d['KA'] = d.K + d.A
d['dmg'] = d.damageToPlayer; d['taken'] = d.damageFromPlayer; d['dpm'] = d.dmg / d.mins; d['vision'] = d.viewContribution; d['vpm'] = d.vision / d.mins
d['trade'] = d.dmg / d.taken.clip(lower=1); d['mon'] = d.damageToMonster.fillna(0)
d['rank'] = d.gameRank; d['rankGood'] = 9 - d['rank']; d['rpIn'] = d.mmrGainInGame; d['early'] = (d.mins < 10).astype(float)
d['win'] = (d['rank'] == 1).astype(float); d['top3'] = (d['rank'] <= 3).astype(float); d['k1'] = d.killsPhaseOne.fillna(0); d['d1'] = d.deathsPhaseOne.fillna(0)
d['kda'] = d.KA / d.D.clip(lower=1)
d['mpm'] = d.mon / d.mins
d['kpm'] = d.KA / d.mins; d['killShare'] = d.K / d.KA.replace(0, np.nan); d['kp'] = d.KA / d.teamKill.replace(0, np.nan)
d['net'] = d.mmrGain; d['entry'] = d.mmrLossEntryCost; d['plus'] = d.mmrGain > 0
# 게임 안 RP = 등수 점수 + 킬 점수(제거·빈사·브레이크) + 기타 (js/insight.js BENCH와 같은 공식). 표는 1~8등 순서
RANK_PTS = [40, 25, 20, 10, 5, 5, 0, 0]; ELIM_PTS = [10, 9, 8, 7, 6, 6, 4, 4]; DAY1_PTS = [3, 3, 3, 3, 2, 2, 2, 2]; BREAK_PTS = 3
KILL_COLS = ['teamElimination', 'teamDownCanEliminate', 'teamDownCanNotEliminate', 'breakCount']
_ri = d['rank'].astype(int).clip(1, 8) - 1
d['rankPts'] = _ri.map(lambda k: RANK_PTS[k])
if all(c in d for c in KILL_COLS):
    _ue, _ud = _ri.map(lambda k: ELIM_PTS[k]), _ri.map(lambda k: DAY1_PTS[k])
    d['killPts'] = _ue * d.teamElimination + _ue * 0.5 * d.teamDownCanEliminate + _ud * d.teamDownCanNotEliminate + BREAK_PTS * d.breakCount
else:   # 재료 칸을 모으지 않은 표본(sample_chars.py의 keep 목록에 없음)은 킬 점수를 비워 둔다
    print('주의: 표본에 킬 점수 재료 칸(' + ', '.join(KILL_COLS) + ')이 없어 killPts를 비워 둔다')
    d['killPts'] = np.nan
mean_or_none = lambda s, nd: None if s.dropna().empty else round(float(s.mean()), nd)
team = ['gameId', 'teamNumber']
d['heal'] = num('teamRecover'); d['cc'] = num('ccTimeToPlayer')
for c, s_ in [('dmg', 'dmgS'), ('taken', 'takenS'), ('KA', 'kaS'), ('vision', 'visS'), ('heal', 'healS'), ('cc', 'ccS')]:
    d[s_] = d[c] / d.groupby(team)[c].transform('sum').replace(0, np.nan)
d['healS'] = d.healS.fillna(0)
d['astR'] = d.A / d.KA.replace(0, np.nan)
BANDS = [(0, 'low', '아이언~실버'), (2400, 'mid', '골드~플래티넘'), (5000, 'high', '다이아몬드 이상')]
d['band'] = d.mmrBefore.apply(lambda m: [k for lo, k, _ in BANDS if m >= lo][-1])
TIERS = [0, 600, 1400, 2400, 3600, 5000, 6400, 7600]
d['tier'] = d.mmrBefore.apply(lambda m: sum(m >= t for t in TIERS))
# 장비 속도(v0.8): 장비 평균 등급(equipmentGrade 다섯 칸 평균)을 같은 구간에서 같은 분에 끝난(1등이 아닌) 선수들의 중앙값과 비교.
# 1등이 아니면 끝난 때 = 마지막으로 죽은 때라서 장비 값이 그 시점 값이다. 표본 입력에 gradeAvg 가 없으면(옛 표본) 건너뛴다
GEAR_MAX = 30
if 'gradeAvg' in d:
    d['minB'] = d.mins.clip(upper=GEAR_MAX).astype(int)
    gc = d[d.gameRank > 1].groupby(['band', 'minB']).gradeAvg.median()
    GEAR_CURVE = {b: [None if (b, m) not in gc.index else round(float(gc[(b, m)]), 2) for m in range(GEAR_MAX + 1)] for b in d.band.unique()}
    d['gear'] = d.gradeAvg - pd.Series([gc.get((b, m), np.nan) for b, m in zip(d.band, d.minB)], index=d.index)
else:
    GEAR_CURVE = None
    d['gear'] = np.nan
# 같은 티어 평균과의 차이 (캐릭터 성능을 티어 섞임 없이)
for c in ['rpIn', 'rank', 'win', 'top3', 'early']:
    d[c + 'Rel'] = d[c] - d.groupby('tier')[c].transform('mean')
dts = pd.to_datetime(d.startDtm.str.slice(0, 10), errors='coerce')
OUT = {'from': dts.min().strftime('%Y-%m-%d'), 'to': dts.max().strftime('%Y-%m-%d'), 'measuredAt': pd.Timestamp.now(tz='UTC').strftime('%Y-%m-%d'), 'season': 43, 'rows': int(len(d)), 'games': int(d.gameId.nunique()), 'bands': {k: n for _, k, n in BANDS}, 'chars': {}}
# ---- 비교 그룹: 공식 1순위 역할군
d['arch'] = d.char.map(lambda c: CH.get(c, {}).get('charArcheType1', 'None'))
PROFILE = ['dmgS', 'takenS', 'skillShare', 'healS', 'ccS']
# ---- 상관 (축소 추정)
def corr_within(g, x, y, by):
    v, w = [], []
    for _, s in g.groupby(by):
        s = s[[x, y]].dropna()
        if len(s) >= 15 and s[x].nunique() > 2 and s[y].nunique() > 2: v.append(s[x].rank().corr(s[y].rank())); w.append(len(s))
    return (float(np.average(v, weights=w)), int(sum(w))) if v else (None, 0)
# 생존 시간에 묶이지 않는 것만: 분당 딜(생존과 0.01), 딜 교환비(0.19), 초반 킬·데스(0.02·−0.09)
DRIVERS = [('dpm', 'toKA'), ('trade', 'toRank'), ('d1', 'toRank'), ('k1', 'toRank')]
def drivers(g):
    out = {}
    for x, kind in DRIVERS:
        if kind == 'toRank': r, n = corr_within(g, x, 'rankGood', 'tier')
        else: r, n = corr_within(g, x, 'KA', ['rank', 'tier'])
        out[f'{x}:{kind}'] = (r, n)
    return out
archD = {a: drivers(g) for a, g in d.groupby('arch')}
SHRINK = 300
def shrink(r, n, prior):
    if r is None: return prior
    if prior is None: return r
    return (n * r + SHRINK * prior) / (n + SHRINK)
# ---- 빌드 비교: 그 캐릭터 평균 대비 등수·게임 안 RP. 표준오차로 확실(2)·참고(1)
SD_RANK, SD_RP = d['rank'].std(), d.rpIn.std()
def build(g, col, minN=20):
    base_rank, base_rp = g['rank'].mean(), g.rpIn.mean(); res = []
    for code, s in g.groupby(col):
        if code is None or (isinstance(code, float) and np.isnan(code)) or len(s) < minN: continue
        n = len(s); rest = g[g[col] != code]
        if len(rest) < minN:   # 거의 모두가 이것을 고른다: 비교할 다른 선택이 부족
            res.append({'code': int(code), 'n': n, 'share': round(n / len(g), 3), 'avgRank': round(float(s['rank'].mean()), 2), 'rpIn': round(float(s.rpIn.mean()), 1), 'rankDiff': None, 'sure': 0}); continue
        dr = s['rank'].mean() - rest['rank'].mean(); se = SD_RANK * np.sqrt(1 / n + 1 / len(rest)); t = -dr / se
        res.append({'code': int(code), 'n': n, 'share': round(n / len(g), 3), 'avgRank': round(float(s['rank'].mean()), 2), 'rpIn': round(float(s.rpIn.mean()), 1),
                    'rankDiff': round(float(dr), 2), 'sure': 2 if abs(t) >= 2 else 1 if abs(t) >= 1 else 0})
    return sorted(res, key=lambda x: -x['n'])[:8]
# ---- 플레이 방식: 티어 구간마다 그 캐릭터 판 전체·플러스 판·마이너스 판의 지표 평균과 RP 구성
# 스타일 지표는 판 하나씩 평균, 교환비는 합의 비율. sd는 판 하나의 표준편차(플러스·마이너스 차이를 표준화할 때)
STYLE = ['dpm', 'kpm', 'k1', 'd1', 'killShare', 'mpm', 'vpm', 'kp', 'early', 'mins', 'gear']
def stylemeans(s):
    o = {k: (None if s[k].dropna().empty else round(float(s[k].mean()), 3)) for k in STYLE}
    o['trade'] = round(float(s.dmg.sum() / max(1, s.taken.sum())), 3)
    for k in ['rankPts', 'killPts', 'entry', 'net']: o[k] = mean_or_none(s[k], 2)
    o['n'] = int(len(s)); return o
def play(g):
    out = {}
    for b, s in g.groupby('band'):
        if len(s) < 40: continue
        p, m = s[s.plus], s[~s.plus]
        if len(p) < 15 or len(m) < 15: continue
        tr = s.dmg / s.taken.clip(lower=1)
        out[b] = {'all': stylemeans(s), 'plus': stylemeans(p), 'minus': stylemeans(m), 'plusRate': round(float(s.plus.mean()), 3),
                  'sd': {k: round(float(s[k].std()), 3) for k in STYLE + []} | {'trade': round(float(tr.clip(0, 5).std()), 3)}}
    return out
# ---- 항목 하나 (캐릭터 전체 또는 조합)
def entry(g, a, with_weapons=False):
    n = len(g); dr = drivers(g) if n >= 100 else {}
    drv = []
    for key, (pr, pn) in archD.get(a, archD_all).items():
        r, rn = dr.get(key, (None, 0)); val = shrink(r, rn, pr)
        drv.append({'key': key, 'r': None if val is None else round(val, 2), 'own': None if r is None else round(r, 2), 'n': rn})
    bench = {}
    for b, s_ in g.groupby('band'):
        if len(s_) < 20: continue
        bench[b] = {'n': int(len(s_)), 'ka': round(float(s_.KA.mean()), 2), 'kda': round(float(s_.KA.sum() / max(1, s_.D.sum())), 2), 'dpm': round(float(s_.dmg.sum() / s_.mins.sum()), 1),
                    'vision': round(float(s_.vision.mean()), 1), 'trade': round(float(s_.dmg.sum() / max(1, s_.taken.sum())), 3), 'deaths': round(float(s_.D.mean()), 2), 'early': round(float(s_.early.mean()), 3), 'avgRank': round(float(s_['rank'].mean()), 2),
                    'win': round(float(s_.win.mean()), 3), 'rpIn': round(float(s_.rpIn.mean()), 1)}
    e = {'n': int(n),
        'profile': {k: (None if g[k].dropna().empty else round(float(g[k].mean()), 3)) for k in PROFILE},
        'perf': {'avgRank': round(float(g['rank'].mean()), 2), 'rankRel': round(float(g.rankRel.mean()), 2), 'rpInRel': round(float(g.rpInRel.mean()), 1), 'winRel': round(float(g.winRel.mean()), 3),
                 'top3Rel': round(float(g.top3Rel.mean()), 3), 'earlyRel': round(float(g.earlyRel.mean()), 3), 'rankSe': round(float(SD_RANK / np.sqrt(n)), 2)},
        'drivers': drv, 'bench': bench, 'play': play(g),
        'source': {k: mean_or_none(g[k], 1) for k in ['rankPts', 'killPts']},
        'close': round(float(g.win.sum() / max(1, g.top3.sum())), 3), 'early': round(float(g.early.mean()), 3),
        'cores': build(g, 'traitFirstCore'), 'tactical': build(g, 'tacticalSkillGroup'), 'areas': build(g, 'placeOfStart', 25)}
    if with_weapons: e['weapons'] = build(g, 'bestWeapon')
    return e
archD_all = drivers(d)
COMBO_MIN = 150
for c, g in d.groupby('char'):
    if len(g) < 30: continue
    o = CH.get(c, {}); a = o.get('charArcheType1', 'None')
    item = {'official': [x for x in [o.get('charArcheType1'), o.get('charArcheType2')] if x and x != 'None'], 'range': o.get('weaponRangeType'),
            'all': entry(g, a, True), 'weapons': {}, 'thin': {}}
    for w, gw in g.groupby('wpn'):
        att = ATT.get((c, w)); attr = None if not att else {k: att[k] for k in ['attack', 'defense', 'disruptor', 'move', 'assistance', 'controlDifficulty']}
        if len(gw) >= COMBO_MIN: item['weapons'][str(w)] = dict(entry(gw, a), attr=attr)
        elif len(gw) >= 20: item['thin'][str(w)] = {'n': int(len(gw)), 'attr': attr}
    # 캐릭터 전체 항목은 판이 적은 무기의 대신으로만 쓴다. 모든 무기가 충분하면 무기 비교 표만 남긴다
    if item['weapons'] and not item['thin']: item['all'] = {'n': item['all']['n'], 'weapons': item['all']['weapons']}
    OUT['chars'][str(c)] = item
# 성향 수치의 기준: 조합(150판 이상)끼리의 평균·표준편차 → 사이트에서 많음·보통·적음
combos = [(c, w) for c, g in d.groupby('char') for w, gw in g.groupby('wpn') if len(gw) >= COMBO_MIN]
PM = d.set_index(['char', 'wpn'])[PROFILE].groupby(level=[0, 1]).mean().loc[combos]
OUT['profileStats'] = {k: {'mean': round(float(PM[k].mean()), 4), 'sd': round(float(PM[k].std()), 4)} for k in PROFILE}
OUT['overall'] = {'source': {k: mean_or_none(d[k], 1) for k in ['rankPts', 'killPts']}, 'close': round(float(d.win.sum() / d.top3.sum()), 3), 'early': round(float(d.early.mean()), 3)}
OUT['overallDrivers'] = {k: (None if v[0] is None else round(v[0], 2)) for k, v in drivers(d).items()}
OUT['archDrivers'] = {a: {k: (None if v[0] is None else round(v[0], 2)) for k, v in dd.items()} for a, dd in archD.items()}
if GEAR_CURVE: OUT['gearCurve'] = GEAR_CURVE
json.dump(OUT, open('rel/charguide.json', 'w'), ensure_ascii=False)
print('행', OUT['rows'], '판', OUT['games'], '캐릭터', len(OUT['chars']), '조합', sum(len(x['weapons']) for x in OUT['chars'].values()), '얇은 조합', sum(len(x['thin']) for x in OUT['chars'].values()))
print('성향별 지표 관계', json.dumps(OUT['archDrivers'], ensure_ascii=False))
