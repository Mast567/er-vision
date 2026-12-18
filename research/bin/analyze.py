# 표본 경기로 RP 규칙과 티어별 기준값을 잰다. 결과는 집계 숫자만 출력한다.
import json, sys, statistics as st, collections
rows = []
for line in open(sys.argv[1]):
    g = json.loads(line)
    for r in g['rows']:
        if r.get('gameRank') and r.get('mmrBefore') is not None and r.get('mmrGainInGame') is not None:
            r['season'] = g.get('seasonId'); rows.append(r)
TIERS = [(0, '아이언'), (600, '브론즈'), (1400, '실버'), (2400, '골드'), (3600, '플래티넘'), (5000, '다이아'), (6400, '메테오라이트'), (7600, '미스릴+')]
tier = lambda m: [n for lo, n in TIERS if m >= lo][-1]
med = lambda a: round(st.median(a), 1) if a else None
mean = lambda a: round(st.mean(a), 2) if a else None
print('경기', len({r['gameId'] for r in rows}), '판 · 선수 기록', len(rows), '줄 · 시즌', collections.Counter(r['season'] for r in rows))
by_t = collections.defaultdict(list)
for r in rows: by_t[tier(r['mmrBefore'])].append(r)
print('\n[티어별 표본 수 · 입장료(중앙값)]')
for _, n in TIERS:
    L = by_t.get(n, [])
    if L: print(f'  {n}: {len(L)}줄 · 입장료 {med([-r["mmrLossEntryCost"] for r in L])}')
print('\n[게임 안 획득 RP = 등수 점수 + 킬 점수(제거·빈사·브레이크) + 기타 — js/insight.js BENCH와 같은 공식]')
# 킬 점수 = 제거 단가 × 제거(teamElimination) + 제거 단가 × 0.5 × 제거 가능 빈사(teamDownCanEliminate)
#         + 1일차 빈사 단가 × 제거 불가 빈사(teamDownCanNotEliminate) + 3 × 브레이크(breakCount). 표는 1~8등 순서
RANK_PTS = [40, 25, 20, 10, 5, 5, 0, 0]; ELIM_PTS = [10, 9, 8, 7, 6, 6, 4, 4]; DAY1_PTS = [3, 3, 3, 3, 2, 2, 2, 2]; BREAK_PTS = 3
KILL_COLS = ['teamElimination', 'teamDownCanEliminate', 'teamDownCanNotEliminate', 'breakCount']
idx = lambda r: min(max(r['gameRank'], 1), 8) - 1
def kill_pts(r):
    if any(r.get(c) is None for c in KILL_COLS): return None
    i = idx(r)
    return ELIM_PTS[i] * r['teamElimination'] + ELIM_PTS[i] * 0.5 * r['teamDownCanEliminate'] + DAY1_PTS[i] * r['teamDownCanNotEliminate'] + BREAK_PTS * r['breakCount']
known = [r for r in rows if kill_pts(r) is not None]
print(f'  킬 점수 재료가 있는 줄 {len(known)}/{len(rows)} (없는 표본은 공식을 확인하지 않는다)')
other = lambda r: r['mmrGainInGame'] - RANK_PTS[idx(r)] - kill_pts(r)
for lo, hi, name in [(0, 4650, '4,650 미만'), (4650, 7000, '4,650~7,000'), (7000, 10 ** 6, '7,000 이상')]:
    E = [other(r) for r in known if lo <= r['mmrBefore'] < hi]
    if E: print(f'  경기 전 RP {name}: {len(E)}줄 · 기타 평균 {mean(E)} · |기타| 평균 {mean([abs(x) for x in E])} · 3점 이내 {sum(abs(x) <= 3 for x in E) / len(E):.1%}')
if known: print('  등수별 기타 평균:', {k: mean([other(r) for r in known if r['gameRank'] == k]) for k in range(1, 9)})
for k in range(1, 9):
    print(f'  {k}등: 게임 안 획득 중앙값 {med([r["mmrGainInGame"] for r in rows if r["gameRank"] == k])} · 순변동 평균 {mean([r["mmrGain"] for r in rows if r["gameRank"] == k])} · 평균 킬 {mean([r["playerKill"] or 0 for r in rows if r["gameRank"] == k])}')
print('\n[티어별 손익분기: 평균 순변동(mmrGain)이 0 이상인 가장 낮은 등수]')
for _, n in TIERS:
    L = by_t.get(n, [])
    if len(L) < 80: continue
    gains = {k: mean([r['mmrGain'] for r in L if r['gameRank'] == k]) for k in range(1, 9)}
    plus = [k for k, v in gains.items() if v is not None and v >= 0]
    print(f'  {n}: 등수별 평균 순변동 {gains} → {max(plus) if plus else "없음"}등까지 플러스')
print('\n[티어별 선수 한 판 지표 중앙값/평균]')
for _, n in TIERS:
    L = by_t.get(n, [])
    if len(L) < 80: continue
    print(f"  {n}: 킬 {mean([r['playerKill'] or 0 for r in L])} · 어시 {mean([r['playerAssistant'] or 0 for r in L])} · 딜 {med([r['damageToPlayer'] or 0 for r in L])} · 생존 {med([(r['playTime'] or 0)/60 for r in L])}분 · 순변동 평균 {mean([r['mmrGain'] for r in L])}")
print('\n[파티 인원별 평균 등수 · 평균 순변동]')
for pm in (1, 2, 3):
    L = [r for r in rows if r.get('preMade') == pm]
    if L: print(f'  {pm}인: {len(L)}줄 · 평균 등수 {mean([r["gameRank"] for r in L])} · 순변동 평균 {mean([r["mmrGain"] for r in L])} · 입장료 {med([-r["mmrLossEntryCost"] for r in L])}')
print('\n[우리 팀 평균 MMR − 로비 평균 MMR 에 따른 평균 등수]')
teams = collections.defaultdict(list)
for r in rows: teams[(r['gameId'], r['teamNumber'])].append(r)
buckets = collections.defaultdict(list)
for (gid, t), L in teams.items():
    d = st.mean([r['mmrBefore'] for r in L]) - (L[0]['mmrAvg'] or 0)
    b = max(-3, min(3, int(d // 100)))
    buckets[b].append(L[0]['gameRank'])
for b in sorted(buckets): print(f'  {b*100:+d}~{b*100+99:+d}: 팀 {len(buckets[b])} · 평균 등수 {mean(buckets[b])}')
print('\n[10분(600초) 안에 끝난 판 비율 · 등수별]')
early = [r for r in rows if (r['playTime'] or 0) < 600]
print(f'  전체 {len(early)/len(rows):.1%} · 그 판들의 등수 분포 {sorted(collections.Counter(r["gameRank"] for r in early).items())}')
