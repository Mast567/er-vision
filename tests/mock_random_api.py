#!/usr/bin/env python3
"""무작위 가짜 게임 API (서버 전체 시험용). 시드가 같으면 같은 데이터를 만든다.

- 닉네임 조회마다 새 임시 UID를 준다. /__rotate 후에는 예전 UID가 404(User Not Found)가 된다.
- 경기 목록·상세에 일정 확률로 429(Retry-After)를 섞고, 상세는 일정 확률로 404를 준다.
- /__truth 로 정답(닉네임별 경기 목록)을, /__add?nick=&n= 로 새 경기를 맨 앞에 추가한다.
사용: python3 tests/mock_random_api.py <포트> <시드>
"""
import datetime, json, os, random, re, sys, http.server, urllib.parse, threading

PORT, SEED = int(sys.argv[1]), int(sys.argv[2])
HARSH = float(os.environ.get('HARSH', '1'))   # 오류 확률 배수 (거친 시험용)
BURST = os.environ.get('BURST') == '1'        # 일부 경기(번호 % 5 == 0)는 상세 조회 처음 3번을 반드시 429로 돌려준다
R = random.Random(SEED)
LOCK = threading.Lock()
NICKS = ['알파', 'beta"q', '감마\\x']
STATE = {'next_game': 60000000, 'tokens': {}, 'calls': 0, 'detail_ok': set(), 'detail_404': set(), 'burst': {}}
USERS = {}


def new_game(nick, when):
    STATE['next_game'] += R.randint(1, 50)
    mode = R.choice([3, 3, 3, 2, 6, 8])
    before = R.randint(1000, 8000)
    gain, cost = R.randint(0, 150), -R.randint(0, 80)
    g = {
        'gameId': STATE['next_game'], 'nickname': nick, 'matchingMode': mode, 'matchingTeamMode': 3, 'seasonId': 41 if mode == 3 else 0,
        # when = 2026-10-01 0시부터 몇 시간째 (큰 값이어도 실제 날짜가 되게)
        'startDtm': (datetime.datetime(2026, 10, 1) + datetime.timedelta(hours=when, minutes=R.randint(0, 59))).strftime('%Y-%m-%dT%H:%M:00.000+0900'),
        'characterNum': R.randint(1, 30), 'gameRank': R.randint(1, 8), 'playerKill': R.randint(0, 10), 'playerAssistant': R.randint(0, 10),
        'playerDeaths': R.randint(0, 6), 'teamKill': R.randint(0, 20), 'teamElimination': R.randint(0, 12), 'damageToPlayer': R.randint(0, 50000), 'damageFromPlayer': R.randint(0, 50000),
        'teamDownCanEliminate': R.randint(0, 8), 'teamDownCanNotEliminate': R.randint(0, 8), 'breakCount': R.randint(0, 2),
        'playTime': R.randint(60, 1500), 'duration': 1500, 'placeOfStart': str(R.randint(1, 20)), 'placeOfDeath': str(R.randint(1, 20)),
        'killerCharacter': 'Legacy', 'deathDetails': json.dumps({str(R.randint(1, 30)): R.randint(1, 2)}), 'killDetails': json.dumps({}),
        'mmrBefore': before, 'mmrAfter': before + gain + cost, 'rankPoint': before + gain + cost, 'mmrGainInGame': gain, 'mmrLossEntryCost': cost,
        'mmrAvg': R.randint(1000, 8000), 'bestWeapon': R.randint(1, 25), 'traitFirstCore': 7100501, 'traitFirstSub': [7110101], 'traitSecondSub': [7211401],
        'tacticalSkillGroup': R.choice([30, 70]), 'routeIdOfStart': R.randint(1, 9999), 'teamNumber': R.randint(1, 8), 'preMade': R.randint(1, 3),
        'deathsPhaseOne': R.randint(0, 2), 'deathsPhaseTwo': 0, 'deathsPhaseThree': 0, 'viewContribution': R.randint(0, 60), 'totalGainVFCredit': R.randint(0, 2000),
        'equipmentGrade': R.choice([{str(k): R.randint(3, 6) for k in range(5)}, {}, None, {'0': 'x', '1': 5}])
    }
    # 참가자마다 경기 전 RP(mmrBefore)가 rankPoint(경기 후 RP)보다 앞에 온다(실제 응답 순서). 둘은 다른 값이다
    def player(name, team):
        b = R.randint(1000, 8000)
        return {'nickname': name, 'teamNumber': team, 'characterNum': R.randint(1, 30), 'mmrBefore': b, 'rankPoint': b + R.randint(-80, 200)}
    mates = [player(f'mate{R.randint(1, 9)}', g['teamNumber']) for _ in range(2)]
    others = [player(f'x{i}', (g['teamNumber'] % 8) + 1) for i in range(6)]
    g['_players'] = [{'nickname': nick, 'teamNumber': g['teamNumber'], 'characterNum': g['characterNum'], 'mmrBefore': g['mmrBefore'], 'rankPoint': g['rankPoint']}] + mates + others
    # 팀·로비 평균 정답: 경기 전 RP 평균을 JS Math.round처럼 반올림
    rnd_js = lambda x: int(x + 0.5) if x >= 0 else -int(-x + 0.5)
    team = [p['mmrBefore'] for p in g['_players'] if p['teamNumber'] == g['teamNumber']]
    g['_avg'] = [rnd_js(sum(team) / len(team)), rnd_js(sum(p['mmrBefore'] for p in g['_players']) / len(g['_players']))]
    # 10분 팀 킬 순위 재료: 생존 시간과 분마다 쌓인 팀 킬(짧은 목록·빈 칸도 섞는다)
    for p in g['_players']:
        p['playTime'] = R.choice([R.randint(60, 599), R.randint(600, 1500)])
        k = R.randint(0, 20)
        p['totalTKPerMin'] = R.choice([sorted(R.randint(0, k) for _ in range(R.randint(10, 20))), [0, 1], []])
    teams = {}
    for p in g['_players']:
        if p['playTime'] >= 600 and len(p['totalTKPerMin']) > 9:
            teams[p['teamNumber']] = max(teams.get(p['teamNumber'], 0), p['totalTKPerMin'][9])
    mine = teams.get(g['teamNumber'])
    g['_lead10'] = None if mine is None else 1 + sum(v > mine for v in teams.values())
    return g


