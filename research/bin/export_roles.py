# 역할 분류 결과를 검토용 표 파일로 (이름 포함: 본인만 보는 비공개 페이지용, 저장소에는 넣지 않는다)
import json, collections
R = json.load(open('rel/roles.json')); nm = json.load(open('names/names.json'))
code = lambda f: {'label': f, 'value': open('bin/' + f).read(), 'type': 'code', 'lang': 'python'}
n_games = sum(1 for _ in open('data/chars_games2.jsonl'))
meta = [{'label': '표본', 'value': f'이번 시즌(시즌 ID 43) 랭크 {n_games:,}판 (2026-11-19~30). 같은 판을 다시 받아 평타·스킬 딜, 치명타, CC, 팀원 회복 칸을 더함. 닉네임 저장 안 함.'},
        {'label': '공식 자료', 'value': 'Open API 데이터 Character(charArcheType1·2, weaponRangeType), CharacterAttributes(무기별 공격·방어·방해·이동·지원·조작 난이도), WeaponTypeInfo(무기 사거리)'},
        code('analyze_roles.py'), code('export_roles.py')]
FAM = {'탱커': {'탱커'}, '전사': {'딜브루저', '탱브루저', '근딜·암살자', '탱커'}, '암살자': {'근딜·암살자'}, '스킬 딜러': {'스킬 딜러'}, '원거리 딜러': {'원딜'}, '지원가': {'서포터'}}
rows = []
for r in sorted(R, key=lambda x: (x['label'], -x['n'])):
    c, w = nm['characters'].get(str(r['char']), str(r['char'])), nm['weapons'].get(str(r['wpn']), str(r['wpn']))
    ok = any(r['label'] in FAM.get(o, set()) for o in r['official'])
    a = r['attr'] or {}
    rows.append({'combo': f'{c} · {w}', 'label': r['label'], 'tags': ' · '.join(r['tags']), 'official': ' / '.join(r['official']), 'differs': '공식과 다름' if not ok else '',
                 'attr': f"공{a.get('attack','-')} 방{a.get('defense','-')} 방해{a.get('disruptor','-')} 이동{a.get('move','-')} 지원{a.get('assistance','-')} · 난이도 {a.get('controlDifficulty','-')}",
                 'n': r['n'], 'skillShare': r['raw']['skillShare'], 'dmgS': r['raw']['dmgS'], 'takenS': r['raw']['takenS'], 'healS': r['raw']['healS'], 'why': ' · '.join(r['why'])})
json.dump({'rows': rows, 'meta': meta}, open('rel/out/roles_table.json', 'w'), ensure_ascii=False)
cnt = collections.Counter(x['label'] for x in rows)
order = ['탱커', '탱브루저', '딜브루저', '근딜·암살자', '원딜', '스킬 딜러', '서포터']
json.dump({'rows': [{'label': k, 'combos': cnt.get(k, 0), 'differs': sum(1 for x in rows if x['label'] == k and x['differs'])} for k in order], 'meta': meta}, open('rel/out/role_counts.json', 'w'), ensure_ascii=False)
print(len(rows), dict(cnt), '공식과 다름', sum(1 for x in rows if x['differs']))
