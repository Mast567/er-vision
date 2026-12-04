# 실험체+무기 조합의 역할 분류. 근거 세 층:
#  1) 공식 역할군(캐릭터별 charArcheType1·2, 사거리 weaponRangeType)
#  2) 공식 무기별 능력 평가(CharacterAttributes: 공격·방어·방해·이동·지원·조작 난이도)
#  3) 실제 판의 행동(표본): 팀 안 딜·받은 피해 몫, 스킬 딜 비율, 치명타 비율, 분당 CC, 팀 케어(회복+보호막), 킬 비율
# 커뮤니티 이름(탱커·브루저·근딜/암살자·원딜·스킬 딜러·서포터)은 이 세 층을 규칙으로 묶어 붙이고, 공식 역할군과 다르면 표시한다.
import json, sys, pandas as pd, numpy as np
SRC = sys.argv[1] if len(sys.argv) > 1 else 'data/chars_games2.jsonl'
W = {'Glove': 1, 'Tonfa': 2, 'Bat': 3, 'Whip': 4, 'HighAngleFire': 5, 'DirectFire': 6, 'Bow': 7, 'CrossBow': 8, 'Pistol': 9, 'AssaultRifle': 10, 'SniperRifle': 11,
     'Hammer': 13, 'Axe': 14, 'OneHandSword': 15, 'TwoHandSword': 16, 'Polearm': 17, 'DualSword': 18, 'Spear': 19, 'Nunchaku': 20, 'Rapier': 21, 'Guitar': 22, 'Camera': 23, 'Arcana': 24, 'VFArm': 25}
RANGE = {W[w['type']]: w['attackRange'] for w in json.load(open('official/WeaponTypeInfo.json')) if w['type'] in W}
CH = {c['code']: c for c in json.load(open('official/Character.json'))}
ATT = {(a['characterCode'], W.get(a['mastery'])): a for a in json.load(open('official/CharacterAttributes.json'))}
rows = []
for l in open(SRC):
    g = json.loads(l)
    for r in g['rows']: r = dict(r); r['gameId'] = g['gameId']; rows.append(r)
d = pd.DataFrame(rows); d = d[(d.playTime > 0) & d.characterNum.notna() & d.bestWeapon.notna()].copy()
d['char'] = d.characterNum.astype(int); d['wpn'] = d.bestWeapon.astype(int); d['mins'] = d.playTime / 60
num = lambda c: pd.to_numeric(d[c], errors='coerce').fillna(0)
basic, skill = num('damageToPlayer_basic'), num('damageToPlayer_skill') + num('damageToPlayer_uniqueSkill')
d['skillShare'] = skill / (basic + skill).replace(0, np.nan)
d['critShare'] = num('criticalStrikeDamage') / num('damageToPlayer').replace(0, np.nan)
d['ccpm'] = num('ccTimeToPlayer') / d.mins
d['recover'] = num('teamRecover')
d['KA'] = d.playerKill + d.playerAssistant; d['killShare'] = d.playerKill / d.KA.replace(0, np.nan)
for c, s_ in [('damageToPlayer', 'dmgS'), ('damageFromPlayer', 'takenS'), ('teamRecover', 'healS'), ('ccTimeToPlayer', 'ccS')]:
    v = num(c); d[s_] = v / v.groupby([d.gameId, d.teamNumber]).transform('sum').replace(0, np.nan)
d['healS'] = d.healS.fillna(0)   # 팀원 회복이 아무도 없으면 0
F = ['dmgS', 'takenS', 'skillShare', 'critShare', 'ccS', 'healS', 'killShare']
G = d.groupby(['char', 'wpn'])
agg = G[F].mean(); agg['n'] = G.size(); agg = agg[agg.n >= 50]
Z = (agg[F] - agg[F].mean()) / agg[F].std()
# 근거리 조합끼리만 비교한 표준점수 (근거리는 모두 원거리보다 많이 맞으므로, 브루저·근딜 구분은 근거리 안에서)
def is_melee(c, w):
    rt = CH.get(c, {}).get('weaponRangeType'); return rt == 'Melee' or (rt == 'Both' and RANGE.get(w, 5) < 3)
