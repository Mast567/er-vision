# 습관·상황 피드백용 표본 (v0.8): 이번 시즌 랭크 판을 MMR 구간이 고르게 모이도록 눈덩이 방식으로 모은다.
# sample_chars.py 와 같은 방식이지만, 경기 기록 칸을 거의 다 남긴다 (장비 등급, 분당 크레딧 획득·사용, 팀 다운, 카메라·드론 등).
# 개인정보: 닉네임과 킬러 닉네임(killDetail, killDetail2, killDetail3)은 저장하지 않는다.
#   나를 죽인 선수는 같은 판 안의 줄 번호(killerRow, killerRow2, killerRow3)로만 남긴다. 다음 선수를 찾는 닉네임은 메모리에만 둔다.
# 실행: research/ 에서  python3 bin/sample_v2.py [목표 판수]   (키는 환경 변수 ER_API_KEY 또는 네트워크 비밀값)
import json, os, random, sys, time, urllib.request, urllib.parse

OUT = 'data/games_v2.jsonl'
GOAL = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
GAP = 0.4  # 운영 서버와 같은 키를 쓰므로 줄이지 않는다
SEASON = 43
NAME_KEYS = {'nickname', 'killDetail', 'killDetail2', 'killDetail3'}
# 분석에 쓰지 않는 큰 칸 (용량만 차지)
DROP = {'scoredPoint', 'skillOrderInfo', 'itemTransferredConsole', 'itemTransferredDrone', 'eventMissionResult', 'getBoriReward',
        'gimmickEvidenceLockerCount', 'gimmickEvidenceLockerItem', 'guideRobotWeatherDropPickUpCount', 'restrictedOverrideList',
        'questStepClear', 'boughtInfusion', 'useGadget', 'afkDtm', 'giveupDtm', 'expireDtm', 'language'}
last = [0.0]
calls = [0]


def get(path):
    for _ in range(4):
        w = last[0] + GAP - time.time()
        if w > 0:
            time.sleep(w)
        last[0] = time.time()
        calls[0] += 1
        try:
            req = urllib.request.Request('https://open-api.bser.io' + path,
                                         headers={'accept': 'application/json', 'x-api-key': os.environ.get('ER_API_KEY', 'proxy')})
            return json.loads(urllib.request.urlopen(req, timeout=40).read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(10 if e.code == 429 else 5)
        except Exception:
            time.sleep(5)
    return None


def clean(rows):
    # 킬러 닉네임 → 같은 판 줄 번호. 그다음 닉네임 칸을 모두 지운다
    idx = {r.get('nickname'): i for i, r in enumerate(rows) if r.get('nickname')}
    out = []
    for r in rows:
        c = {k: v for k, v in r.items() if k not in NAME_KEYS and k not in DROP}
        for src, dst in (('killDetail', 'killerRow'), ('killDetail2', 'killerRow2'), ('killDetail3', 'killerRow3')):
            c[dst] = idx.get(r.get(src))
        out.append(c)
    return out


os.makedirs('data', exist_ok=True)
seen = set()
if os.path.exists(OUT):
    for line in open(OUT):
        seen.add(json.loads(line)['gameId'])
f = open(OUT, 'a')
n = len(seen)
bucket = lambda m: min(int(m) // 500, 18)
cover = {}
frontier = []
seen_p = set()
top = get(f'/v1/rank/top/{SEASON}/3')['topRanks']
for p in random.sample(top, 20):
    frontier.append((p['nickname'], p['mmr']))
start = time.time()
while frontier and n < GOAL:
    # 절반은 덜 모인 MMR 구간에서, 절반은 무작위로
    if random.random() < 0.5:
        frontier.sort(key=lambda x: (cover.get(bucket(x[1]), 0), random.random()))
        nick, _ = frontier.pop(0)
    else:
        nick, _ = frontier.pop(random.randrange(len(frontier)))
    u = get('/v1/user/nickname?query=' + urllib.parse.quote(nick))
    if not u or not u.get('user'):
        continue
    lst = get(f"/v1/user/games/uid/{u['user']['userId']}")
    ranked = [g for g in (lst or {}).get('userGames', []) if g.get('matchingMode') == 3 and g.get('seasonId') == SEASON and g['gameId'] not in seen][:2]
    for g in ranked:
        seen.add(g['gameId'])
        d = get(f"/v1/games/{g['gameId']}")
        if not d or len(d.get('userGames', [])) < 20:
            continue
        raw = d['userGames']
        f.write(json.dumps({'gameId': g['gameId'], 'rows': clean(raw)}) + '\n')
        f.flush()
        n += 1
        b = bucket(raw[0].get('mmrAvg') or 0)
        cover[b] = cover.get(b, 0) + 1
        ps = sorted([q for q in raw if q.get('mmrBefore') and q.get('nickname')], key=lambda q: q['mmrBefore'])
        for q in ps[:2] + ps[-2:] + random.sample(ps, min(2, len(ps))):
            if q['nickname'] not in seen_p:
                seen_p.add(q['nickname'])
                frontier.append((q['nickname'], q['mmrBefore']))
        if n % 50 == 0:
            print(n, '판', round((time.time() - start) / 60, 1), '분', calls[0], '호출', len(frontier), '후보', flush=True)
print('done', n, calls[0], flush=True)
