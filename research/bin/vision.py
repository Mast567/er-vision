import json, math, statistics as st, collections
TIERS = [(0,'iron'),(600,'bronze'),(1400,'silver'),(2400,'gold'),(3600,'platinum'),(5000,'diamond'),(6400,'meteorite'),(7600,'mithril')]
tier = lambda m: [n for lo, n in TIERS if m >= lo][-1]
rows = [r for l in open('data/games2.jsonl') for r in json.loads(l)['rows'] if r.get('playTime') and r.get('mmrBefore') is not None]
print('행', len(rows), '시야 있음', sum(r.get('viewContribution') is not None for r in rows), '받은 피해 있음', sum(r.get('damageFromPlayer') is not None for r in rows), '크레딧 있음', sum(r.get('totalGainVFCredit') is not None for r in rows))
by = collections.defaultdict(list)
for r in rows: by[tier(r['mmrBefore'])].append(r)
for _, t in TIERS:
    R = by[t]; V = [r for r in R if r.get('viewContribution') is not None]
    print(t, len(R), '시야', round(st.mean(r['viewContribution'] for r in V), 1), '받은피해', round(st.mean(r['damageFromPlayer'] for r in R if r.get('damageFromPlayer') is not None)),
          '크레딧', round(st.mean(r['totalGainVFCredit'] for r in R if r.get('totalGainVFCredit') is not None)) if any(r.get('totalGainVFCredit') is not None for r in R) else None)
def rank(xs):
    o = sorted(range(len(xs)), key=lambda i: xs[i]); rk = [0]*len(xs); i = 0
    while i < len(o):
        j = i
        while j+1 < len(o) and xs[o[j+1]] == xs[o[i]]: j += 1
        for k in range(i, j+1): rk[o[k]] = (i+j)/2
        i = j+1
    return rk
def sp(a, b):
    a, b = rank(a), rank(b); ma, mb = st.mean(a), st.mean(b)
    return sum((x-ma)*(y-mb) for x, y in zip(a, b)) / math.sqrt(sum((x-ma)**2 for x in a) * sum((y-mb)**2 for y in b))
for k, f in [('시야', lambda r: r['viewContribution']), ('분당 시야', lambda r: r['viewContribution'] / (r['playTime']/60)), ('받은 피해', lambda r: r['damageFromPlayer']), ('크레딧', lambda r: r['totalGainVFCredit'])]:
    R = [r for r in rows if all(r.get(x) is not None for x in ('viewContribution', 'damageFromPlayer', 'totalGainVFCredit'))]
    within = [sp([f(r) for r in R if r['gameRank'] == g], [r['mmrGain'] for r in R if r['gameRank'] == g]) for g in range(1, 9)]
    print(f'{k:6s} 전체 {sp([f(r) for r in R], [r["mmrGain"] for r in R]):+.2f}  같은 등수 안 {st.mean(within):+.2f}')
