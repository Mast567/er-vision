# 코멘트 검증용 선수별 기록: 같은 선수의 랭크 판을 여러 개 모아, 지표가 그 선수의 "습관"으로 꾸준한지(판을 둘로 나눠도 같은지)와
# 연패 뒤 성적(틸트)을 본다. sample_v2 표본의 경기에서 선수를 골라 이번 시즌 랭크 기록을 받는다.
# 개인정보: 닉네임·UID는 조회에만 쓰고 저장하지 않는다. 결과에는 선수 일련번호와 필요한 숫자 칸만 남긴다.
# 실행: research/ 에서  python3 bin/sample_players.py [목표 선수 수]   (키는 환경 변수 ER_API_KEY 또는 네트워크 비밀값)
import json, os, random, sys, time, urllib.request, urllib.parse

OUT = 'data/players_v1.jsonl'
GOAL = int(sys.argv[1]) if len(sys.argv) > 1 else 350
GAP = 0.45  # 운영 서버와 같은 키를 쓰므로 sample_v2보다 조금 느리게
SEASON = 43
MIN_RANKED, MAX_RANKED, MAX_PAGES = 20, 80, 12
KEEP = ['gameId', 'startDtm', 'seasonId', 'matchingMode', 'gameRank', 'victory', 'characterNum', 'bestWeapon', 'bestWeaponLevel', 'characterLevel',
        'playerKill', 'playerAssistant', 'playerDeaths', 'teamKill', 'teamElimination', 'damageToPlayer', 'damageFromPlayer', 'damageToMonster',
        'viewContribution', 'playTime', 'duration', 'mmrBefore', 'mmrAfter', 'mmrGain', 'mmrGainInGame', 'mmrLossEntryCost', 'mmrAvg',
        'equipmentGrade', 'totalTKPerMin', 'totalGainVFCredit', 'totalUseVFCredit', 'crGetAnimal', 'crGetMutant', 'monsterKill',
        'addTelephotoCamera', 'addSurveillanceCamera', 'useReconDrone', 'useEmpDrone', 'tacticalSkillUseCount', 'ccTimeToPlayer',
        'craftLegend', 'craftMythic', 'craftEpic', 'teamDown', 'deathsPhaseOne', 'killsPhaseOne', 'killer', 'killerCharacter', 'killerWeapon',
        'placeOfStart', 'traitFirstCore', 'tacticalSkillGroup', 'preMade', 'premadeMatchingType', 'teamNumber', 'escapeState', 'gambit',
        'totalVFCredits', 'usedVFCredits']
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


def history(uid):
    # 최신순으로 페이지를 넘기며 이번 시즌 랭크 판만 모은다. 지난 시즌 판이 나오면 멈춘다
    out, nxt = [], None
    for _ in range(MAX_PAGES):
        res = get(f'/v1/user/games/uid/{uid}' + (f'?next={nxt}' if nxt else ''))
        if not res:
            break
        page = res.get('userGames') or []
        for g in page:
            if g.get('matchingMode') == 3 and g.get('seasonId') == SEASON:
                out.append({k: g.get(k) for k in KEEP})
        if any(g.get('matchingMode') == 3 and (g.get('seasonId') or 0) < SEASON for g in page):
            break
        nxt = res.get('next')
        if not nxt or len(out) >= MAX_RANKED:
            break
    return sorted(out, key=lambda g: g['startDtm'] or '')


os.makedirs('data', exist_ok=True)
done = sum(1 for _ in open(OUT)) if os.path.exists(OUT) else 0
f = open(OUT, 'a')
game_ids = [json.loads(line)['gameId'] for line in open('data/games_v2.jsonl')]
random.seed(11)
random.shuffle(game_ids)
seen = set()
start = time.time()
for gid in game_ids:
    if done >= GOAL:
        break
    d = get(f'/v1/games/{gid}')
    if not d or not d.get('userGames'):
        continue
    for p in random.sample(d['userGames'], min(3, len(d['userGames']))):
        nick = p.get('nickname')
        if not nick or nick in seen:
            continue
        seen.add(nick)
        u = get('/v1/user/nickname?query=' + urllib.parse.quote(nick))
        if not u or not u.get('user'):
            continue
        games = history(u['user']['userId'])
        if len(games) < MIN_RANKED:
            continue
        f.write(json.dumps({'p': done, 'games': games}) + '\n')
        f.flush()
        done += 1
        if done % 10 == 0:
            print(done, '명', round((time.time() - start) / 60, 1), '분', calls[0], '호출', flush=True)
print('done', done, calls[0], flush=True)
