# results2.json 을 보고서용 파일(행 목록 + 만든 코드)로 나눈다. 원자료(선수별 줄)는 내보내지 않는다.
import json, os, numpy as np, pandas as pd
R = json.load(open('rel/results2.json')); os.makedirs('rel/out', exist_ok=True)
code = lambda f, lang='python': {'label': f, 'value': open('bin/' + f).read(), 'type': 'code', 'lang': lang}
base = [{'label': '표본', 'value': f"랭크 {R['meta']['games']}판 · 선수 기록 {R['meta']['rows']:,}줄 · 팀 {R['meta']['teams']:,}개 (시즌 ID 43: {R['meta']['seasons'].get('43', 0)}판, 41: {R['meta']['seasons'].get('41', 0)}판). 2026-11-25에 모은 판을 2026-11-29에 다시 받아 시야·받은 피해·크레딧 칸을 더함. 닉네임은 저장하지 않음."},
        code('build.py'), code('analyze_rel2.py'), code('kda.py'), code('export.py')]
def out(name, rows): json.dump({'rows': rows, 'meta': base}, open(f'rel/out/{name}.json', 'w'), ensure_ascii=False)
F = R['formula']
# 공식(게임 안 RP = 등수 점수 + 킬 점수 + 기타): 등수마다 등수 점수·제거 단가·1일차 빈사 단가, 브레이크 1회 3점
out('formula', [{'term': f'{i+1}등', 'kind': kind, 'value': v} for kind, key in [('등수 점수', 'rankPts'), ('제거 단가', 'elimPts'), ('1일차 빈사 단가', 'day1DownPts')]
    for i, v in enumerate(F[key])] + [{'term': '브레이크 1회', 'kind': '한 번당', 'value': F['breakPts']}])
out('fit', [{'what': '공식으로 3점 이내인 줄 비율', 'value': F['within3']}, {'what': '기타(남은 부분) 절댓값 평균', 'value': F['residMeanAbs']},
    {'what': '기타 표준편차', 'value': F['residSd']}, {'what': '기타와 팀−로비 MMR 순위상관', 'value': F['residVsGap']}, {'what': '킬 점수 재료가 있는 줄', 'value': F['known']},
    {'what': '경기 전·초반 정보로 설명되는 등수 몫', 'value': R['teamEarly']['r2']},
    {'what': '판 수', 'value': R['meta']['games']}, {'what': '선수 기록 줄', 'value': R['meta']['rows']}, {'what': '팀 수', 'value': R['meta']['teams']}])
out('lobby', [{'gap': r['label'], 'adj': r['resid'], 'n': r['n']} for r in R['gapAdj']])
order = ['KA','elim','kda','dmg','dpm','credits','taken','trade','k1','vision','vpm','teamGap','D','KP','d1']
rows = {r['key']: r for r in R['rows']}
out('metrics', [{'metric': rows[k]['name'], 'key': k, 'rpIn': rows[k]['rpIn'], 'rpInLo': (rows[k]['rpInCI'] or [None, None])[0], 'rpInHi': (rows[k]['rpInCI'] or [None, None])[1],
    'toKA': rows[k]['toKA'], 'toRank': rows[k]['toRank'], 'toSurv': rows[k]['toSurv']} for k in order])
M = R['matrix']; out('matrix', [{'a': M['names'][i], 'b': M['names'][j], 'r': M['values'][i][j]} for i in range(len(M['keys'])) for j in range(len(M['keys']))])
names = {'gap': '팀−로비 MMR', 'premade': '파티(함께 큐)', 'k1': '초반 킬(팀 합)', 'd1': '초반 데스(팀 합)'}
out('early', [{'factor': names[c['key']], 'beta': c['beta'], 'lo': c['lo'], 'hi': c['hi']} for c in R['teamEarly']['coef']])
lab = {'trade': '팀 딜 교환비', 'd1': '팀 초반 데스', 'k1': '팀 초반 킬', 'gap': '팀−로비 MMR', 'premade': '파티'}
out('placement', [{'factor': lab[f], 'bin': b['label'], 'avgRank': b['avgRank'], 'n': b['n']} for f in ['trade', 'd1', 'gap', 'premade', 'k1'] for b in R['bins'][f]])
out('bands', [{'band': band, 'metric': m, 'r': v, 'n': R['bandN'][band]} for band in R['bandOrder'] for m, v in R['bands'][band].items()])
out('role', [{'group': r['label'], 'KA': r['KA'], 'dmgShare': r['dmgShare'], 'rpInDev': r['rpInDev'], 'n': r['n']} for r in R['visionRole']])
# 관계도의 선: 각 선의 굵기는 위에서 잰 순위상관. basis = 어떤 비교로 쟀는지
E = []
def e(a, b, r, basis): E.append({'from': a, 'to': b, 'r': r, 'basis': basis})
e('팀−로비 MMR', '등수', rows['teamGap']['toRank'], '같은 티어 안 팀 단위')
e('초반 데스', '등수', rows['d1']['toRank'], '같은 티어 안')
e('초반 킬', '킬+어시', rows['k1']['toKA'], '같은 등수·티어 안')
e('분당 딜', '킬+어시', rows['dpm']['toKA'], '같은 등수·티어 안')
e('딜 교환비', '등수', rows['trade']['toRank'], '같은 티어 안')
e('딜 교환비', '킬+어시', rows['trade']['toKA'], '같은 등수·티어 안')
e('데스', '등수', rows['D']['toRank'], '같은 티어 안')
e('시야', '킬+어시', rows['vision']['toKA'], '같은 등수·티어 안')
e('생존 시간', '시야', rows['vision']['toSurv'], '같은 티어 안 (생존이 시야를 늘림)')
e('생존 시간', '크레딧', rows['credits']['toSurv'], '같은 티어 안 (생존이 크레딧을 늘림)')
df = pd.read_pickle('rel/df.pkl')
surv = float(np.average([(9 - x['rank']).rank().corr(x.mins.rank()) for _, x in df.groupby('tier')], weights=[len(x) for _, x in df.groupby('tier')]))
e('등수', '생존 시간', round(surv, 2), '같은 티어 안 (오래 살아남은 팀이 높은 등수)')
e('킬+어시', '게임 안 RP', rows['KA']['rpIn'], '같은 등수·티어 안')
e('제거', '게임 안 RP', rows['elim']['rpIn'], '같은 등수·티어 안')
e('등수', '게임 안 RP', 1.0, '등수 점수표 (규칙)')
out('edges', E)
for f in sorted(os.listdir('rel/out')): print(f, os.path.getsize('rel/out/' + f))
