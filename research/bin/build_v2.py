# sample_v2 표본(data/games_v2.jsonl)을 분석용 표(rel/v2.pkl)로 만든다. 한 줄 = 한 선수의 한 판.
import json, os, numpy as np, pandas as pd
os.makedirs('rel', exist_ok=True)
NUM = ['teamNumber', 'gameRank', 'mmrBefore', 'mmrGain', 'mmrGainInGame', 'mmrLossEntryCost', 'mmrAvg', 'characterNum', 'bestWeapon', 'playTime', 'duration',
       'playerKill', 'playerAssistant', 'playerDeaths', 'teamKill', 'teamElimination', 'damageToPlayer', 'damageFromPlayer', 'damageToMonster', 'viewContribution',
       'totalGainVFCredit', 'totalUseVFCredit', 'addTelephotoCamera', 'addSurveillanceCamera', 'removeTelephotoCamera', 'useReconDrone', 'useEmpDrone',
       'tacticalSkillUseCount', 'ccTimeToPlayer', 'craftLegend', 'craftMythic', 'craftEpic', 'teamDown', 'teamDownCanEliminate', 'teamDownCanNotEliminate',
       'deathsPhaseOne', 'killsPhaseOne', 'victory', 'monsterKill', 'crGetAnimal', 'crGetMutant', 'bestWeaponLevel', 'characterLevel', 'healAmount', 'protectAbsorb',
       'usedNormalHealPack', 'usedReinforcedHealPack', 'usedNormalShieldPack', 'creditRevivalCount', 'escapeState', 'killerRow', 'killerRow2', 'killerRow3',
       'useHyperLoop', 'useSecurityConsole', 'crUseRemoteDrone', 'kioskFromMaterialUseVFCredit', 'teamRecover', 'clutchCount', 'terminateCount']
rows = []
for line in open('data/games_v2.jsonl'):
    g = json.loads(line)
    for i, r in enumerate(g['rows']):
        o = {k: r.get(k) for k in NUM}
        o['gameId'] = g['gameId']; o['row'] = i
        gr = r.get('equipmentGrade') or {}
        vals = [v for v in gr.values() if isinstance(v, (int, float))]
        o['gradeAvg'] = float(np.mean(vals)) if vals else np.nan
        o['gradeN'] = len(vals)
        o['killer'] = r.get('killer'); o['killerWeapon'] = r.get('killerWeapon'); o['killerCharacter'] = r.get('killerCharacter')
        tk = r.get('totalTKPerMin') or []
        o['tk5'] = tk[4] if len(tk) > 4 else np.nan; o['tk10'] = tk[9] if len(tk) > 9 else np.nan
        gain, used = r.get('totalVFCredits') or [], r.get('usedVFCredits') or []
        o['credGainList'] = json.dumps(gain); o['credUsedList'] = json.dumps(used)
        rows.append(o)
d = pd.DataFrame(rows)
for k in NUM:
    d[k] = pd.to_numeric(d[k], errors='coerce')
d.to_pickle('rel/v2.pkl')
print(d.shape)
print(d[['gradeAvg', 'gradeN', 'totalUseVFCredit', 'addTelephotoCamera', 'useReconDrone', 'tacticalSkillUseCount', 'killerRow']].describe().T)
print(d.killer.value_counts().head())
