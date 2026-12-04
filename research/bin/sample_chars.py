# 실험체 가이드용 큰 표본: 이번 시즌(시즌 ID 43) 랭크 판을 MMR 구간이 고르게 모이도록 눈덩이 방식으로 모은다.
# 닉네임은 다음 사람을 찾는 데만 메모리에 두고 저장하지 않는다. 다시 실행하면 이미 받은 판은 건너뛴다.
import json, os, random, sys, time, urllib.request, urllib.parse
OUT = 'data/chars_games.jsonl'; GOAL = int(sys.argv[1]) if len(sys.argv) > 1 else 4000; GAP = 0.4; SEASON = 43
last = [0.0]; calls = [0]
def get(path):
    for _ in range(4):
        w = last[0] + GAP - time.time()
        if w > 0: time.sleep(w)
        last[0] = time.time(); calls[0] += 1
        try: return json.loads(urllib.request.urlopen(urllib.request.Request('https://open-api.bser.io' + path, headers={'accept': 'application/json', 'x-api-key': os.environ.get('ER_API_KEY', '')}), timeout=40).read())
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(10 if e.code == 429 else 5)
        except Exception: time.sleep(5)
    return None
keep = ['gameId', 'teamNumber', 'gameRank', 'mmrBefore', 'mmrGain', 'mmrGainInGame', 'mmrLossEntryCost', 'mmrAvg', 'playerKill', 'playerAssistant', 'playerDeaths', 'teamKill', 'teamElimination',
        'damageToPlayer', 'damageFromPlayer', 'damageToMonster', 'viewContribution', 'totalGainVFCredit', 'playTime', 'duration', 'characterNum', 'characterLevel', 'bestWeapon', 'bestWeaponLevel',
        'traitFirstCore', 'traitFirstSub', 'traitSecondSub', 'tacticalSkillGroup', 'placeOfStart', 'routeIdOfStart', 'killsPhaseOne', 'killsPhaseTwo', 'killsPhaseThree', 'deathsPhaseOne',
        'deathsPhaseTwo', 'deathsPhaseThree', 'preMade', 'victory', 'escapeState', 'giveUp', 'startDtm']
seen = set()
if os.path.exists(OUT):
    for l in open(OUT): seen.add(json.loads(l)['gameId'])
f = open(OUT, 'a'); n = len(seen)
bucket = lambda m: min(int(m) // 500, 18)
cover = {}; frontier = []; seen_p = set(); tried = [0]
# 시작점: 상위 랭커 몇 명 + 앞서 모은 판의 중간 MMR 판 (닉네임은 새로 조회)
top = get(f'/v1/rank/top/{SEASON}/3')['topRanks']
for p in random.sample(top, 20): frontier.append((p['nickname'], p['mmr']))
start = time.time()
while frontier and n < GOAL:
    # 절반은 덜 모인 MMR 구간에서, 절반은 무작위로 (드문 구간만 쫓다가 랭크를 안 하는 사람에게 호출을 낭비하지 않게)
    if random.random() < 0.5:
        frontier.sort(key=lambda x: (cover.get(bucket(x[1]), 0), random.random())); nick, _ = frontier.pop(0)
    else:
        nick, _ = frontier.pop(random.randrange(len(frontier)))
    tried[0] += 1
    u = get('/v1/user/nickname?query=' + urllib.parse.quote(nick))
    if not u or not u.get('user'): continue
    lst = get(f"/v1/user/games/uid/{u['user']['userId']}")
    ranked = [g for g in (lst or {}).get('userGames', []) if g.get('matchingMode') == 3 and g.get('seasonId') == SEASON and g['gameId'] not in seen][:2]
    for g in ranked:
        seen.add(g['gameId'])
        d = get(f"/v1/games/{g['gameId']}")
        if not d or len(d.get('userGames', [])) < 20: continue
        rows = [{k: q.get(k) for k in keep} for q in d['userGames']]
        f.write(json.dumps({'gameId': g['gameId'], 'rows': rows}) + '\n'); f.flush(); n += 1
        b = bucket(rows[0].get('mmrAvg') or 0); cover[b] = cover.get(b, 0) + 1
        # 로비에서 MMR이 가장 높은 2명·낮은 2명·무작위 2명을 다음 후보로
        ps = sorted([q for q in d['userGames'] if q.get('mmrBefore') and q.get('nickname')], key=lambda q: q['mmrBefore'])
        for q in ps[:2] + ps[-2:] + random.sample(ps, min(2, len(ps))):
            if q['nickname'] not in seen_p: seen_p.add(q['nickname']); frontier.append((q['nickname'], q['mmrBefore']))
        if n % 25 == 0: print(n, '판', round((time.time() - start) / 60, 1), '분', calls[0], '호출', tried[0], '명 시도', len(frontier), '후보', flush=True)
print('done', n, calls[0])
