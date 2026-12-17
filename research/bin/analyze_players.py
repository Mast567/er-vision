# 코멘트 검증 (선수별 기록 data/players_v1.jsonl, 비교 기준은 data/games_v2.jsonl 4,000판). 화면 출력만 한다.
#  1) 꾸준함: 같은 선수의 판을 홀수·짝수로 나눠, 같은 실험체 대비 지표가 두 묶음에서 같은지 (낮으면 그 지표로 한 사람을 말하기 어렵다)
#  2) 다음 판 예측: 한 묶음의 지표가 다른 묶음의 RP를 예측하나 (같은 판의 결과에 묶이지 않은 관계)
#  3) 틸트: 연속 RP 하락 뒤, 하루 몇 판째, 새벽 판의 다음 판 RP (그 선수 평소 대비)
#  4) 오늘의 한 줄(진단) 재현: 앞쪽 판에서 찾은 '나쁜 묶음'이 뒤쪽 판에서도 나쁜가
# 실행: research/ 에서  python3 bin/analyze_players.py
import json, math, datetime, numpy as np, pandas as pd

GUIDE = json.load(open('../data/charguide.json'))
CURVE = GUIDE['gearCurve']


def band(m):
    return 'low' if m < 2400 else 'mid' if m < 5000 else 'high'


def metrics(r):
    mins = (r.get('playTime') or 0) / 60
    if mins <= 0 or r.get('mmrBefore') is None or not r.get('gameRank'):
        return None
    b = band(r['mmrBefore'])
    ka = (r.get('playerKill') or 0) + (r.get('playerAssistant') or 0)
    eg = r.get('equipmentGrade') or {}
    gv = [v for v in eg.values() if isinstance(v, (int, float))] if isinstance(eg, dict) else []
    gear = None
    if gv and mins >= 5:
        cv = CURVE.get(b) or CURVE['high']
        m = min(len(cv) - 1, int(mins))
        for k in range(len(cv)):
            v = cv[m - k] if m - k >= 0 and cv[m - k] is not None else (cv[m + k] if m + k < len(cv) else None)
            if v is not None:
                gear = float(np.mean(gv)) - v
                break
    gain = r.get('totalVFCredits') or []
    died = r['gameRank'] > 1
    return {
        'band': b, 'char': r.get('characterNum'), 'wpn': r.get('bestWeapon'), 'mins': mins, 'minB': min(30, int(mins)), 'rank': r['gameRank'],
        'rp': (r.get('mmrGainInGame') or 0) + (r.get('mmrLossEntryCost') or 0),  # mmrAfter는 0으로 비는 판·갬빗 배수가 있어 쓰지 않는다
        'rpIn': r.get('mmrGainInGame'),
        'kpm': ka / mins, 'dpm': (r.get('damageToPlayer') or 0) / mins,
        'trade': (r.get('damageToPlayer') or 0) / r['damageFromPlayer'] if (r.get('damageFromPlayer') or 0) > 0 else None,
        'mpm': (r.get('damageToMonster') or 0) / mins, 'vpm': (r.get('viewContribution') or 0) / mins,
        'early': 1.0 if (mins < 10 and died) else 0.0, 'gear': gear,
        'win': 1.0 if r['gameRank'] == 1 else 0.0, 'top3': 1.0 if r['gameRank'] <= 3 else 0.0,
        'gain10': float(sum(gain[:10])) if mins >= 10 and len(gain) >= 10 else None,
        'k1': r.get('killsPhaseOne'), 'd1': r.get('deathsPhaseOne'),
        'campm': ((r.get('addTelephotoCamera') or 0) + (r.get('addSurveillanceCamera') or 0)) / mins,
        'unspent': max(0, (r.get('totalGainVFCredit') or 0) - (r.get('totalUseVFCredit') or 0)) if died else None,
    }


M = ['kpm', 'dpm', 'trade', 'mpm', 'vpm', 'early', 'gear', 'gain10', 'k1', 'd1', 'campm', 'unspent', 'rpIn', 'rank', 'win', 'top3']
# ---- 기준: 표본 4,000판에서 실험체+무기+구간 (판 30개 미만이면 실험체+구간, 그다음 구간)
base_rows = []
for line in open('data/games_v2.jsonl'):
    for r in json.loads(line)['rows']:
        x = metrics(r)
        if x:
            base_rows.append(x)
