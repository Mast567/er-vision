import json, pandas as pd, numpy as np
A = {json.loads(l)['gameId']: json.loads(l) for l in open('data/games.jsonl')}
rows = []; mism = 0
for l in open('data/games2.jsonl'):
    g2 = json.loads(l); g1 = A[g2['gameId']]
    r1 = g1['rows']; r2 = g2['rows']
    key = lambda r: (r['teamNumber'], r['characterNum'], r['gameRank'])
    m1 = {key(r): r for r in r1}
    for r in r2:
        o = m1.get(key(r))
        if o is None: mism += 1; continue
        x = dict(r); x.update({k: o.get(k) for k in ('teamDown', 'preMade', 'premadeMatchingType', 'victory', 'escapeState', 'giveUp')}); x['season'] = g1['seasonId']
        rows.append(x)
df = pd.DataFrame(rows)
df = df[(df.playTime > 0) & df.mmrBefore.notna()].copy()
df['mins'] = df.playTime / 60
df['K'] = df.playerKill; df['A'] = df.playerAssistant; df['D'] = df.playerDeaths; df['KA'] = df.K + df.A
df['KP'] = np.where(df.teamKill > 0, df.KA / df.teamKill.replace(0, np.nan), np.nan)
df['dmg'] = df.damageToPlayer; df['taken'] = df.damageFromPlayer; df['trade'] = df.dmg / df.taken.clip(lower=1)
df['dpm'] = df.dmg / df.mins; df['vision'] = df.viewContribution; df['vpm'] = df.vision / df.mins; df['credits'] = df.totalGainVFCredit
df['rank'] = df.gameRank; df['rp'] = df.mmrGain; df['rpIn'] = df.mmrGainInGame
df['k1'] = df.killsPhaseOne; df['d1'] = df.deathsPhaseOne
team = df.groupby(['gameId', 'teamNumber']).mmrBefore.transform('mean')
df['teamGap'] = team - df.mmrAvg
for c in ['KA', 'dmg', 'vision']:
    tot = df.groupby(['gameId', 'teamNumber'])[c].transform('sum')
    df[c + 'Share'] = df[c] / tot.replace(0, np.nan)
TIERS = [(0,'아이언'),(600,'브론즈'),(1400,'실버'),(2400,'골드'),(3600,'플래티넘'),(5000,'다이아몬드'),(6400,'메테오라이트'),(7600,'미스릴')]
df['tier'] = df.mmrBefore.apply(lambda m: [n for lo, n in TIERS if m >= lo][-1])
df['band'] = df.mmrBefore.apply(lambda m: '아이언~실버' if m < 2400 else '골드~플래티넘' if m < 5000 else '다이아몬드 이상')
df.to_pickle('rel/df.pkl')
print('행', len(df), '맞지 않은 행', mism, '판', df.gameId.nunique(), '팀', df.groupby(['gameId','teamNumber']).ngroups)
print(df.band.value_counts().to_dict())
