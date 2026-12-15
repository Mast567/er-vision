# 같은 구간·같은 생존 시간(분) 안에서 지표 ↔ 등수, 지표 ↔ 게임 안 RP 순위 상관 (생존 시간 효과를 뺀 관계)
import warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
d = pd.read_pickle('rel/v2b.pkl')
d = d[d.mins >= 6]
M = ['early', 'kpm', 'dpm', 'trade', 'mpm', 'vpm', 'kp', 'campm', 'dronepm', 'tacpm', 'ccpm', 'useShare', 'unspent', 'legpm', 'gearGap', 'gapVsKiller',
     'gearBehind', 'hoard', 'killerAhead']
def within(x, y):
    out = []
    for _, s in d.groupby(['band', 'minB']):
        s = s[[x, y]].dropna()
        if len(s) > 150 and s[x].std() > 0: out.append((s[x].rank().corr(s[y].rank()), len(s)))
    return round(np.average([c for c, _ in out], weights=[n for _, n in out]), 3) if out else np.nan
rows = [(m, within(m, 'rankGood'), within(m, 'rpIn')) for m in M]
print(pd.DataFrame(rows, columns=['지표', '같은 생존시간 안 등수상관', '같은 생존시간 안 RP상관']).to_string())
