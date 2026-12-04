# research — 평가 기준·실험체 가이드를 만든 분석 코드

사이트가 쓰는 숫자 두 묶음이 여기서 나온다.

| 나온 것 | 쓰이는 곳 |
|---|---|
| 티어별 기준값, RP 공식(등수 점수·킬·어시·팀 전멸), 로비 보정, 전투 지표 퍼짐 | `js/insight.js` 의 `BENCH`, `combatSd`, `lobbyAdj` (손으로 옮김) |
| 실험체+무기 조합별 성향·지표 관계·빌드 | `data/charguide.json` (`bin/analyze_guide.py` 출력 `rel/charguide.json` 을 복사) |

원자료(다른 선수의 경기 기록), 공식 데이터 표, 게임 이름표는 저장소에 올리지 않는다(`.gitignore`). 코드만 올린다. 다시 만들려면 아래 순서로 받아서 돌린다.

## 지켜야 할 것

- **API 키**: 코드에 쓰지 않는다. 환경 변수 `ER_API_KEY` 로 준다. 운영 서버와 같은 키라면 스크립트 안의 호출 간격(`GAP`, `time.sleep`)을 줄이지 않는다. 운영 서버 몫을 빼고 남는 만큼만 쓴다.
- **닉네임**: 다음 선수를 찾는 데만 메모리에 두고 파일에 저장하지 않는다. 결과에는 집계 숫자만 남긴다.
- **게임 텍스트**: 캐릭터·무기·지역 이름 등은 `names/` 에만 두고(본인 확인용), 사이트에 올리는 `data/charguide.json` 에는 번호만 넣는다.

## 실행 위치

모든 스크립트는 이 폴더(`research/`)에서 실행한다. 경로가 `data/`, `rel/`, `official/`, `names/` 상대 경로다.

```bash
cd research
export ER_API_KEY=...   # 키는 직접 입력. 파일에 저장하지 않는다
```

필요한 것: Python 3.11+, `pandas`, `numpy`.

## 순서

### 1. 평가 기준 (v0.7 ~ v0.7.3)

| 순서 | 스크립트 | 하는 일 | 출력 |
|---|---|---|---|
| 1 | `bin/sample.py` | 상위 랭커에서 시작해 여러 MMR 구간의 랭크 판 상세를 모은다 | `data/games.jsonl` |
| 2 | `bin/refetch.py` | 같은 판을 다시 받아 시야·받은 피해·크레딧을 더한다 | `data/games2.jsonl` |
| 3 | `bin/players.py` | 표본 선수 일부의 지난 시즌 통계 | `data/players.jsonl` |
| 4 | `bin/analyze.py` | RP 공식, 티어별 손익분기·지표 중앙값 (화면에 출력) | — |
| 5 | `bin/build.py` | 분석용 표로 정리 | `rel/df.pkl` |
| 6 | `bin/analyze_rel2.py`, `bin/kda.py` | 같은 등수·티어 안에서 지표 ↔ RP 관계, 부트스트랩 구간 | `rel/results2.json` |
| 7 | `bin/combat.py`, `bin/trade_bench.py`, `bin/vision.py` | 전투 지표 퍼짐, 딜 교환비 기준, 시야 관계 (화면에 출력) | — |
| 8 | `bin/export.py` | 관계도 보고서용 파일 | `rel/out/` |

상위 랭커 비교(선택): `bin/sample_top.py` → `bin/analyze_top.py` → `bin/export_top.py`.

### 2. 실험체 가이드 (v0.7.4 ~ v0.7.5)

| 순서 | 스크립트 | 하는 일 | 출력 |
|---|---|---|---|
| 1 | `bin/official.py` | 공식 데이터 표(역할군·사거리·무기별 평가) | `official/*.json` |
| 2 | `bin/sample_chars.py` | 이번 시즌 랭크 4,000판을 MMR 구간이 고르게 모은다 | `data/chars_games.jsonl` |
| 3 | `bin/refetch_roles.py` | 같은 판을 다시 받아 평타·스킬 딜, CC, 회복 칸을 더한다 | `data/chars_games2.jsonl` |
| 4 | `bin/analyze_guide.py` | 조합별 성향·지표 관계·빌드 (번호만) | `rel/charguide.json` |
| 5 | `cp rel/charguide.json ../data/charguide.json` | 사이트에 반영 | — |

역할 분류 검토(선택, 본인만 봄): `bin/names.py` → `bin/analyze_roles.py` → `bin/export_roles.py` (`rel/out/roles_table.json`, 이름 포함이라 공개하지 않는다).

## 패치 뒤 다시 돌릴 때

새 시즌이나 큰 패치 뒤에는 가이드 2~5단계를 다시 돌린다. 시즌 번호가 바뀌면 `sample.py` 의 `SEASONS`·랭킹 주소, `sample_chars.py`·`sample_top.py` 의 `SEASON` 을 새 시즌 ID로 바꾼다. 기준값(1단계)이 바뀌면 `js/insight.js` 의 숫자를 함께 고치고 `tests/fuzz_unit.mjs` 를 돌린다.
