# 실험체 가이드 표본 4,000판을 다시 받아 역할 관련 칸(평타·스킬 딜, 치명타, CC, 회복·보호막 등)을 더한다. 닉네임은 저장하지 않는다.
import json, os, time, urllib.request
SRC = 'data/chars_games.jsonl'; OUT = 'data/chars_games2.jsonl'; GAP = 0.4; last = [0.0]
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
EXTRA = ['damageToPlayer_basic', 'damageToPlayer_skill', 'damageToPlayer_itemSkill', 'damageToPlayer_direct', 'damageToPlayer_uniqueSkill', 'damageToPlayer_trap', 'damageToPlayer_Shield',
         'damageFromPlayer_basic', 'damageFromPlayer_skill', 'criticalStrikeDamage', 'ccTimeToPlayer', 'healAmount', 'teamRecover', 'protectAbsorb', 'damageOffsetedByShield_Player',
         'skillAmp', 'skillLifeSteal', 'usedNormalHealPack', 'usedReinforcedHealPack', 'usedNormalShieldPack', 'usedReinforceShieldPack', 'damageFromMonster']
done = set()
if os.path.exists(OUT):
    for l in open(OUT): done.add(json.loads(l)['gameId'])
src = [json.loads(l) for l in open(SRC)]
f = open(OUT, 'a'); n = len(done); t0 = time.time()
for g in src:
    if g['gameId'] in done: continue
    d = get(f"/v1/games/{g['gameId']}")
    if not d: continue
    by = {(q.get('teamNumber'), q.get('characterNum'), q.get('gameRank')): q for q in d.get('userGames', [])}
    rows = []
    for r in g['rows']:
        q = by.get((r.get('teamNumber'), r.get('characterNum'), r.get('gameRank')), {})
        r = dict(r); r.update({k: q.get(k) for k in EXTRA}); rows.append(r)
    f.write(json.dumps({'gameId': g['gameId'], 'rows': rows}) + '\n'); f.flush(); n += 1
    if n % 200 == 0: print(n, '판', round((time.time() - t0) / 60, 1), '분', flush=True)
print('done', n)
