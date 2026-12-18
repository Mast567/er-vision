# research — 평가 기준·실험체 가이드를 만든 분석 코드

사이트가 쓰는 숫자 두 묶음이 여기서 나온다.

| 나온 것 | 쓰이는 곳 |
|---|---|
| 티어별 기준값, RP 공식 확인(등수 점수 + 킬 점수), 전투 지표 퍼짐 | `js/insight.js` 의 `BENCH`(`rankPts`·`elimPts`·`day1DownPts`·`breakPts`), `combatSd` (손으로 옮김) |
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
| 4 | `bin/analyze.py` | RP 공식 확인(구간별 3점 이내 비율), 티어별 손익분기·지표 중앙값 (화면에 출력) | — |
| 5 | `bin/build.py` | 분석용 표로 정리 | `rel/df.pkl` |
| 6 | `bin/analyze_rel2.py`, `bin/kda.py` | 같은 등수·티어 안에서 지표 ↔ RP 관계, 부트스트랩 구간 | `rel/results2.json` |
| 7 | `bin/combat.py`, `bin/trade_bench.py`, `bin/vision.py` | 전투 지표 퍼짐, 딜 교환비 기준, 시야 관계 (화면에 출력) | — |
| 8 | `bin/export.py` | 관계도 보고서용 파일 | `rel/out/` |

상위 랭커 비교(선택): `bin/sample_top.py` → `bin/analyze_top.py` → `bin/export_top.py`.

게임 안 RP 공식(2026-12부터 이 공식을 쓴다):

```
게임 안 RP = 등수 점수 + 킬 점수 + 기타
킬 점수   = 제거 단가 × teamElimination + 제거 단가 × 0.5 × teamDownCanEliminate
          + 1일차 빈사 단가 × teamDownCanNotEliminate + 3 × breakCount
```

| 등수 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| 등수 점수 | 40 | 25 | 20 | 10 | 5 | 5 | 0 | 0 |
| 제거 단가 | 10 | 9 | 8 | 7 | 6 | 6 | 4 | 4 |
| 1일차 빈사 단가 | 3 | 3 | 3 | 3 | 2 | 2 | 2 | 2 |

- `teamElimination` 은 팀 전멸 수가 아니라 우리 팀이 낸 **제거** 수다. 스크립트와 화면 모두 "제거"로 부른다.
- 예전 스크립트는 킬·어시·제거 단가를 회귀로 맞췄다. 지금은 `analyze.py`·`analyze_rel2.py`·`analyze_top.py` 가 위 공식으로 계산하고, 남는 부분(기타)이 몇 %나 3점 안에 드는지 확인한다.
- 재료 칸(`teamDownCanEliminate`·`teamDownCanNotEliminate`·`breakCount`)은 `sample_v2.py` 표본(`data/games_v2.jsonl`)에만 있다. `sample.py`·`refetch.py`·`sample_chars.py`·`sample_top.py`·`slim_v2.py` 의 `keep` 목록에는 없어서, 이 표본으로 돌리면 공식 확인과 킬 점수(`killPts`)를 비워 둔다.
- 이 아래와 `rel/` 의 옛 결과 숫자는 옛 회귀 방식으로 낸 값이다. 다시 돌리기 전까지 그대로 둔다.

### 2. 실험체 가이드 (v0.7.4 ~ v0.7.5)

| 순서 | 스크립트 | 하는 일 | 출력 |
|---|---|---|---|
| 1 | `bin/official.py` | 공식 데이터 표(역할군·사거리·무기별 평가) | `official/*.json` |
| 2 | `bin/sample_chars.py` | 이번 시즌 랭크 4,000판을 MMR 구간이 고르게 모은다 | `data/chars_games.jsonl` |
| 3 | `bin/refetch_roles.py` | 같은 판을 다시 받아 평타·스킬 딜, CC, 회복 칸을 더한다 | `data/chars_games2.jsonl` |
| 4 | `bin/analyze_guide.py` | 조합별 성향·지표 관계·빌드 (번호만) | `rel/charguide.json` |
| 5 | `cp rel/charguide.json ../data/charguide.json` | 사이트에 반영 | — |

### 3. 습관·상황 피드백 (v0.8)

| 순서 | 스크립트 | 하는 일 | 출력 |
|---|---|---|---|
| 1 | `bin/sample_v2.py` | 이번 시즌 랭크 4,000판. 경기 기록 칸을 거의 다 남긴다(장비 등급, 분당 크레딧, 팀 다운 등). 닉네임·킬러 닉네임은 지우고 킬러는 같은 판 줄 번호로만 | `data/games_v2.jsonl` |
| 2 | `bin/build_v2.py` | 분석용 표 | `rel/v2.pkl` |
| 3 | `bin/analyze_v2.py`, `bin/analyze_v2b.py` | 습관·상황 후보가 등수·게임 안 RP와 관계있는지. `v2b` 는 같은 구간·같은 생존 시간(분) 안에서 잰다 (화면 출력) | `rel/v2b.pkl` |
| 4 | `bin/slim_v2.py` | 가이드 입력 모양으로 줄이고 장비 평균 등급(`gradeAvg`)을 더한다 | `data/chars_games_v2.jsonl` |
| 5 | `bin/analyze_guide.py data/chars_games_v2.jsonl` | 가이드 + 장비 속도(`gear`) 기준과 구간별 분당 장비 곡선(`gearCurve`) | `rel/charguide.json` |
| 6 | `cp rel/charguide.json ../data/charguide.json` | 사이트에 반영 | — |

