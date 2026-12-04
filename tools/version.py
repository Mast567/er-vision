#!/usr/bin/env python3
"""사이트·서버 버전을 한곳에서 맞춘다.

  python3 tools/version.py           지금 버전이 세 곳(js/core.js, worker/src/index.js, index.html의 ?v=)에서 같은지 확인 (시험에서 씀)
  python3 tools/version.py v0.7.6    세 곳을 모두 v0.7.6 으로 바꾼다

index.html 의 js·css 주소 뒤 ?v=버전 은 브라우저가 옛 파일을 붙잡고 있지 않게 하는 꼬리표다.
버전이 바뀌면 주소가 바뀌므로 새 파일을 받는다.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE, WORKER, INDEX = (os.path.join(ROOT, p) for p in ('js/core.js', 'worker/src/index.js', 'index.html'))
VER_RE = re.compile(r"const VERSION = '(v[\d.]+)';")
ASSET_RE = re.compile(r'((?:src|href)="(?:js|css)/[^"?]+\.(?:js|css))(?:\?v=[^"]*)?"')


def read(p):
    return open(p, encoding='utf-8').read()


def write(p, s):
    open(p, 'w', encoding='utf-8').write(s)


def check():
    vs = {p: VER_RE.search(read(p)).group(1) for p in (CORE, WORKER)}
    tags = re.findall(r'(?:src|href)="(?:js|css)/[^"]+"', read(INDEX))
    bad = [t for t in tags if not t.endswith(f'?v={vs[CORE]}"')]
    ok = len(set(vs.values())) == 1 and not bad and tags
    print(('같음 ' if ok else '다름 ') + ', '.join(f'{os.path.relpath(p, ROOT)}={v}' for p, v in vs.items()) + f', index.html 꼬리표 {len(tags) - len(bad)}/{len(tags)}')
    for t in bad:
        print('   꼬리표가 다름:', t)
    return 0 if ok else 1


def bump(v):
    assert re.fullmatch(r'v\d+\.\d+\.\d+', v), '버전은 v0.7.6 모양'
    for p in (CORE, WORKER):
        write(p, VER_RE.sub(f"const VERSION = '{v}';", read(p), count=1))
    write(INDEX, ASSET_RE.sub(lambda m: f'{m.group(1)}?v={v}"', read(INDEX)))
    return check()


if __name__ == '__main__':
    sys.exit(bump(sys.argv[1]) if len(sys.argv) > 1 else check())
