# 습관·상황 후보 지표가 RP와 관계있는지 본다 (화면 출력). 같은 티어 구간·같은 등수 안 순위 상관 = 생존·등수 효과를 뺀 관계.
import json, numpy as np, pandas as pd
d = pd.read_pickle('rel/v2.pkl')
d = d[(d.playTime > 0) & d.mmrBefore.notna() & d.characterNum.notna() & d.bestWeapon.notna()].copy()
d['band'] = np.where(d.mmrBefore < 2400, 'low', np.where(d.mmrBefore < 5000, 'mid', 'high'))
d['mins'] = d.playTime / 60; d['minB'] = d.mins.clip(upper=30).astype(int)
d['rpIn'] = d.mmrGainInGame; d['rank'] = d.gameRank; d['rankGood'] = 9 - d['rank']; d['plus'] = d.mmrGain > 0
d['died'] = d['rank'] > 1
# 장비: 같은 구간에서 같은 분에 끝난(죽은) 선수들의 장비 등급 중앙값과의 차이
exp = d[d.died].groupby(['band', 'minB']).gradeAvg.median()
d['gearExp'] = [exp.get((b, m), np.nan) for b, m in zip(d.band, d.minB)]
d['gearGap'] = d.gradeAvg - d.gearExp
# 나를 죽인 선수의 장비 차이(그 선수도 자기 끝난 시간 기준으로 맞춘 값)
key = d.set_index(['gameId', 'row']).gearGap
d['killerGap'] = [key.get((g, int(r)), np.nan) if pd.notna(r) else np.nan for g, r in zip(d.gameId, d.killerRow)]
d['gapVsKiller'] = np.where(d.died & (d.killer == 'player'), d.gearGap - d.killerGap, np.nan)
d['unspent'] = (d.totalGainVFCredit - d.totalUseVFCredit).clip(lower=0)
d['useShare'] = d.totalUseVFCredit / d.totalGainVFCredit.replace(0, np.nan)
d['cam'] = d.addTelephotoCamera.fillna(0) + d.addSurveillanceCamera.fillna(0)
d['campm'] = d.cam / d.mins; d['dronepm'] = d.useReconDrone / d.mins; d['tacpm'] = d.tacticalSkillUseCount / d.mins
d['ccpm'] = d.ccTimeToPlayer / d.mins; d['KA'] = d.playerKill + d.playerAssistant; d['kpm'] = d.KA / d.mins
d['dpm'] = d.damageToPlayer / d.mins; d['trade'] = d.damageToPlayer / d.damageFromPlayer.clip(lower=1); d['mpm'] = d.damageToMonster / d.mins
d['vpm'] = d.viewContribution / d.mins; d['kp'] = (d.KA / d.teamKill.replace(0, np.nan)).clip(upper=1)
d['legpm'] = d.craftLegend / d.mins; d['early'] = ((d.mins < 10) & d.died).astype(float)
d['wlvpm'] = d.bestWeaponLevel / d.mins; d['packs'] = d.usedNormalHealPack.fillna(0) + d.usedReinforcedHealPack.fillna(0) + d.usedNormalShieldPack.fillna(0)
# 상황(판마다 0/1): 장비가 뒤처진 채 죽음, 크레딧을 남긴 채 죽음, 나를 죽인 선수보다 장비가 뒤처짐
d['gearBehind'] = np.where(d.died, (d.gearGap <= -0.4).astype(float), np.nan)
d['hoard'] = np.where(d.died, (d.unspent >= 300).astype(float), np.nan)
d['killerAhead'] = np.where(d.gapVsKiller.notna(), (d.gapVsKiller <= -0.4).astype(float), np.nan)
d.to_pickle('rel/v2b.pkl')
M = ['early', 'kpm', 'dpm', 'trade', 'mpm', 'vpm', 'kp', 'campm', 'dronepm', 'tacpm', 'ccpm', 'useShare', 'unspent', 'legpm', 'gearGap', 'gapVsKiller',
     'gearBehind', 'hoard', 'killerAhead', 'wlvpm', 'packs']
def within(g, x, y):
    out = []
    for _, s in g.groupby(['band', 'rank']):
        s = s[[x, y]].dropna()
        if len(s) > 200: out.append((s[x].rank().corr(s[y].rank()), len(s)))
    return np.average([c for c, _ in out], weights=[n for _, n in out]) if out else np.nan
res = []
for m in M:
    s = d[[m, 'rpIn', 'rankGood', 'band', 'plus', 'rank']].dropna()
    rank_r = np.mean([s[s.band == b][m].rank().corr(s[s.band == b].rankGood.rank()) for b in ['low', 'mid', 'high']])
    pm = (s[s.plus][m].mean() - s[~s.plus][m].mean()) / s[m].std()
    res.append((m, round(within(s, m, 'rpIn'), 3), round(rank_r, 3), round(pm, 3), round(s[m].mean(), 3), len(s)))
print(pd.DataFrame(res, columns=['지표', '같은등수안 RP상관', '등수상관', '플러스-마이너스(sd)', '평균', 'n']).to_string())
print('장비 기대값 예시(high):', exp.loc['high'].loc[[5, 10, 15, 20, 25]].round(2).to_dict())
print('남긴 크레딧 분포(죽은 판):', d[d.died].unspent.quantile([.25, .5, .75, .9]).round(0).to_dict())
print('상황 비율:', d[['gearBehind', 'hoard', 'killerAhead']].mean().round(3).to_dict())
