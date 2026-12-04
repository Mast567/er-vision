# 표본 경기의 선수 중 일부를 골라 지난 시즌(41 = 시즌 12) 공식 랭크 통계를 받는다. 3초에 1회.
# 닉네임은 조회에만 쓰고 저장하지 않는다. 결과 파일에는 통계 숫자만 남긴다.
import json, random, sys, time, urllib.request, urllib.parse, os
GAMES, OUT, N = sys.argv[1], sys.argv[2], int(sys.argv[3])
GAP = 3.0; last = [0.0]
def get(path):
    for _ in range(4):
        w = last[0] + GAP - time.time()
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            req = urllib.request.Request('https://open-api.bser.io' + path, headers={'x-api-key': os.environ.get('ER_API_KEY', ''), 'accept': 'application/json'})
            return json.loads(urllib.request.urlopen(req, timeout=40).read())
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(10); continue
            return None
        except Exception:
            time.sleep(5)
    return None
game_ids = [json.loads(l)['gameId'] for l in open(GAMES)]
random.seed(7); random.shuffle(game_ids)
out = open(OUT, 'a'); done = 0
for gid in game_ids:
    if done >= N: break
    d = get(f'/v1/games/{gid}')
    if not d: continue
    for p in random.sample(d['userGames'], 2):
        r = get('/v1/user/nickname?query=' + urllib.parse.quote(p['nickname']))
        if not r or not r.get('user'): continue
        s = get(f"/v2/user/stats/uid/{r['user']['userId']}/41/3")
        u = (s or {}).get('userStats') or []
        if not u: continue
        u = u[0]
        out.write(json.dumps({k: u.get(k) for k in ['mmr', 'rank', 'rankSize', 'rankPercent', 'totalGames', 'totalWins', 'averageRank', 'top3', 'averageKills', 'averageAssistants']}) + '\n'); out.flush()
        done += 1
    print(done, 'players', flush=True)
print('done', done)