for n in NICKS:
    k = R.randint(0, 130)
    USERS[n] = [new_game(n, 400 - i) for i in range(k)]   # 최신순


def public(g):
    return {k: v for k, v in g.items() if not k.startswith('_')}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj, status=200, headers=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def too_many(self, p):
        if R.random() < min(p * HARSH, 0.6):
            self.send({'message': 'Too Many Requests'}, 429, {'Retry-After': str(R.choice([0, 1]))})
            return True
        return False

    def do_GET(self):
        with LOCK:
            u = urllib.parse.urlparse(self.path)
            q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
            p = u.path
            if not p.startswith('/__'):   # 시험용 주소(/__calls 등)는 게임 API 호출 수에 넣지 않는다
                STATE['calls'] += 1
            if p == '/__truth':
                lead = {str(g['gameId']): g['_lead10'] for L in USERS.values() for g in L}
                avg = {str(g['gameId']): g['_avg'] for L in USERS.values() for g in L}
                return self.send({n: [public(g) for g in L] for n, L in USERS.items()} | {'_detailOk': sorted(STATE['detail_ok']), '_detail404': sorted(STATE['detail_404']), '_lead10': lead, '_avg': avg})
            if p == '/__calls':
                return self.send({'calls': STATE['calls']})
            if p == '/__rotate':
                STATE['tokens'] = {}
                return self.send({'ok': True})
            if p == '/__add':
                n = q['nick']
                USERS[n] = [new_game(n, 500 + i) for i in range(int(q['n']))][::-1] + USERS[n]
                return self.send({'ok': True, 'count': len(USERS[n])})
            if p == '/v1/user/nickname':
                n = q.get('query', '')
                if n not in USERS:
                    return self.send({'code': 404, 'message': 'Not Found'})
                tok = f'uid{R.randint(10**6, 10**7)}'
                STATE['tokens'][tok] = n
                return self.send({'code': 200, 'message': 'Success', 'user': {'nickname': n, 'userId': tok}})
            m = re.match(r'^/v1/user/games/uid/([^/]+)$', p)
            if m:
                if self.too_many(0.08):
                    return
                n = STATE['tokens'].get(urllib.parse.unquote(m.group(1)))
                if not n:
                    return self.send({'code': 404, 'message': 'User Not Found'})
                start = int(q.get('next', '0'))
                page = [public(g) for g in USERS[n][start:start + 10]]
                out = {'code': 200, 'message': 'Success', 'userGames': page}
                if start + 10 < len(USERS[n]):
                    out['next'] = start + 10
                return self.send(out)
            m = re.match(r'^/v1/games/(\d+)$', p)
            if m:
                if self.too_many(0.05):
                    return
                gid = int(m.group(1))
                if BURST and gid % 5 == 0 and STATE['burst'].get(gid, 0) < 3:
                    STATE['burst'][gid] = STATE['burst'].get(gid, 0) + 1
                    return self.send({'message': 'Too Many Requests'}, 429, {'Retry-After': '0'})
                if R.random() < min(0.1 * HARSH, 0.6):
                    STATE['detail_404'].add(gid)
                    return self.send({'code': 404, 'message': 'Not Found'})
                for L in USERS.values():
                    for g in L:
                        if g['gameId'] == gid:
                            STATE['detail_ok'].add(gid)
                            return self.send({'code': 200, 'message': 'Success', 'userGames': g['_players']})
                return self.send({'code': 404, 'message': 'Not Found'})
            if p == '/v2/data/Season':
                # 시즌 41(현재)부터 한 달씩 거슬러 올라가는 30개 시즌
                seasons = []
                for i, sid in enumerate(range(41, 11, -1)):
                    y, m = divmod(2026 * 12 + 9 - i, 12)
                    name = f'Season{(sid + 3) // 2}' if sid % 2 else f'Pre-Season{(sid + 4) // 2}'   # 41 = Season22(시즌 13), 40 = 그 프리 시즌
                    seasons.append({'seasonID': sid, 'seasonName': name, 'seasonStart': f'{y}-{m + 1:02d}-01 00:00:00',
                                    'seasonEnd': '2026-12-31 00:00:00' if sid == 41 else f'{y + (m + 1) // 12}-{(m + 1) % 12 + 1:02d}-01 00:00:00', 'isCurrent': 1 if sid == 41 else 0})
                return self.send({'code': 200, 'message': 'Success', 'data': seasons})
            if p == '/v2/data/Character':
                return self.send({'code': 200, 'message': 'Success', 'data': [{'code': i, 'name': f'C{i}', 'weaponRangeType': 'Melee'} for i in range(1, 31)]})
            if p == '/v2/data/Area':
                return self.send({'code': 200, 'message': 'Success', 'data': [{'code': i, 'name': f'A{i}'} for i in range(1, 21)]})
            if p.startswith('/v2/user/stats/uid/'):
                # 정규 시즌의 일부에만 공식 시즌 통계가 있다 (최근일수록 자주). 값은 UID와 시즌으로 정해진다
                uid, sid = p.split('/')[5], int(p.split('/')[6])
                r = random.Random(f'{uid}:{sid}')
                if sid % 2 == 0 or r.random() > (0.85 if sid >= 33 else 0.4):
                    return self.send({'code': 200, 'message': 'Success', 'userStats': []})
                n = r.randint(60, 240)
                chars = [{'characterCode': c, 'totalGames': r.randint(5, 40), 'wins': r.randint(0, 6), 'top3': r.randint(3, 15), 'top3Rate': round(r.uniform(.2, .5), 3), 'averageRank': round(r.uniform(3, 6), 2), 'maxKillings': r.randint(3, 14)} for c in r.sample(range(1, 31), 5)]
                return self.send({'code': 200, 'message': 'Success', 'userStats': [{
                    'mmr': max(300, r.randint(5800, 7900) - (41 - sid) * 180), 'rank': r.randint(800, 9000), 'rankSize': 52000, 'rankPercent': round(r.uniform(0.02, 0.2), 4),
                    'totalGames': n, 'totalWins': n // 9, 'averageRank': round(r.uniform(3.6, 5.2), 2), 'top3': round(r.uniform(0.3, 0.5), 3),
                    'averageKills': round(r.uniform(2, 5), 2), 'averageAssistants': round(r.uniform(2, 6), 2), 'averageHunts': round(r.uniform(15, 40), 1),
                    'top2': round(r.uniform(.18, .3), 3), 'top5': round(r.uniform(.5, .7), 3), 'top7': round(r.uniform(.8, .92), 3),
                    'totalDeaths': n * r.randint(15, 30) // 10, 'totalTeamKills': n * r.randint(40, 80) // 10, 'escapeCount': r.randint(0, 3), 'characterStats': chars}]})
            return self.send({'code': 404, 'message': 'Not Found'})


http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H).serve_forever()
