# games_v2.jsonl → analyze_guide.py 입력 모양(data/chars_games_v2.jsonl). 가이드에 쓰는 칸 + 장비 평균 등급(gradeAvg)만 남긴다.
import json
KEEP = ['gameId', 'teamNumber', 'gameRank', 'mmrBefore', 'mmrGain', 'mmrGainInGame', 'mmrLossEntryCost', 'mmrAvg', 'playerKill', 'playerAssistant', 'playerDeaths', 'teamKill',
        'teamElimination', 'damageToPlayer', 'damageFromPlayer', 'damageToMonster', 'viewContribution', 'totalGainVFCredit', 'playTime', 'duration', 'characterNum',
        'characterLevel', 'bestWeapon', 'bestWeaponLevel', 'traitFirstCore', 'traitFirstSub', 'traitSecondSub', 'tacticalSkillGroup', 'placeOfStart', 'routeIdOfStart',
        'killsPhaseOne', 'killsPhaseTwo', 'killsPhaseThree', 'deathsPhaseOne', 'deathsPhaseTwo', 'deathsPhaseThree', 'preMade', 'victory', 'escapeState', 'giveUp', 'startDtm',
        'damageToPlayer_basic', 'damageToPlayer_skill', 'damageToPlayer_uniqueSkill', 'ccTimeToPlayer', 'teamRecover']
with open('data/chars_games_v2.jsonl', 'w') as f:
    for line in open('data/games_v2.jsonl'):
        g = json.loads(line)
        rows = []
        for r in g['rows']:
            o = {k: r.get(k) for k in KEEP}
            v = [x for x in (r.get('equipmentGrade') or {}).values() if isinstance(x, (int, float))]
            o['gradeAvg'] = sum(v) / len(v) if v else None
            rows.append(o)
        f.write(json.dumps({'gameId': g['gameId'], 'rows': rows}) + '\n')
print('ok')
