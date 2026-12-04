# 분석 결과를 사람이 읽을 때 쓰는 이름표(names/names.json)를 만든다. tools/build_names.py 가 만든 SQL에서 꺼낸다.
# 게임 텍스트라서 저장소에 올리지 않는다(.gitignore). 사이트에 올리는 자료(data/charguide.json)에는 번호만 들어간다.
import json, os, re, subprocess, sys
os.makedirs('names', exist_ok=True)
subprocess.run([sys.executable, '../tools/build_names.py', 'names/names.sql'], check=True)
s = open('names/names.sql', encoding='utf-8').read()
m = re.search(r"VALUES \('names', '(.*)'\)", s, re.S)
d = json.loads(m.group(1).replace("''", "'"))
json.dump(d, open('names/names.json', 'w'), ensure_ascii=False)
print({k: len(v) for k, v in d.items()})