B = pd.DataFrame(base_rows)
for c in M:
    B[c] = pd.to_numeric(B[c], errors='coerce')
B['trade'] = B.trade.clip(upper=5)
stats = {}
for keys in (['char', 'wpn', 'band'], ['char', 'band'], ['band']):
    g = B.groupby(keys)
    stats[tuple(keys)] = (g[M].mean(), g[M].std(), g.size())
# 시간 보정: 분당 지표는 같은 구간·같은 생존 분의 평균을 빼고(생존 시간 효과 제거), 실험체 몫은 그 나머지의 실험체 평균으로 뺀다
TM = ['kpm', 'dpm', 'trade', 'mpm', 'vpm', 'campm']
cg = B.groupby(['band', 'minB'])
CM, CS = cg[TM].mean(), cg[TM].std()
R = B[['band', 'minB', 'char', 'wpn'] + TM].copy()
for c in TM:
    R[c] = R[c] - CM[c].reindex(pd.MultiIndex.from_arrays([R.band, R.minB])).values
off = {}
for keys in (['char', 'wpn', 'band'], ['char', 'band']):
    g = R.groupby(keys)
    off[tuple(keys)] = (g[TM].mean(), g.size())


def ztime(x):
    k0 = (x['band'], x['minB'])
    if k0 not in CM.index:
        return {c: None for c in TM}
    o = None
    for keys in (('char', 'wpn', 'band'), ('char', 'band')):
        mean, n = off[keys]
        k = tuple(x[c] for c in keys)
        if k in n.index and n[k] >= 30:
            o = mean.loc[k]
            break
    out = {}
    for c in TM:
        v, sd = x.get(c), CS.loc[k0, c]
        out[c] = (v - CM.loc[k0, c] - (o[c] if o is not None else 0)) / sd if v is not None and sd and not math.isnan(sd) else None
    return out


def zrow(x):
    out = {}
    for keys in (('char', 'wpn', 'band'), ('char', 'band'), ('band',)):
        mean, sd, n = stats[keys]
        k = tuple(x[c] for c in keys) if len(keys) > 1 else x[keys[0]]
        if k in n.index and n[k] >= 30:
            for c in M:
                v = x.get(c)
                s = sd.loc[k, c]
                out[c] = (v - mean.loc[k, c]) / s if v is not None and s and not math.isnan(s) else None
            return out
    return {c: None for c in M}


# ---- 선수 기록
P = []
for line in open('data/players_v1.jsonl'):
    p = json.loads(line)
    G = []
    for r in p['games']:
        x = metrics(r)
        if not x:
            continue
        if x['trade'] is not None:
            x['trade'] = min(x['trade'], 5)
        x['z'] = zrow(x)
        for c, v in ztime(x).items():
            x['z'][c + '_t'] = v
        t = datetime.datetime.fromisoformat(r['startDtm'].replace('Z', '+00:00')).astimezone(datetime.timezone(datetime.timedelta(hours=9)))
        x['t'] = t
        x['area'] = r.get('placeOfStart')
        G.append(x)
    if len(G) >= 20:
        P.append(G)
print('선수', len(P), '명 · 판', sum(len(G) for G in P), '· 선수당 가운데', int(np.median([len(G) for G in P])), '판')

# ---- 1) 꾸준함과 2) 다른 판 RP 예측
print('\n1·2) 같은 실험체 대비 지표: 홀수판·짝수판 상관(꾸준함) · 판 1개 기준 ICC · 신뢰도 0.7에 필요한 판 수 · 다른 묶음의 RP·등수 예측')
res = []
for c in M + [c + '_t' for c in TM]:
    A, Bv, rpA, rpB, rkA, rkB = [], [], [], [], [], []
    for G in P:
        h = [[], []]
        for i, x in enumerate(G):
            h[i % 2].append(x)
        va = [x['z'][c] for x in h[0] if x['z'][c] is not None]
        vb = [x['z'][c] for x in h[1] if x['z'][c] is not None]
        if len(va) < 8 or len(vb) < 8:
            continue
        A.append(np.mean(va)); Bv.append(np.mean(vb))
        rpA.append(np.mean([x['z']['rpIn'] for x in h[0] if x['z']['rpIn'] is not None])); rpB.append(np.mean([x['z']['rpIn'] for x in h[1] if x['z']['rpIn'] is not None]))
        rkA.append(-np.mean([x['z']['rank'] for x in h[0] if x['z']['rank'] is not None])); rkB.append(-np.mean([x['z']['rank'] for x in h[1] if x['z']['rank'] is not None]))
    if len(A) < 30:
        continue
    A, Bv = np.array(A), np.array(Bv)
    r = np.corrcoef(A, Bv)[0, 1]
    nh = np.median([sum(1 for x in G if x['z'][c] is not None) / 2 for G in P])
    icc = r / (nh - (nh - 1) * r) if r > 0 else 0
    need = 0.7 * (1 - icc) / (icc * 0.3) if icc > 0 else float('inf')
    pred_rp = (np.corrcoef(A, rpB)[0, 1] + np.corrcoef(Bv, rpA)[0, 1]) / 2
    pred_rk = (np.corrcoef(A, rkB)[0, 1] + np.corrcoef(Bv, rkA)[0, 1]) / 2
    res.append((c, len(A), round(r, 2), round(icc, 3), round(need) if need < 1e4 else '∞', round(pred_rp, 2), round(pred_rk, 2)))
