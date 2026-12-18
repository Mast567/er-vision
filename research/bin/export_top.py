# 상위 랭커 분석 결과를 보고서용 파일로. 일반 선수 시즌 분포(지난 시즌, 30판 이상 132명)도 같은 방식으로 나란히 둔다.
import json, pandas as pd
R = json.load(open('rel/top_results.json'))
code = lambda f: {'label': f, 'value': open('bin/' + f).read(), 'type': 'code', 'lang': 'python'}
meta = [{'label': '표본', 'value': f"이번 시즌(시즌 ID 43) 통합 랭킹 300위 안에서 120명을 무작위로 뽑아, 시즌 통계와 최근 랭크 2판의 상세를 받음 ({R['meta']['games']}판, 그 판의 선수 기록 {R['meta']['rows']:,}줄). 2026-11-29. 닉네임은 저장하지 않음. 최근 판은 '지금 상위권'이라는 조건 때문에 평소보다 잘한 판으로 치우침."},
        code('sample_top.py'), code('analyze_top.py'), code('export_top.py')]
def out(name, rows): json.dump({'rows': rows, 'meta': meta}, open(f'rel/out/{name}.json', 'w'), ensure_ascii=False)
out('top_lobby', [{'metric': r['metric'], 'top': r['top'], 'rest': r['rest'], 'ratio': r['ratio'], 'diff': r['diff'], 'lo': r['lo'], 'hi': r['hi'], 'better': r['better']} for r in R['lobby']])
P = pd.read_json('data/players.jsonl', lines=True); P = P[P.totalGames >= 30].copy()
P['winRate'] = P.totalWins / P.totalGames; P['ka'] = P.averageKills + P.averageAssistants
gq = lambda c: [round(float(P[c].quantile(f)), 3) for f in (.1, .25, .5, .75, .9)]
gen = {'games': gq('totalGames'), 'winRate': gq('winRate'), 'top3': gq('top3'), 'avgRank': gq('averageRank'), 'avgKills': gq('averageKills'), 'ka': gq('ka')}
names = {'winRate': '1등 비율', 'top3': 'TOP3 비율', 'avgRank': '평균 등수', 'avgKills': '판당 킬', 'ka': '판당 킬+어시'}
rows = []
for k, n in names.items():
    for who, q, cnt in [('상위 300위 랭커 (이번 시즌)', R['season'][k], R['season']['n']), ('일반 선수 (지난 시즌)', gen[k], int(len(P)))]:
        rows.append({'stat': n, 'group': who, 'p10': q[0], 'p25': q[1], 'p50': q[2], 'p75': q[3], 'p90': q[4], 'n': cnt})
out('top_season', rows)
F = R['formula']
# 공식(게임 안 RP = 등수 점수 + 킬 점수 + 기타)과 상위 로비에서 3점 이내로 맞는 비율
out('top_formula', [{'term': f'{i+1}등 {kind}', 'value': v} for kind, key in [('등수 점수', 'rankPts'), ('제거 단가', 'elimPts'), ('1일차 빈사 단가', 'day1DownPts')]
    for i, v in enumerate(F[key])] + [{'term': '브레이크 1회', 'value': F['breakPts']}, {'term': '3점 이내 비율', 'value': F['within3']}, {'term': '평균 입장료', 'value': F['entry']}])
print(json.dumps(rows[:4], ensure_ascii=False)); print(gen)
