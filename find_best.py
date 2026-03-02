
import pandas as pd
df = pd.read_csv('grid_search_all_results.csv')
# 筛选年化 > 12% 且 |回撤| < 年化
filtered = df[(df['Annual_Return'] > 0.12) & (df['Max_Drawdown'].abs() < df['Annual_Return'])]
if filtered.empty:
    print("没有找到完全符合 (回撤 < 年化) 的组合。")
    # 尝试稍微放宽条件，看最接近的
    df['gap'] = df['Max_Drawdown'].abs() - df['Annual_Return']
    print("\n展示最接近目标的组合 (gap = |回撤| - 年化):")
    print(df.sort_values('gap').head(10).to_string(index=False))
else:
    print("找到符合条件的组合:")
    print(filtered.sort_values('Calmar', ascending=False).to_string(index=False))
