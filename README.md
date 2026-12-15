# ER Vision

이터널 리턴 랭크 점수(RP)를 올리기 위한 개인 기록 분석 사이트. 내 랭크 기록을 자동으로 모으고, RP가 어디서 새는지, 다음 판에 무엇을 바꾸면 되는지를 보여 준다. 비공식 팬 사이트다.

- 사이트: https://mast567.github.io/er-vision/ (GitHub Pages, 이 저장소의 main)
- 서버: https://er-vision.er-vision.workers.dev (Cloudflare Workers + D1, `worker/`)
- 설치·운영: [`docs/설치안내.md`](docs/설치안내.md)
- 분석 코드(기준값·실험체 가이드를 만든 과정): [`research/README.md`](research/README.md)

## 화면

| 화면 | 내용 |
|---|---|
| 홈 | 이번 시즌 요약과 목표, 핵심 지표(결과·전투·참고 세 갈래, 티어 기준값 대비), 시즌 상세, 전 시즌 기록 |
| 캐릭터 | 실험체+무기 조합별 가이드: 공식 역할군, 실제로 하는 일(성향 막대), 티어 구간별 기준, 나의 플레이 리포트(양전·음전 이유와 다음 판 할 일) |
| 전략 | RP가 새는 곳 진단(등수 점수, 킬·어시, 입장료, 로비 보정, 딜 교환) |
| 같이 한 사람들 | 자주 함께한 사람·트리오별 성적과 칭호. 본인 전용 (`js/features/companions.js`) |
| 조회 | 로그인 없이 닉네임으로 최근 랭크 30판 분석 (방문자당 하루 10회, 전체 하루 300회) |
| 기록 | 날짜별 판 목록, 판마다 "이 판 해설". 거르기 상태가 주소에 남는다 (`#/records?f=&c=&g=`) |
| 내 계정 | 게임 닉네임, 로그인 수단(디스코드·구글) 연결, 백업 내려받기·불러오기, 계정 삭제 |

## 모드

| 모드 | API 코드 | 저장 | 분석 |
|---|---|---|---|
| 랭크 | matchingMode 3 | 내 경기 + 닉네임 조회 | 전부 |
| 일반 | 2 | 내 경기만 | RP 제외 |
| 코발트 | 6 | 내 경기만 | 승률·K/D·피해 (4대4) |

일반·코발트는 API가 시즌을 0으로 주므로 경기 날짜로 시즌을 붙인다.

## 데이터 흐름

```
이터널 리턴 Open API ──(개인 키, 초당 10회)──> Cloudflare Worker ──> D1 데이터베이스
                                                 ▲        ▲
GitHub Pages 사이트 ──(로그인 세션)───────────────┘        └── 1분마다 cron: 내 경기 자동 수집(6시간마다, 60일 안에 들어온 사람만), 메타 갱신(하루 1번)
```

무료 플랜은 실행 1회당 CPU 10ms, 외부 호출 50회라서 경기 상세는 필요한 칸만 뽑고 한 번에 몇 판씩 나눠 처리한다. 처리량과 호출 간격은 `worker/wrangler.toml`의 `DETAIL_PER_RUN`, `LIST_PAGES_PER_RUN`, `SLEEP_MS`로 조절한다.

게임 텍스트(캐릭터·무기·지역 이름)는 API 이용 약관상 저장소에 파일로 두지 않는다. `.github/workflows/update-names.yml`이 매주 서버 DB에 이름표를 넣고, 사이트는 서버에서 받아 쓴다. `data/charguide.json`에는 번호만 들어 있다.

## 구조

