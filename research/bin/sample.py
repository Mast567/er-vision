# 평가 기준용 표본: 랭크 경기 상세(24명씩)를 여러 MMR 구간에서 모은다. 원자료는 이 폴더 밖으로 내보내지 않는다(집계만 쓴다).
# 운영 사이트와 같은 API 키를 쓰므로 3초에 1회만 부른다.
import json, os, random, sys, time, urllib.request, urllib.parse
OUT = sys.argv[1]; GOAL_GAMES = int(sys.argv[2]); GAP = 3.0
SEASONS = {41, 43}   # 지난 시즌(시즌 12)과 이번 시즌(시즌 13)
last = [0.0]
def get(path):
    for attempt in range(4):
        wait = last[0] + GAP - time.time()
        if wait > 0: time.sleep(wait)
        last[0] = time.time()
        try:
            req = urllib.request.Request('https://open-api.bser.io' + path, headers={'x-api-key': os.environ.get('ER_API_KEY', ''), 'accept': 'application/json'})
            return json.loads(urllib.request.urlopen(req, timeout=40).read())
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(10); continue
            if e.code == 404: return None
            time.sleep(5)
        except Exception:
            time.sleep(5)
    return None
games_f = open(os.path.join(OUT, 'games.jsonl'), 'a')
seen_games, seen_players = set(), set()
bucket = lambda m: min(m // 500, 20)
cover = {}
frontier = []   # (닉네임 또는 None, UID 또는 None, mmr)
# 시작점: 이번 시즌 통합 랭킹 상위 선수 몇 명 (특정 개인에서 시작하지 않는다). 이후 로비의 높은·낮은 MMR 선수로 넓혀 간다
for p in random.sample(get('/v1/rank/top/43/3')['topRanks'], 10): frontier.append((p['nickname'], None, p['mmr']))
n_games = 0
while frontier and n_games < GOAL_GAMES:
    # 가장 덜 모인 MMR 구간의 플레이어부터
    frontier.sort(key=lambda x: (cover.get(bucket(x[2]), 0), random.random()))
    nick, uid, _ = frontier.pop(0)
    if uid is None:
        r = get('/v1/user/nickname?query=' + urllib.parse.quote(nick))
        if not r or not r.get('user'): continue
        uid = r['user']['userId']
    lst = get(f'/v1/user/games/uid/{uid}')
    if not lst: continue
    ranked = [g for g in lst.get('userGames', []) if g.get('matchingMode') == 3 and g.get('seasonId') in SEASONS and g['gameId'] not in seen_games][:2]
    for g in ranked:
        seen_games.add(g['gameId'])
        d = get(f"/v1/games/{g['gameId']}")
        if not d or len(d.get('userGames', [])) < 20: continue
        keep = ['gameId', 'teamNumber', 'gameRank', 'mmrBefore', 'mmrAfter', 'mmrGain', 'mmrGainInGame', 'mmrLossEntryCost', 'mmrAvg', 'playerKill', 'playerAssistant', 'playerDeaths',
                'teamKill', 'teamElimination', 'teamDown', 'damageToPlayer', 'playTime', 'preMade', 'premadeMatchingType', 'characterNum', 'killsPhaseOne', 'deathsPhaseOne', 'victory', 'escapeState', 'giveUp']
        rows = [{k: p.get(k) for k in keep} for p in d['userGames']]
        games_f.write(json.dumps({'gameId': g['gameId'], 'seasonId': g.get('seasonId'), 'start': g.get('startDtm'), 'rows': rows}) + '\n'); games_f.flush()
        n_games += 1
        b = bucket(rows[0]['mmrAvg'] or 0); cover[b] = cover.get(b, 0) + 1
        # 로비에서 MMR이 가장 높은 2명과 낮은 2명을 다음 후보로 (구간을 넓혀 간다)
        players = sorted([p for p in d['userGames'] if p.get('mmrBefore')], key=lambda p: p['mmrBefore'])
        for p in players[:2] + players[-2:]:
            if p.get('nickname') and p['nickname'] not in seen_players:
                seen_players.add(p['nickname']); frontier.append((p['nickname'], None, p['mmrBefore']))
    print(n_games, 'games', sorted(cover.items()), flush=True)
print('done', n_games)
