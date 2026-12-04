# 상위 랭커 표본: 이번 시즌 통합 랭킹 300위 안에서 120명을 뽑아 최근 랭크 2판의 상세와 시즌 통계를 받는다.
# 닉네임은 조회에만 쓰고 저장하지 않는다. 뽑힌 선수의 줄에는 focal=1, 순위대(rankBand)만 남긴다.
import json, random, time, urllib.request, urllib.parse, os
GAP = 1.0; last = [0.0]; SEASON = 43; random.seed(43)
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
        'damageToPlayer', 'damageFromPlayer', 'viewContribution', 'totalGainVFCredit', 'playTime', 'characterNum', 'killsPhaseOne', 'deathsPhaseOne', 'preMade', 'victory']
top = get(f'/v1/rank/top/{SEASON}/3')['topRanks'][:300]
pick = random.sample(top, 120)
games_f = open('data/top_games.jsonl', 'w'); stats_f = open('data/top_stats.jsonl', 'w'); seen = set(); n = 0
for i, p in enumerate(pick):
    band = '1~100위' if p['rank'] <= 100 else '101~200위' if p['rank'] <= 200 else '201~300위'
    u = get('/v1/user/nickname?query=' + urllib.parse.quote(p['nickname']))
    if not u or not u.get('user'): continue
    uid = u['user']['userId']
    st = get(f'/v2/user/stats/uid/{uid}/{SEASON}/3')
    s = ((st or {}).get('userStats') or [None])[0]
    if s: stats_f.write(json.dumps({'rankBand': band, 'mmr': s.get('mmr'), 'games': s.get('totalGames'), 'wins': s.get('totalWins'), 'avgRank': s.get('averageRank'), 'top3': s.get('top3'),
        'avgKills': s.get('averageKills'), 'avgAssists': s.get('averageAssistants'), 'avgHunts': s.get('averageHunts'), 'deaths': s.get('totalDeaths'), 'teamKills': s.get('totalTeamKills')}) + '\n'); stats_f.flush()
    lst = get(f'/v1/user/games/uid/{uid}')
    ranked = [g for g in (lst or {}).get('userGames', []) if g.get('matchingMode') == 3 and g.get('seasonId') == SEASON][:2]
    for g in ranked:
        if g['gameId'] in seen: continue
        seen.add(g['gameId'])
        d = get(f"/v1/games/{g['gameId']}")
        if not d or len(d.get('userGames', [])) < 20: continue
        rows = []
        for q in d['userGames']:
            r = {k: q.get(k) for k in keep}; r['focal'] = 1 if q.get('nickname') == p['nickname'] else 0; r['rankBand'] = band if r['focal'] else None; rows.append(r)
        games_f.write(json.dumps({'gameId': g['gameId'], 'start': g.get('startDtm'), 'rows': rows}) + '\n'); games_f.flush(); n += 1
    if (i + 1) % 10 == 0: print(i + 1, '명', n, '판', flush=True)
print('done', n)
