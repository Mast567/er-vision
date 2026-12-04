# 공식 게임 데이터 표를 official/ 에 받는다: 캐릭터 역할군·사거리(Character), 무기별 공식 평가(CharacterAttributes), 무기 사거리(WeaponTypeInfo)
# 게임 텍스트(언어 파일)는 받지 않는다. 이 폴더는 저장소에 올리지 않는다(.gitignore).
import json, os, urllib.request
os.makedirs('official', exist_ok=True)
for t in ['Character', 'CharacterAttributes', 'WeaponTypeInfo']:
    req = urllib.request.Request('https://open-api.bser.io/v2/data/' + t, headers={'accept': 'application/json', 'x-api-key': os.environ.get('ER_API_KEY', '')})
    rows = json.load(urllib.request.urlopen(req, timeout=60)).get('data', [])
    json.dump(rows, open(f'official/{t}.json', 'w'), ensure_ascii=False)
    print(t, len(rows))
