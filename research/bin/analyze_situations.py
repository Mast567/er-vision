# 상황 세 가지를 검증한다 (화면 출력). 입력: rel/v2b.pkl (analyze_v2.py 출력)
#  1) 앞서다 역전: 10분에 팀 킬이 로비 1~2위였는데 5등 이하로 끝남
#  2) TOP3에서 1등 못 함: 3등 안에 들었는데 1등이 아님
#  3) 같은 유형에게 반복해서 죽음: 원거리/근거리 무기에게 죽은 비율이 로비 구성으로 기대되는 비율보다 높음
# 각 상황에서 "잘 된 판"과 "안 된 판"을 가르는 습관이 있는지: 같은 구간·같은 생존 시간(분) 안 비교로 생존 시간 효과를 뺀다.
import json, warnings, numpy as np, pandas as pd
warnings.filterwarnings('ignore')
d = pd.read_pickle('rel/v2b.pkl')
WMAP = {'Glove': 1, 'Tonfa': 2, 'Bat': 3, 'Whip': 4, 'HighAngleFire': 5, 'DirectFire': 6, 'Bow': 7, 'CrossBow': 8, 'Pistol': 9, 'AssaultRifle': 10, 'SniperRifle': 11, 'Hammer': 13, 'Axe': 14,
        'OneHandSword': 15, 'TwoHandSword': 16, 'Polearm': 17, 'DualSword': 18, 'Spear': 19, 'Nunchaku': 20, 'Rapier': 21, 'Guitar': 22, 'Camera': 23, 'Arcana': 24, 'VFArm': 25}
RNG = {w['type']: w['attackRange'] >= 4 for w in json.load(open('official/WeaponTypeInfo.json'))}
RNG_BY_CODE = {c: RNG.get(t) for t, c in WMAP.items()}
d['ranged'] = d.bestWeapon.map(RNG_BY_CODE)
H = ['kpm', 'dpm', 'trade', 'mpm', 'gearGap', 'vpm', 'campm', 'dronepm', 'unspent', 'tacpm', 'kp']
def eff(sub, flag, metrics, by_time=True):
    # flag=True(잘 된 판) vs False. 같은 구간·같은 분 안에서 표준화 차이를 판수로 가중 평균
    out = {}
    for m in metrics:
        vals = []
        groups = sub.groupby(['band', 'minB']) if by_time else sub.groupby('band')
        for _, s in groups:
            s = s[[m, flag]].dropna(); a, b = s[s[flag]][m], s[~s[flag]][m]
            if len(a) >= 20 and len(b) >= 20 and s[m].std() > 0: vals.append(((a.mean() - b.mean()) / s[m].std(), len(s)))
        out[m] = round(np.average([v for v, _ in vals], weights=[n for _, n in vals]), 3) if vals else None
    return out

# ---- 1) 앞서다 역전
t = d.groupby(['gameId', 'teamNumber']).agg(tk10=('tk10', 'max'), trank=('rank', 'min'), alive10=('mins', 'max')).reset_index()
t = t[t.alive10 >= 10]
t['tkRank'] = t.groupby('gameId').tk10.rank(ascending=False, method='min')
lead = t[t.tkRank <= 2]
print('1) 10분 팀 킬 로비 1~2위 팀', len(lead), '· 최종 3등 안', round((lead.trank <= 3).mean(), 3), '· 5등 이하(역전)', round((lead.trank >= 5).mean(), 3))
L = d.merge(lead[['gameId', 'teamNumber', 'trank']], on=['gameId', 'teamNumber'])
L = L[L.mins >= 10].copy(); L['kept'] = L.trank <= 3
L = L[(L.trank <= 3) | (L.trank >= 5)]
print('   지킨 판 vs 역전당한 판, 같은 생존 시간 안 차이(sd):', eff(L, 'kept', H))
print('   (생존 시간을 안 맞추면):', eff(L, 'kept', H, by_time=False))

# ---- 2) TOP3에서 1등 못 함
T = d[d['rank'] <= 3].copy(); T['won'] = T['rank'] == 1
print('2) TOP3 판', len(T), '· 1등 비율', round(T.won.mean(), 3))
# 1등은 끝까지 살아서 생존 시간이 다르다 → 분당 값과 시간 맞춘 장비만, 구간 안 비교(시간 맞추기는 불가: 1등은 늘 마지막)
print('   1등 vs 2~3등, 구간 안 차이(sd):', eff(T, 'won', H, by_time=False))
# 팀 단위: 우리 팀 평균 장비 vs 1등 팀 (같은 판)
tm = T.groupby(['gameId', 'teamNumber']).agg(gear=('gearGap', 'mean'), rank=('rank', 'min'), kpm=('kpm', 'mean'), trade=('trade', 'mean'), mpm=('mpm', 'mean')).reset_index()

# ---- 3) 같은 유형에게 죽음
D = d[d.died & (d.killer == 'player') & d.killerWeapon.isin(RNG.keys())].copy()
D['byRanged'] = D.killerWeapon.map(RNG)
enemy = d.groupby('gameId').apply(lambda g: g.set_index('teamNumber').ranged)
# 판마다 상대 팀 선수 중 원거리 비율 (기대값)
comp = d.groupby(['gameId', 'teamNumber']).ranged.agg(['sum', 'count']).reset_index()
tot = d.groupby('gameId').ranged.agg(['sum', 'count']).rename(columns={'sum': 'gs', 'count': 'gc'}).reset_index()
comp = comp.merge(tot, on='gameId'); comp['expRanged'] = (comp.gs - comp['sum']) / (comp.gc - comp['count'])
D = D.merge(comp[['gameId', 'teamNumber', 'expRanged']], on=['gameId', 'teamNumber'])
print('3) 원거리에게 죽은 비율', round(D.byRanged.mean(), 3), '· 로비 구성 기대', round(D.expRanged.mean(), 3))
for mine in [True, False]:
    s = D[D.ranged == mine]
    print('   내가', '원거리' if mine else '근거리', ': 원거리에게 죽음', round(s.byRanged.mean(), 3), '기대', round(s.expRanged.mean(), 3), 'n', len(s))
# 원거리에게 죽은 판 vs 근거리에게 죽은 판: 같은 생존 시간 안에서 습관 차이 (상황마다 처방이 다른지)
D['byMelee'] = ~D.byRanged
print('   근거리에게 죽음 vs 원거리에게 죽음, 같은 생존 시간 안 차이(sd):', eff(D, 'byMelee', H))
