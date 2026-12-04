# KDA((킬+어시)÷데스)를 같은 방법으로 재서 results2.json 에 더한다
import pandas as pd, numpy as np, json
df = pd.read_pickle('rel/df.pkl'); df['kda'] = df.KA / df.D.clip(lower=1); df['rankGood'] = 9 - df['rank']
def within(d, k, y):
    v, w = [], []
    for _, g in d.groupby(['rank', 'tier']):
        g = g[[k, y]].dropna()
        if len(g) >= 25: v.append(g[k].rank().corr(g[y].rank())); w.append(len(g))
    return round(float(np.average(v, weights=w)), 2)
def intier(d, k, y):
    v, w = [], []
    for _, g in d.groupby('tier'): v.append(g[k].rank().corr(g[y].rank())); w.append(len(g))
    return round(float(np.average(v, weights=w)), 2)
R = json.load(open('rel/results2.json'))
R['rows'] = [r for r in R['rows'] if r['key'] != 'kda'] + [{'key': 'kda', 'name': 'KDA', 'rpIn': within(df, 'kda', 'mmrGainInGame'), 'rpInCI': None, 'toKA': None, 'toKACI': None, 'toRank': intier(df, 'kda', 'rankGood'), 'toRankCI': None, 'toSurv': intier(df, 'kda', 'mins')}]
json.dump(R, open('rel/results2.json', 'w'), ensure_ascii=False, indent=1)
