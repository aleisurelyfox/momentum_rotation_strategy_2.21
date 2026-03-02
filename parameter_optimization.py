
import os
import pandas as pd
import numpy as np
from itertools import product
from data.data_loader import load_excel_data_from_dir
from backtest.backtest_engine import run_backtest
from utils.performance_metrics import calculate_metrics
import config.basic_config as basic_conf
import config.strategy_config as strat_conf

class MockConfig:
    def __init__(self, **kwargs):
        # 复制原始配置中的所有大写变量
        for k, v in vars(strat_conf).items():
            if k.isupper():
                setattr(self, k, v)
        # 覆盖传入的参数
        for k, v in kwargs.items():
            setattr(self, k, v)

def run_test_case(price_open, price_close, params):
    config = MockConfig(**params)
    strat_ret, nav, weights, bench_ret, bench_nav, contributions = run_backtest(price_open, price_close, config)
    metrics = calculate_metrics(strat_ret, bench_ret, config.RISK_FREE_RATE, daily_weights=weights)
    return metrics

def main():
    print("=== 全域参数网格搜索优化 (Grid Search Optimization) ===")
    data_dir = basic_conf.DATA_DIR
    price_open, price_close = load_excel_data_from_dir(data_dir)
    
    if price_close is None:
        print("错误: 未找到数据。")
        return

    # 时间过滤
    price_close.index = pd.to_datetime(price_close.index)
    price_close = price_close.sort_index()
    if hasattr(basic_conf, 'START_DATE'):
        price_close = price_close.loc[basic_conf.START_DATE:]
        if price_open is not None:
            price_open.index = pd.to_datetime(price_open.index)
            price_open = price_open.sort_index().loc[basic_conf.START_DATE:]

    # 定义待测试的参数网格
    # 目标：年化 > 12%，回撤 < 年化
    param_grid = {
        'LOOKBACK': [10, 20, 30],
        'HOLDING': [5, 10, 20],
        'TOP_K': [2, 3],
        'CORRELATION_THRESHOLD': [0.5, 0.7, 1.0],
        'TARGET_VOL': [0.15, 0.20, 0.30] # 提高目标波动率以换取更高收益
    }

    # 生成所有组合
    keys, values = zip(*param_grid.items())
    combinations = [dict(zip(keys, v)) for v in product(*values)]
    
    print(f"总计需要测试 {len(combinations)} 种参数组合...")

    results = []
    for i, params in enumerate(combinations):
        if (i + 1) % 10 == 0:
            print(f"进度: {i+1}/{len(combinations)}...")
            
        metrics = run_test_case(price_open, price_close, params)
        
        # 记录核心数据
        res_item = params.copy()
        res_item.update({
            'Annual_Return': metrics['年化收益率'],
            'Max_Drawdown': metrics['最大回撤'],
            'Sharpe': metrics['夏普比率'],
            'Calmar': metrics['卡尔玛比率'],
            'Turnover': metrics['平均日换手率']
        })
        results.append(res_item)

    # 转换为 DataFrame 进行排序和筛选
    df_results = pd.DataFrame(results)
    
    # 筛选符合条件的：年化收益率 > 12% 且 |最大回撤| < 年化收益率
    # 注意：最大回撤是负数，所以我们比较 abs(Max_Drawdown) < Annual_Return
    filtered_df = df_results[
        (df_results['Annual_Return'] > 0.12) & 
        (np.abs(df_results['Max_Drawdown']) < df_results['Annual_Return'])
    ]
    
    # 按卡尔玛比率从高到低排序
    df_results = df_results.sort_values('Calmar', ascending=False)
    filtered_df = filtered_df.sort_values('Calmar', ascending=False)

    # 保存所有结果到 CSV
    df_results.to_csv("grid_search_all_results.csv", index=False)
    
    print("\n" + "="*110)
    print("🏆 筛选结果：符合 (年化>12% 且 |回撤|<年化) 的前 10 个最优组合：")
    print("-" * 110)
    if filtered_df.empty:
        print("未找到完全符合条件的组合。展示卡尔玛比率最高的前 10 个组合：")
        print(df_results.head(10).to_string(index=False))
    else:
        print(filtered_df.head(10).to_string(index=False))
    print("="*110)
    
    print(f"\n完整搜索结果已保存至: grid_search_all_results.csv")

if __name__ == "__main__":
    main()