```
index.html               화면 뼈대 (js·css 주소 뒤 ?v=버전 은 캐시 꼬리표)
css/style.css            스타일 (색 토큰, 어둡게·밝게)
data/charguide.json      실험체 가이드 자료 (research/ 에서 만든 것, 번호와 숫자만)
js/config.js             서버 주소 기본값
js/api.js                서버 호출, 로그인 세션 저장
js/analysis.js           경기 배열 → 지표 (내 경기와 조회 경기가 공유)
js/insight.js            진단: 티어 기준값(BENCH), RP 공식, 전투 등급, 로비 보정
js/charguide.js          실험체 가이드 자료 읽기, 나의 플레이 리포트
js/ui.js                 DOM·숫자 형식·차트·테마 도구
js/core.js               앱 뼈대 (상태, 화면 등록·이동, 로그인, 갱신. 등록 창구 ERV)
js/components.js         여러 화면이 쓰는 표·카드·빈 상태
js/views/*.js            화면 하나당 파일 하나
js/features/*.js         기능 파일 (index.html 한 줄로 켜고 끔)
js/vendor/chart.umd.js   Chart.js 4.4.1 (MIT)
worker/src/index.js      요청 라우터, 1분 cron
worker/src/auth.js       로그인(디스코드·구글), 로그인 수단 연결, 세션
worker/src/collect.js    경기 수집 (내 경기, 최근 기록 분석)
worker/src/guest.js      로그인 없는 조회 (방문자 횟수 제한)
worker/src/user.js       계정 데이터 (사용량, 가져오기, 삭제, bootstrap)
worker/src/store.js      D1 도우미, 잠금, 메타·시즌·시즌 통계 캐시
worker/src/er-api.js     게임 API 호출, 경기 정규화
worker/src/ext.js        확장 고리, worker/src/features/*.js 기능별 서버 파일
worker/migrations/*.sql  D1 테이블 구조
tools/version.py         버전 맞추기 (아래)
tools/build_names.py     이름표 SQL 만들기 (update-names.yml 주간 작업에서 씀)
tools/mock_discord.py    개발용 가짜 디스코드·구글 로그인 (가짜 게임 API는 tests/mock_random_api.py)
tests/                   자동 시험 (아래)
research/                기준값·실험체 가이드 분석 코드 (원자료는 올리지 않음)
apps-script/             v0.1 시절 구글 시트 데이터 창구 (더 쓰지 않음, 기록용)
```

## 시험

| 명령 | 내용 | 시간 |
|---|---|---|
| `npm run lint` | 린터(ESLint): 안 쓰는 변수, 오타 난 이름 같은 실수 | 수 초 |
| `npm run format:check` | 포매터(Prettier): 코드 모양이 규칙대로인지. 고칠 때는 `npm run format` | 수 초 |
| `python3 tools/version.py` | 세 곳의 버전과 index.html 꼬리표가 같은지 | 즉시 |
| `node tests/fuzz_unit.mjs` | 경기 변환·분석·진단·가이드 무작위 시험 | 1초 |
| `node tests/fuzz_patch.mjs` | 기존 경기 덮어쓰기 SQL 시험 | 1초 |
| `python3 tests/fuzz_server.py 1 2` | 서버 전체: 가짜 게임 API + 가짜 로그인 + 임시 DB로 수집 결과를 정답과 맞춤 (`tools/mock_discord.py`를 먼저 띄운다, `worker/`에서 `npm ci` 필요) | 시드당 1~2분 |
| `python3 tests/ui/run.py pages <폴더>` | 화면 사진 (Playwright). `character`도 있음 | 1분 |

린터·포매터는 저장소 맨 위 폴더에서 `npm install`을 한 번 해 두면 쓸 수 있다(사이트 동작과는 무관한 개발 도구).

GitHub Actions(`.github/workflows/test.yml`)가 모든 브랜치 push와 PR에서 위 시험(사진 제외)을 돌린다. 서버 배포(`deploy-worker.yml`)는 이 시험이 통과해야 DB 구조 적용·배포로 넘어간다. 사이트(GitHub Pages)는 main에 올라가면 바로 반영되므로 브랜치에서 시험이 통과한 뒤 main에 합친다.

## 버전

끝자리를 0.01씩 올린다 (v0.7.5 → v0.7.6). 큰 단위로 올릴 때는 따로 정한다.

```bash
python3 tools/version.py v0.7.6
```

이 명령이 `js/core.js`, `worker/src/index.js`의 VERSION과 index.html의 `?v=` 꼬리표를 함께 바꾼다. 내 계정 화면에서 사이트·서버 버전을 볼 수 있다.

## 외부 라이브러리

- [Chart.js](https://www.chartjs.org/) 4.4.1, MIT. `js/vendor/chart.LICENSE.md`