print(pd.DataFrame(res, columns=['지표', '선수', '홀짝 상관', 'ICC(1판)', '필요 판수', '→다른 판 RP', '→다른 판 등수']).to_string(index=False))

# ---- 2b) 함께 넣었을 때 각 지표의 고유한 예측력 (선수 단위, 홀수판 지표 → 짝수판 RP, 반대도 해서 평균)
U = ['kpm_t', 'dpm_t', 'trade_t', 'mpm_t', 'vpm_t', 'gear', 'gain10', 'early', 'k1']
rowsA, rowsB = [], []
for G in P:
    h = [[], []]
    for i, x in enumerate(G):
        h[i % 2].append(x)
    feats = []
    for half in h:
        f = {}
        for c in U + ['rpIn']:
            v = [x['z'][c] for x in half if x['z'][c] is not None]
            f[c] = np.mean(v) if len(v) >= 8 else np.nan
        feats.append(f)
    rowsA.append(feats[0]); rowsB.append(feats[1])
FA, FB = pd.DataFrame(rowsA), pd.DataFrame(rowsB)
coefs = []
for X, Y in ((FA, FB), (FB, FA)):
    ok = X[U].notna().all(axis=1) & Y.rpIn.notna()
    Xs = (X.loc[ok, U] - X.loc[ok, U].mean()) / X.loc[ok, U].std()
    y = (Y.loc[ok, 'rpIn'] - Y.loc[ok, 'rpIn'].mean()) / Y.loc[ok, 'rpIn'].std()
    A = np.column_stack([np.ones(ok.sum()), Xs.values])
    c, *_ = np.linalg.lstsq(A, y.values, rcond=None)
    res_ = y.values - A @ c
    se = np.sqrt(res_.var() * np.linalg.inv(A.T @ A).diagonal())
    coefs.append((c[1:], se[1:], 1 - res_.var() / y.var(), ok.sum()))
cm = np.mean([c for c, _, _, _ in coefs], axis=0); sm = np.mean([s_ for _, s_, _, _ in coefs], axis=0)
print('\n2b) 지표를 함께 넣었을 때 다른 묶음 게임 안 RP에 대한 고유 계수(표준화) · R²', round(np.mean([r for _, _, r, _ in coefs]), 3), '· 선수', coefs[0][3])
print('   ' + ' · '.join(f'{u} {c:+.2f}({s_:.2f})' for u, c, s_ in zip(U, cm, sm)))

# ---- 3) 틸트
rows = []
for G in P:
    G = sorted(G, key=lambda x: x['t'])
    rp = np.array([x['rp'] for x in G], dtype=float)
    sess, day_idx, streak = 0, 0, 0
    for i, x in enumerate(G):
        new_sess = i == 0 or (x['t'] - G[i - 1]['t']).total_seconds() > 3600
        if new_sess:
            sess += 1; day_idx = 0; streak = 0
        day_idx += 1
        lo = max(0, i - 5)
        others = np.concatenate([rp[:lo], rp[i + 1:]])
        if len(others) >= 10:
            rows.append({'streak': streak, 'idx': day_idx, 'hour': x['t'].hour, 'dev': rp[i] - others.mean(), 'devRank': x['rank'] - np.mean([y['rank'] for j, y in enumerate(G) if j < lo or j > i])})
        streak = streak + 1 if rp[i] < 0 else 0