M = agg[[is_melee(c, w) for c, w in agg.index]]
ZM = (M[['dmgS', 'takenS', 'killShare']] - M[['dmgS', 'takenS', 'killShare']].mean()) / M[['dmgS', 'takenS', 'killShare']].std()
ARCH_KO = {'Tanker': '탱커', 'Warrior': '전사', 'Assasin': '암살자', 'Mage': '스킬 딜러', 'Marksman': '원거리 딜러', 'Supporter': '지원가', 'None': None}
def label(c, w, z, raw, a):
    o = CH.get(c, {}); a1, a2 = o.get('charArcheType1'), o.get('charArcheType2'); rt = o.get('weaponRangeType')
    melee = rt == 'Melee' or (rt == 'Both' and RANGE.get(w, 5) < 3)
    deff, dis, ast = (a or {}).get('defense', 0), (a or {}).get('disruptor', 0), (a or {}).get('assistance', 0)
    tags = []
    tags.append('평타형' if raw.skillShare < 0.5 else '스킬형' if raw.skillShare >= 0.8 else '평타·스킬 혼합')
    if raw.healS >= 0.5: tags.append('팀 회복')
    if z.ccS >= 0.7: tags.append('CC 많음')
    why = [f"공식 역할군 {'/'.join(x for x in [ARCH_KO.get(a1), ARCH_KO.get(a2)] if x)}", f"{'근거리' if melee else '원거리'}(공식 사거리 {rt})"]
    # 공식 1순위가 탱커인 근거리 조합은 회복을 많이 해도 탱커 (회복은 '팀 회복' 태그로). (케어 탱커)
    if a1 == 'Tanker' and melee:
        why.append(f"공식 1순위 탱커, 받은 피해 몫 z={z.takenS:+.1f}" + (f", 팀원 회복 몫 {raw.healS:.2f}" if raw.healS >= 0.5 else '')); return '탱커', tags, why
    if a1 == 'Supporter' or (a2 == 'Supporter' and raw.healS >= 0.5 and z.dmgS < 0.3) or (raw.healS >= 0.5 and ast >= 4 and z.dmgS < 0):
        why.append(f"팀원 회복 몫 {raw.healS:.2f}, 공식 지원 {ast}"); return '서포터', tags, why
    if not melee:
        why.append(f"스킬 딜 비율 {raw.skillShare:.2f}")
        return ('스킬 딜러' if raw.skillShare >= 0.8 else '원딜'), tags, why
    why.append(f"받은 피해 몫 z={z.takenS:+.1f}, 딜 몫 z={z.dmgS:+.1f}, 공식 방어 {deff}·방해 {dis}")
    if ('Tanker' in (a1, a2) and (deff >= 4 or z.takenS >= 0.5)) or (deff >= 4 and dis >= 4 and z.takenS >= 0.3 and z.dmgS < 0.3): return '탱커', tags, why
    zm = ZM.loc[(c, w)]
    why.append(f"근거리 안에서 딜 몫 z={zm.dmgS:+.1f}, 받은 피해 몫 z={zm.takenS:+.1f}")
    if a1 == 'Assasin' or (zm.takenS <= -0.5 and zm.dmgS >= -0.2): return '근딜·암살자', tags, why
    # 브루저는 딜 몫이 받은 피해 몫보다 크면 딜브루저, 아니면 탱브루저 (커뮤니티의 딜브루저·탱브루저 구분)
    return ('딜브루저' if zm.dmgS >= zm.takenS else '탱브루저'), tags, why
OUT = []
for (c, w), z in Z.iterrows():
    a = ATT.get((c, w)); o = CH.get(c, {}); lab, tags, why = label(c, w, z, agg.loc[(c, w)], a)
    off = [ARCH_KO.get(o.get('charArcheType1')), ARCH_KO.get(o.get('charArcheType2'))]
    OUT.append({'char': int(c), 'wpn': int(w), 'n': int(agg.loc[(c, w), 'n']), 'label': lab, 'tags': tags, 'why': why, 'official': [x for x in off if x], 'range': o.get('weaponRangeType'),
                'weaponRange': RANGE.get(w), 'attr': None if not a else {k: a[k] for k in ['attack', 'defense', 'disruptor', 'move', 'assistance', 'controlDifficulty']},
                'raw': {k: round(float(agg.loc[(c, w), k]), 3) for k in F}, 'z': {k: round(float(z[k]), 2) for k in F}})
json.dump(OUT, open('rel/roles.json', 'w'), ensure_ascii=False)
print('조합', len(OUT), pd.Series([x['label'] for x in OUT]).value_counts().to_dict())

