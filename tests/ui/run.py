# 가짜 서버(무작위 기록) + 사이트를 띄우고 화면 사진 스크립트를 돌린다. 진짜 기록·게임 텍스트는 쓰지 않는다.
# 사용: 저장소 맨 위 폴더에서  python3 tests/ui/run.py pages /tmp/shots   (pages → tests/ui/pages.cjs)
import sys, os, subprocess, json, urllib.error, urllib.parse as up
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from fuzz_server import Run
SCRIPT = os.path.join(HERE, sys.argv[1] + '.cjs'); OUT = os.path.abspath(sys.argv[2]); os.makedirs(OUT, exist_ok=True)
# 가짜 디스코드 로그인 서버(tools/mock_discord.py)가 꺼져 있으면 켠다
try:
    import urllib.request; urllib.request.urlopen('http://127.0.0.1:8791/', timeout=1); disc = None
except urllib.error.HTTPError:
    disc = None
except Exception:
    disc = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'mock_discord.py')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import time; time.sleep(1)
r = Run(31); r.start()
site = subprocess.Popen([sys.executable, '-m', 'http.server', '8765', '--bind', '127.0.0.1'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    truth = r.mock('/__truth'); nicks = [n for n in truth if not n.startswith('_')]
    # 이름표도 가짜(실험체1, 지역1 …): 진짜 게임 이름은 저장소에 두지 않는다
    names = {'characters': {str(i): f'실험체{i}' for i in range(1, 31)}, 'areas': {str(i): f'지역{i}' for i in range(1, 21)}, 'weapons': {}, 'traits': {}, 'tactical': {}}
    r.sql("INSERT INTO settings (key, value) VALUES ('names', '" + json.dumps(names, ensure_ascii=False).replace("'", "''") + "') ON CONFLICT(key) DO UPDATE SET value = excluded.value")
    r.mock('/__add?nick=' + up.quote(nicks[0]) + '&n=320')
    tok = r.login('alice')
    r.api(tok, 'setOwner', nickname=nicks[0]); r.refresh_all(tok)
    res = subprocess.run(['node', SCRIPT], env=dict(os.environ, W=r.W, TOK=tok, NICK=nicks[1], OUT=OUT), timeout=400)
    sys.exit(res.returncode)
finally:
    site.terminate(); r.stop()
    if disc: disc.terminate()
