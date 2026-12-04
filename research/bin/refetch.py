# 이미 모은 300판의 상세를 다시 받아 시야·받은 피해·크레딧 칸을 더한다. 닉네임 등 개인 정보는 저장하지 않는다.
import json, time, urllib.request, sys, os
GAP = 1.0; last = [0.0]
def get(path):
    for _ in range(4):
        w = last[0] + GAP - time.time()
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://open-api.bser.io' + path, headers={'accept': 'application/json', 'x-api-key': os.environ.get('ER_API_KEY', '')}), timeout=40).read())
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(10 if e.code == 429 else 5)
        except Exception: time.sleep(5)
    return None
keep = ['gameId', 'teamNumber', 'gameRank', 'mmrBefore', 'mmrGain', 'mmrGainInGame', 'mmrLossEntryCost', 'mmrAvg', 'playerKill', 'playerAssistant', 'playerDeaths', 'teamKill', 'teamElimination',
        'damageToPlayer', 'damageFromPlayer', 'viewContribution', 'totalGainVFCredit', 'playTime', 'characterNum', 'killsPhaseOne', 'deathsPhaseOne']
ids = [json.loads(l)['gameId'] for l in open('data/games.jsonl')]
out = open('data/games2.jsonl', 'w'); n = 0
for gid in ids:
    d = get(f'/v1/games/{gid}')
    if not d or len(d.get('userGames', [])) < 20: continue
    out.write(json.dumps({'gameId': gid, 'rows': [{k: p.get(k) for k in keep} for p in d['userGames']]}) + '\n'); out.flush(); n += 1
    if n % 25 == 0: print(n, flush=True)
print('done', n)