T = pd.DataFrame(rows)
T['streakB'] = T.streak.clip(upper=5)
T['idxB'] = pd.cut(T.idx, [0, 3, 5, 7, 9, 99], labels=['1~3판째', '4~5판째', '6~7판째', '8~9판째', '10판째~'])
T['late'] = T.hour.between(1, 5)
def tab(by):
    t = T.groupby(by, observed=True).agg(n=('dev', 'size'), RP차=('dev', 'mean'), se=('dev', lambda s: s.std() / math.sqrt(len(s))), 등수차=('devRank', 'mean'))
    return t.round(2).to_string()
print('\n3) 직전까지 연속 RP 하락 수 → 이번 판 RP·등수 (그 선수 평소 대비, 세션 = 1시간 넘게 쉬면 새로)')
print(tab('streakB'))
print('\n   세션 안 몇 판째 → 이번 판')
print(tab('idxB'))
print('\n   새벽 1~5시 시작 판 → 이번 판')
print(tab('late'))

# ---- 4) 진단 재현: 시간순 앞 절반에서 t ≥ 1.5로 '나쁜 묶음' 1순위를 찾고, 뒤 절반에서 그 묶음의 차이를 본다
def groups(G):
    out = []
    days = {}
    for x in G:
        d = x['t'].date()
        days[d] = days.get(d, 0) + 1
        x['ord'] = days[d]
    out.append(('time', lambda x: 1 <= x['t'].hour < 6))
    out += [('session', lambda x, k=k: x['ord'] >= k) for k in (6, 8)]
    for a in {x['area'] for x in G if x['area']}:
        out.append(('area', lambda x, a=a: x['area'] == a))
    for c in {x['char'] for x in G}:
        out.append(('char', lambda x, c=c: x['char'] == c))
    for c, a in {(x['char'], x['area']) for x in G if x['area']}:
        out.append(('charArea', lambda x, c=c, a=a: x['char'] == c and x['area'] == a))
    return out
rep = []
for G in P:
    G = sorted(G, key=lambda x: x['t'])
    if len(G) < 70:
        continue
    half = len(G) // 2
    tr, te = G[:half], G[half:]
    best = None
    tested = 0
    for kind, f in groups(G):
        a = [x['rp'] for x in tr if f(x)]; b = [x['rp'] for x in tr if not f(x)]
        if len(a) < 10 or len(b) < 10:
            continue
        tested += 1
        diff = np.mean(b) - np.mean(a)
        se = math.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b))
        t = diff / se if se else 0
        if t >= 1.5 and diff > 0:
            imp = len(a) / len(tr) * diff
            if not best or imp > best[0]:
                best = (imp, kind, f, diff, t, len(a))
    if not best:
        continue
    _, kind, f, diff, t, na = best
    # 사이트의 '확실': 비교한 묶음 수로 나눈 문턱(전체 10%, 양쪽) 이상이고 30판 이상
    p_ = 0.1 / 2 / max(1, tested)
    tt = math.sqrt(-2 * math.log(p_)); sureT = tt - (2.515517 + 0.802853 * tt + 0.010328 * tt * tt) / (1 + 1.432788 * tt + 0.189269 * tt * tt + 0.001308 * tt ** 3)
    a = [x['rp'] for x in te if f(x)]; b = [x['rp'] for x in te if not f(x)]
    if len(a) >= 3 and len(b) >= 3:
        rep.append({'kind': kind, 'trainDiff': diff, 'testDiff': np.mean(b) - np.mean(a), 'nTest': len(a), 'sure': t >= sureT and na >= 30})
R = pd.DataFrame(rep)
print('\n4) 진단 재현: 앞 절반에서 1순위로 뽑힌 나쁜 묶음', len(R), '건 (70판 이상 선수', sum(1 for G in P if len(G) >= 70), '명)')
if len(R):
    print('   앞 절반 차이 평균', round(R.trainDiff.mean(), 1), 'RP → 뒤 절반 차이 평균', round(R.testDiff.mean(), 1), 'RP (se', round(R.testDiff.std() / math.sqrt(len(R)), 1), ')')
    print(R.groupby('kind').agg(n=('testDiff', 'size'), 앞=('trainDiff', 'mean'), 뒤=('testDiff', 'mean')).round(1).to_string())
    print('   그중 사이트 기준 "확실"', int(R.sure.sum()), '건 → 뒤 절반 차이', round(R[R.sure].testDiff.mean(), 1) if R.sure.any() else '-')
