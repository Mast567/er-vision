# 분당 딜의 한 판 표준편차, 티어별 개인 딜 교환비(준 피해 합 ÷ 받은 피해 합)와 교환비 0.8 미만 판 비율, 그 판들의 평균 등수
import pandas as pd, numpy as np
df = pd.read_pickle('rel/df.pkl')
print('분당 딜 한 판 표준편차', round(float(df.dpm.std()), 1))
order = ['아이언','브론즈','실버','골드','플래티넘','다이아몬드','메테오라이트','미스릴']
for t in order:
    x = df[df.tier == t]; lo = x.trade < 0.8
    print(t, '교환비', round(float(x.dmg.sum() / x.taken.sum()), 3), '0.8 미만 비율', round(float(lo.mean()), 3), '평균 등수 0.8 미만', round(float(x[lo]['rank'].mean()), 2), '나머지', round(float(x[~lo]['rank'].mean()), 2))
