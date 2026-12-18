import pandas as pd, numpy as np, json
df = pd.read_pickle('rel/df.pkl'); rng = np.random.default_rng(11)
df['elim'] = df.teamElimination.fillna(0); df['logm'] = np.log(df.mins.clip(lower=0.5))
names = {'rp':'RP 변화','rpIn':'게임 안 RP','rank':'등수(좋을수록 +)','mins':'생존 시간','K':'킬','A':'어시','D':'데스','KA':'킬+어시','teamKill':'팀 킬','elim':'제거','KP':'킬 관여율',
         'dmg':'딜량','dpm':'분당 딜','taken':'받은 피해','trade':'딜 교환비','vision':'시야','vpm':'분당 시야','credits':'크레딧','k1':'초반 킬','d1':'초반 데스','teamGap':'팀−로비 MMR'}
df['rankGood'] = 9 - df['rank']
R = {}
# 1. 전체 순위 상관 행렬 (티어 안에서 순위를 매겨 티어 차이를 지운 값)
mkeys = ['rpIn','rankGood','mins','K','A','D','teamKill','elim','dmg','dpm','taken','trade','vision','vpm','credits','k1','d1']
rk = df.groupby('tier')[mkeys].rank(pct=True)
C = rk.corr().round(2)
R['matrix'] = {'keys': mkeys, 'names': [names['rank' if k=='rankGood' else k] if k!='rankGood' else '등수(좋을수록 +)' for k in mkeys], 'values': C.values.tolist()}
# 2. 같은 등수·같은 티어 안에서 지표 ↔ 게임 안 RP, ↔ 킬+어시. 판 단위 부트스트랩 95% 구간
def within(d, k, y):
    vals, ws = [], []
    for _, g in d.groupby(['rank', 'tier']):
        g = g[[k, y]].dropna()
        if len(g) >= 25 and g[k].nunique() > 2 and g[y].nunique() > 2:
            vals.append(g[k].rank().corr(g[y].rank())); ws.append(len(g))
    return float(np.average(vals, weights=ws))
# 3. 티어 안에서 지표 ↔ 등수 (생존 시간에 묶인 정도도 같이)
def intier(d, k, y='rankGood'):
    vals, ws = [], []
    for _, g in d.groupby('tier'):
        g = g[[k, y]].dropna(); vals.append(g[k].rank().corr(g[y].rank())); ws.append(len(g))
    return float(np.average(vals, weights=ws))
keys = ['K','A','D','KA','elim','KP','dmg','dpm','taken','trade','vision','vpm','credits','k1','d1','teamGap']
games = df.gameId.unique(); byg = {g: x for g, x in df.groupby('gameId')}
boots = []
for _ in range(150):
    d = pd.concat([byg[g] for g in rng.choice(games, len(games))])
    boots.append({k: (within(d, k, 'rpIn'), within(d, k, 'KA') if k not in ('K','A','KA') else np.nan, intier(d, k)) for k in keys})
def ci(k, i): v = np.array([b[k][i] for b in boots]); v = v[~np.isnan(v)]; return [round(float(np.quantile(v, .025)), 2), round(float(np.quantile(v, .975)), 2)] if len(v) else None
R['rows'] = [{'key': k, 'name': names[k],
  'rpIn': round(within(df, k, 'rpIn'), 2), 'rpInCI': ci(k, 0),
  'toKA': None if k in ('K','A','KA') else round(within(df, k, 'KA'), 2), 'toKACI': ci(k, 1),
  'toRank': round(intier(df, k), 2), 'toRankCI': ci(k, 2),
  'toSurv': round(intier(df, k, 'mins'), 2)} for k in keys]
# 4. 게임 안 RP 공식 확인: 등수 점수 + 킬 점수(제거·빈사·브레이크) + 기타 (js/insight.js BENCH와 같은 공식). 남은 부분 = 기타
RANK_PTS = [40, 25, 20, 10, 5, 5, 0, 0]; ELIM_PTS = [10, 9, 8, 7, 6, 6, 4, 4]; DAY1_PTS = [3, 3, 3, 3, 2, 2, 2, 2]; BREAK_PTS = 3
KILL_COLS = ['teamElimination', 'teamDownCanEliminate', 'teamDownCanNotEliminate', 'breakCount']
ri = df['rank'].astype(int).clip(1, 8) - 1
if all(c in df for c in KILL_COLS):
    ue, ud = ri.map(lambda k: ELIM_PTS[k]), ri.map(lambda k: DAY1_PTS[k])
    killPts = ue * df.teamElimination + ue * 0.5 * df.teamDownCanEliminate + ud * df.teamDownCanNotEliminate + BREAK_PTS * df.breakCount
else:   # 재료 칸이 없는 표본(옛 300판)은 공식을 확인하지 않는다
    killPts = pd.Series(np.nan, index=df.index)
res = df.rpIn - ri.map(lambda k: RANK_PTS[k]) - killPts
ok = res.notna()
R['formula'] = {'rankPts': RANK_PTS, 'elimPts': ELIM_PTS, 'day1DownPts': DAY1_PTS, 'breakPts': BREAK_PTS, 'known': int(ok.sum()), 'rows': int(len(df)),
  'within3': round(float((res[ok].abs() <= 3).mean()), 3) if ok.any() else None,
  'residMeanAbs': round(float(res[ok].abs().mean()), 2) if ok.any() else None, 'residSd': round(float(res[ok].std()), 1) if ok.any() else None,
  'residVsGap': round(float(res[ok].rank().corr(df.teamGap[ok].rank())), 2) if ok.any() else None}
