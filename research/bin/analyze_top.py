# 상위 랭커 표본 분석: (1) 같은 로비 안에서 상위 랭커 vs 나머지, (2) 일반 표본(티어별)과의 비교, (3) 상위 로비에서 RP 공식과 지표 관계
import json, pandas as pd, numpy as np
rng = np.random.default_rng(5)
def load(path, extra=None):
    rows = []
    for l in open(path):
        g = json.loads(l)
        for r in g['rows']:
            r = dict(r); r['gameId'] = g['gameId']; rows.append(r)
    d = pd.DataFrame(rows); d = d[(d.playTime > 0) & d.mmrBefore.notna()].copy()
    d['mins'] = d.playTime / 60; d['KA'] = d.playerKill + d.playerAssistant; d['D'] = d.playerDeaths; d['kda'] = d.KA / d.D.clip(lower=1)
    d['dmg'] = d.damageToPlayer; d['dpm'] = d.dmg / d.mins; d['taken'] = d.damageFromPlayer; d['trade'] = d.dmg / d.taken.clip(lower=1)
    d['vision'] = d.viewContribution; d['vpm'] = d.vision / d.mins; d['credits'] = d.totalGainVFCredit
    d['early'] = (d.mins < 10).astype(float); d['win'] = (d.gameRank == 1).astype(float); d['top3'] = (d.gameRank <= 3).astype(float)
    d['rank'] = d.gameRank; d['rpIn'] = d.mmrGainInGame; d['elim'] = d.teamElimination.fillna(0)
    d['KP'] = np.where(d.teamKill > 0, d.KA / d.teamKill.replace(0, np.nan), np.nan)
    return d
T = load('data/top_games.jsonl'); G = pd.read_pickle('rel/df.pkl')
for c in ['kda', 'early', 'win', 'top3', 'elim']:
    if c not in G: pass
G['kda'] = G.KA / G.D.clip(lower=1); G['early'] = (G.mins < 10).astype(float); G['win'] = (G['rank'] == 1).astype(float); G['top3'] = (G['rank'] <= 3).astype(float); G['elim'] = G.teamElimination.fillna(0)
M = [('rank', '평균 등수', -1), ('win', '1등 비율', 1), ('top3', 'TOP3 비율', 1), ('early', '10분 안 탈락', -1), ('mins', '생존 시간(분)', 1), ('KA', '킬+어시', 1), ('D', '데스', -1),
     ('kda', 'KDA', 1), ('KP', '킬 관여율', 1), ('dmg', '딜량', 1), ('dpm', '분당 딜', 1), ('taken', '받은 피해', -1), ('trade', '딜 교환비', 1), ('vision', '시야', 1), ('vpm', '분당 시야', 1), ('credits', '크레딧', 1), ('rpIn', '게임 안 RP', 1)]
R = {'meta': {'games': int(T.gameId.nunique()), 'rows': int(len(T)), 'focal': int(T.focal.sum()), 'lobbyMmr': [round(float(x)) for x in T.drop_duplicates('gameId').mmrAvg.quantile([.1, .5, .9])]}}
# (1) 같은 로비 안: 상위 랭커 - 그 로비 나머지 평균. 판 단위 부트스트랩
F = T[T.focal == 1]
def lobby_diff(d):
    out = {}
    for k, _, _ in M:
        rest = d[d.focal == 0].groupby('gameId')[k].mean(); foc = d[d.focal == 1].set_index('gameId')[k]
        j = foc.to_frame('f').join(rest.rename('r'), how='inner').dropna(); out[k] = (float(j.f.mean()), float(j.r.mean()))
    return out
base = lobby_diff(T); gids = T.gameId.unique(); byg = {g: x for g, x in T.groupby('gameId')}; B = []
for _ in range(300):
    d = pd.concat([byg[g] for g in rng.choice(gids, len(gids))]); B.append({k: v[0] - v[1] for k, v in lobby_diff(d).items()})
B = pd.DataFrame(B)
R['lobby'] = [{'key': k, 'metric': n, 'better': s, 'top': round(base[k][0], 3), 'rest': round(base[k][1], 3), 'diff': round(base[k][0] - base[k][1], 3),
               'lo': round(float(B[k].quantile(.025)), 3), 'hi': round(float(B[k].quantile(.975)), 3), 'ratio': round(base[k][0] / base[k][1], 3) if base[k][1] else None} for k, n, s in M]