2026-12 결과(같은 생존 시간 안 등수 순위 상관): 장비 +0.24, 분당 킬+어시 +0.21, 분당 사냥 딜 +0.14, 딜 교환비 +0.10, 분당 딜 +0.06. 시야 +0.05, 킬 관여율 −0.01, 카메라 +0.06, 남긴 크레딧 +0.03 은 관계가 거의 없어 습관에서 뺐다. 이 숫자가 `js/charguide.js` 의 `HABITS[].weight` 다.

상황 검증 `bin/analyze_situations.py` (화면 출력, 2026-12):

- 앞서다 역전: 10분 팀 킬 1~2위 팀 9,158개 중 29.5%가 5위 이하로 끝났다. 같은 생존 시간 안에서 지킨 쪽과 역전당한 쪽 차이(표준편차 단위)는 장비 0.70, 분당 킬+어시 0.51, 분당 사냥 0.48, 딜 교환비 0.19. 시야·카메라·드론은 시간을 맞추면 0.1 안팎으로 줄었다. 홈 "앞선 판 지키기"(`CharGuide.comeback`)로 넣었다. 10분 팀 킬 로비 순위는 서버가 경기 상세에서 `lead10` 으로 저장한다.
- TOP3에서 1등 못 함: 1등과 2~3등 차이는 분당 킬+어시 0.85, 딜 교환비 0.46, 장비 0.36. 1등은 끝까지 살아남아 생존 시간을 맞출 수 없어서 원인보다는 묘사에 가깝다(결과가 지표를 만들었을 수도 있음).
- 같은 유형에게 반복해서 죽음: 원거리에게 죽은 비율 0.439, 로비 구성으로 기대되는 값 0.43. 내 무기가 근거리든 원거리든 같다. 킬러 유형별로 습관 차이도 0.08 이하. 근거 없음, 넣지 않는다.

코멘트 검증 (선수별 기록, 2026-12):

| 순서 | 스크립트 | 하는 일 | 결과 |
| --- | --- | --- | --- |
| 1 | `bin/sample_players.py 400` | `data/games_v2.jsonl` 의 판에서 선수를 골라 이번 시즌 랭크 판을 20~80판씩 모은다. 닉네임·UID는 남기지 않고 선수 번호만 | `data/players_v1.jsonl` |
| 2 | `bin/analyze_players.py` | 홀짝 판 꾸준함, 다른 판 RP 예측, 틸트, 진단(오늘의 한 줄) 재현 (화면 출력) | — |

2026-12 결과(400명, 25,699판):

- 꾸준함(같은 선수 홀수판·짝수판 상관): 분당 시야 0.93, 분당 사냥 0.89, 분당 딜 0.86, 딜 교환비 0.82, 10분 수입 0.79, 분당 킬+어시 0.73, 장비 0.62, 게임 안 RP 0.60, 등수 0.45, 10분 안 탈락 0.21. 10분 안 탈락은 선수 사이 차이가 거의 운이라 한 사람을 말하려면 수백 판이 든다.
- 다른 묶음의 게임 안 RP를 함께 예측할 때 고유 몫(표준화): 10분 수입 +0.23, 분당 킬+어시 +0.17, 10분 안 탈락 −0.14, 분당 딜 +0.11. 분당 사냥(+0.04)은 10분 수입과 겹치고(선수 단위 상관 0.68), 시야(+0.06)·장비(+0.02)도 대부분 다른 지표와 겹친다.
- 틸트: 연속 RP 하락 뒤, 하루 6판째 뒤, 새벽 1~5시 판 모두 그 선수 평소 대비 ±2 RP 안. 근거 없음.
- 진단 재현: 앞 절반에서 1순위로 뽑힌 나쁜 묶음 35건이 앞 절반 31.0 RP 차이 → 뒤 절반 −1.6 RP(오차 3.2). 사이트 기준 "확실"에 든 것은 0건.
- `mmrAfter` 가 0으로 비는 판이 랭크 판의 약 0.16%. 실제 변화는 `mmrGainInGame + mmrLossEntryCost` 이고, 다음 판 `mmrBefore` 가 그 값과 맞는다.

역할 분류 검토(선택, 본인만 봄): `bin/names.py` → `bin/analyze_roles.py` → `bin/export_roles.py` (`rel/out/roles_table.json`, 이름 포함이라 공개하지 않는다).

## 패치 뒤 다시 돌릴 때

새 시즌이나 큰 패치 뒤에는 가이드 2~5단계를 다시 돌린다. 시즌 번호가 바뀌면 `sample.py` 의 `SEASONS`·랭킹 주소, `sample_chars.py`·`sample_top.py` 의 `SEASON` 을 새 시즌 ID로 바꾼다. 기준값(1단계)이 바뀌면 `js/insight.js` 의 숫자를 함께 고치고 `tests/fuzz_unit.mjs` 를 돌린다.