gb = pd.cut(df.teamGap, [-5000, -300, -100, 100, 300, 5000], labels=['−300 아래','−300~−100','−100~+100','+100~+300','+300 위'])
R['gapAdj'] = [{'label': str(l), 'resid': round(float(res[ok & (gb == l)].mean()), 1) if (ok & (gb == l)).any() else None, 'n': int((ok & (gb == l)).sum())} for l in gb.cat.categories]
# 5. 팀 단위: 경기 전·초반 정보만으로 등수 (생존 결과가 섞이지 않은 것)
T = df.groupby(['gameId','teamNumber']).agg(rank=('rank','first'), gap=('teamGap','first'), premade=('preMade','max'), k1=('k1','sum'), d1=('d1','sum'),
     dmg=('dmg','sum'), taken=('taken','sum'), vision=('vision','sum'), mins=('mins','max'), tier=('tier','first')).reset_index()
T['trade'] = T.dmg / T.taken.clip(lower=1)
def ols(cols, src):
    X = src[cols]; Xs = (X - X.mean()) / X.std(); y = (src['rank'].mean() - src['rank']) / src['rank'].std()
    Xm = np.column_stack([np.ones(len(Xs)), Xs.values]); bb, *_ = np.linalg.lstsq(Xm, y.values, rcond=None)
    r2 = 1 - ((y - Xm @ bb) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    B = []
    for _ in range(300):
        i = rng.integers(0, len(Xm), len(Xm)); B.append(np.linalg.lstsq(Xm[i], y.values[i], rcond=None)[0][1:])
    B = np.array(B)
    return {'r2': round(float(r2), 3), 'n': int(len(src)), 'coef': [{'key': c, 'beta': round(float(bb[j+1]), 3), 'lo': round(float(np.quantile(B[:, j], .025)), 3), 'hi': round(float(np.quantile(B[:, j], .975)), 3)} for j, c in enumerate(cols)]}
R['teamEarly'] = ols(['gap', 'premade', 'k1', 'd1'], T.dropna(subset=['gap','premade']))
def binned(col, edges, labels):
    cut = pd.cut(T[col], edges, labels=labels, include_lowest=True); g = T.groupby(cut, observed=False)['rank'].agg(['mean','count'])
    return [{'label': str(i), 'avgRank': round(float(r['mean']), 2), 'n': int(r['count'])} for i, r in g.iterrows()]
R['bins'] = {'trade': binned('trade', [0, .6, .8, 1.0, 1.25, 1.6, 100], ['0.6 미만','0.6~0.8','0.8~1.0','1.0~1.25','1.25~1.6','1.6 이상']),
  'd1': binned('d1', [-.5, .5, 1.5, 2.5, 100], ['0','1','2','3 이상']), 'k1': binned('k1', [-.5, .5, 1.5, 2.5, 100], ['0','1','2','3 이상']),
  'gap': binned('gap', [-5000, -300, -100, 100, 300, 5000], ['−300 아래','−300~−100','−100~+100','+100~+300','+300 위']),
  'premade': binned('premade', [0, 1.5, 2.5, 3.5], ['혼자','2명 파티','3명 파티'])}
# 6. 티어 구간별 (같은 등수·같은 티어 안 게임 안 RP와의 상관)
R['bands'] = {band: {names[k]: round(within(g, k, 'rpIn'), 2) for k in ['KA','D','dmg','dpm','trade','vision','vpm','credits']} for band, g in df.groupby('band')}
R['bandOrder'] = ['아이언~실버', '골드~플래티넘', '다이아몬드 이상']; R['bandN'] = {k: int(v) for k, v in df.band.value_counts().items()}
# 7. 같은 팀 안 (등수 같음): 딜·시야 몫과 내 게임 안 RP 차이
df['rpInDev'] = df.rpIn - df.groupby(['gameId','teamNumber']).rpIn.transform('mean')
R['inTeam'] = {names[s]: round(float(df[s + 'Share'].fillna(1/3).rank().corr(df.rpInDev.rank())), 2) for s in ['KA','dmg','vision']}
q = pd.qcut(df.visionShare.fillna(1/3).rank(method='first'), 4, labels=False)
R['visionRole'] = [{'label': ['팀에서 시야 하위 25%','25~50%','50~75%','팀에서 시야 상위 25%'][i], 'KA': round(float(g.KA.mean()), 2), 'dmgShare': round(float(g.dmgShare.mean()), 3), 'rpInDev': round(float(g.rpInDev.mean()), 1), 'n': int(len(g))} for i, g in df.groupby(q)]
R['meta'] = {'rows': int(len(df)), 'games': int(df.gameId.nunique()), 'teams': int(len(T)), 'seasons': {str(k): int(v) for k, v in df.drop_duplicates('gameId').season.value_counts().items()},
  'tierN': {k: int(v) for k, v in df.tier.value_counts().items()}}
json.dump(R, open('rel/results2.json', 'w'), ensure_ascii=False, indent=1)
for r in R['rows']: print(r)
for k in ['formula','gapAdj','teamEarly','bins','bands','inTeam','visionRole']: print(k, json.dumps(R[k], ensure_ascii=False))