# (2) 일반 표본의 티어별 평균과 나란히 (상위 랭커 본인 줄)
TIERS = ['플래티넘', '다이아몬드', '메테오라이트', '미스릴']
R['vsTier'] = []
for k, n, s in M:
    row = {'key': k, 'metric': n, '상위 랭커': round(float(F[k].mean()), 3), '상위 로비 전체': round(float(T[k].mean()), 3)}
    for t in TIERS: row[t] = round(float(G[G.tier == t][k].mean()), 3)
    R['vsTier'].append(row)
# (3) 상위 로비에서 RP 공식 확인과, 같은 등수 안 관계 (티어가 거의 같아 등수만 맞춘다)
# 공식: 게임 안 RP = 등수 점수 + 킬 점수(제거·빈사·브레이크) + 기타 (js/insight.js BENCH와 같다). 재료 칸이 없는 표본은 확인하지 않는다
RANK_PTS = [40, 25, 20, 10, 5, 5, 0, 0]; ELIM_PTS = [10, 9, 8, 7, 6, 6, 4, 4]; DAY1_PTS = [3, 3, 3, 3, 2, 2, 2, 2]; BREAK_PTS = 3
KILL_COLS = ['teamElimination', 'teamDownCanEliminate', 'teamDownCanNotEliminate', 'breakCount']
ri = T['rank'].astype(int).clip(1, 8) - 1
if all(c in T for c in KILL_COLS):
    ue, ud = ri.map(lambda k: ELIM_PTS[k]), ri.map(lambda k: DAY1_PTS[k])
    killPts = ue * T.teamElimination + ue * 0.5 * T.teamDownCanEliminate + ud * T.teamDownCanNotEliminate + BREAK_PTS * T.breakCount
else:
    killPts = pd.Series(np.nan, index=T.index)
res = T.rpIn - ri.map(lambda k: RANK_PTS[k]) - killPts; ok = res.notna()
R['formula'] = {'rankPts': RANK_PTS, 'elimPts': ELIM_PTS, 'day1DownPts': DAY1_PTS, 'breakPts': BREAK_PTS, 'known': int(ok.sum()),
                'within3': round(float((res[ok].abs() <= 3).mean()), 3) if ok.any() else None,
                'entry': round(float(T.mmrLossEntryCost.mean()), 1)}
def within(d, k, y):
    v, w = [], []
    for _, g in d.groupby('rank'):
        g = g[[k, y]].dropna()
        if len(g) >= 25 and g[k].nunique() > 2: v.append(g[k].rank().corr(g[y].rank())); w.append(len(g))
    return round(float(np.average(v, weights=w)), 2)
gen = G[G.tier.isin(['다이아몬드', '메테오라이트', '미스릴'])]
R['within'] = [{'key': k, 'metric': n, '상위 로비': within(T, k, 'rpIn'), '다이아몬드 이상 일반': within(gen, k, 'rpIn')} for k, n, _ in M if k not in ('rank', 'win', 'top3', 'early', 'rpIn', 'mins')]
# (4) 시즌 통계: 상위 랭커 분포 vs 지난 시즌 일반 선수 분포
S = pd.read_json('data/top_stats.jsonl', lines=True); S = S[S.games >= 30].copy()
S['winRate'] = S.wins / S.games; S['ka'] = S.avgKills + S.avgAssists; S['dpg'] = S.deaths / S.games; S['kda'] = S.ka * S.games / S.deaths.clip(lower=1)
q = lambda c: [round(float(S[c].quantile(f)), 3) for f in (.1, .25, .5, .75, .9)]
R['season'] = {'n': int(len(S)), 'games': q('games'), 'winRate': q('winRate'), 'top3': q('top3'), 'avgRank': q('avgRank'), 'avgKills': q('avgKills'), 'ka': q('ka'), 'deathsPerGame': q('dpg'), 'kda': q('kda')}
R['seasonByBand'] = [{'band': b, 'n': int(len(x)), 'winRate': round(float(x.winRate.median()), 3), 'avgRank': round(float(x.avgRank.median()), 2), 'ka': round(float(x.ka.median()), 2), 'games': int(x.games.median())} for b, x in S.groupby('rankBand')]
json.dump(R, open('rel/top_results.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(R['meta'], ensure_ascii=False))
for r in R['lobby']: print(r)
print(json.dumps(R['formula'], ensure_ascii=False))
for r in R['within']: print(r)
print(json.dumps(R['season'], ensure_ascii=False)); print(R['seasonByBand'])
for r in R['vsTier']: print(r)
