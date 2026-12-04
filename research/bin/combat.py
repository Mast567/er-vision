import json, statistics as st, collections, sys
TIERS = [(0,'iron'),(600,'bronze'),(1400,'silver'),(2400,'gold'),(3600,'platinum'),(5000,'diamond'),(6400,'meteorite'),(7600,'mithril')]
tier = lambda m: [n for lo, n in TIERS if m >= lo][-1]
src = sys.argv[1]
rows = [r for l in open(src) for r in json.loads(l)['rows'] if r.get('playTime') and r.get('mmrBefore') is not None]
by = collections.defaultdict(list)
for r in rows: by[tier(r['mmrBefore'])].append(r)
out = {}
for _, t in TIERS:
    R = by[t]; n = len(R)
    ka = sum(r['playerKill'] + r['playerAssistant'] for r in R); d = sum(r['playerDeaths'] for r in R); tk = sum(r['teamKill'] for r in R)
    mins = sum(r['playTime'] for r in R) / 60
    o = {'n': n, 'ka': round(ka / n, 2), 'deaths': round(d / n, 2), 'kda': round(ka / d, 2), 'kp': round(ka / tk, 3), 'dmg': round(sum(r['damageToPlayer'] for r in R) / n), 'dpm': round(sum(r['damageToPlayer'] for r in R) / mins)}
    if 'viewContribution' in R[0]:
        V = [r for r in R if r.get('viewContribution') is not None]
        o['vision'] = round(sum(r['viewContribution'] for r in V) / len(V), 1); o['vpm'] = round(sum(r['viewContribution'] for r in V) / (sum(r['playTime'] for r in V) / 60), 2)
        T = [r for r in R if r.get('damageFromPlayer') is not None]; o['taken'] = round(sum(r['damageFromPlayer'] for r in T) / len(T))
        C = [r for r in R if r.get('totalGainVFCredit') is not None]; o['credits'] = round(sum(r['totalGainVFCredit'] for r in C) / len(C)) if C else None
    # 한 판당 표준편차 (오차 계산용)
    o['sd'] = {'ka': round(st.pstdev([r['playerKill'] + r['playerAssistant'] for r in R]), 2), 'deaths': round(st.pstdev([r['playerDeaths'] for r in R]), 2)}
    out[t] = o
print(json.dumps(out, ensure_ascii=False, indent=0))
# 선수 사이 퍼짐: 시즌 통계 132명의 판당 킬+어시를 가운데 값 대비 비율로
P = [json.loads(l) for l in open('data/players.jsonl')]
P = [p for p in P if p.get('totalGames', 0) >= 30]
ka = sorted(p['averageKills'] + p['averageAssistants'] for p in P); med = st.median(ka)
q = lambda f: ka[int(f * (len(ka) - 1))]
print('선수', len(P), '판당 킬+어시 10/25/50/75/90%', [round(q(f), 2) for f in (.1, .25, .5, .75, .9)], '가운데 대비', [round(q(f) / med, 2) for f in (.1, .25, .75, .9)])
