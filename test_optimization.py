
import os
import pandas as pd
import numpy as np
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
    print("开始测试不同策略参数配置...")
    data_dir = basic_conf.DATA_DIR
    print(f"数据目录: {data_dir}")
    price_open, price_close = load_excel_data_from_dir(data_dir)
    
    if price_close is None:
        print("未找到数据。")
        return
    print(f"加载了 {len(price_close)} 行数据。")

    # 时间过滤
    price_close.index = pd.to_datetime(price_close.index)
    price_close = price_close.sort_index()
    if hasattr(basic_conf, 'START_DATE'):
        price_close = price_close.loc[basic_conf.START_DATE:]
        if price_open is not None:
            price_open.index = pd.to_datetime(price_open.index)
            price_open = price_open.sort_index().loc[basic_conf.START_DATE:]

    test_cases = [
        {"name": "基准 (LOOKBACK=10, 无缓冲区)", "params": {"LOOKBACK": 10, "BUFFER_THRESHOLD": 0.0, "MOMENTUM_WEIGHTS": None}},
        {"name": "优化 1 (LOOKBACK=20, 无缓冲区)", "params": {"LOOKBACK": 20, "BUFFER_THRESHOLD": 0.0, "MOMENTUM_WEIGHTS": None}},
        {"name": "优化 2 (LOOKBACK=20, 缓冲区=1%)", "params": {"LOOKBACK": 20, "BUFFER_THRESHOLD": 0.01, "MOMENTUM_WEIGHTS": None}},
        {"name": "优化 3 (LOOKBACK=40, 缓冲区=1%)", "params": {"LOOKBACK": 40, "BUFFER_THRESHOLD": 0.01, "MOMENTUM_WEIGHTS": None}},
        {"name": "优化 4 (多窗口 20/60, 缓冲区=1%)", "params": {"MOMENTUM_WEIGHTS": {20: 0.4, 60: 0.6}, "BUFFER_THRESHOLD": 0.01}},
        {"name": "优化 5 (多窗口 20/60, 缓冲区=2%)", "params": {"MOMENTUM_WEIGHTS": {20: 0.4, 60: 0.6}, "BUFFER_THRESHOLD": 0.02}},
    ]

    results = []
    for case in test_cases:
        print(f"\n正在测试: {case['name']}...")
        metrics = run_test_case(price_open, price_close, case['params'])
        results.append({
            "配置名称": case['name'],
            "年化收益": f"{metrics['年化收益率']:.2%}",
            "最大回撤": f"{metrics['最大回撤']:.2%}",
            "夏普比率": f"{metrics['夏普比率']:.2f}",
            "日换手率": f"{metrics['平均日换手率']:.2%}",
            "卡尔玛比率": f"{metrics['卡尔玛比率']:.2f}"
        })

    print("\n" + "="*80)
    print(f"{'配置名称':<30} | {'年化收益':<10} | {'最大回撤':<10} | {'夏普':<6} | {'换手率':<8} | {'卡尔玛':<6}")
    print("-" * 80)
    for res in results:
        print(f"{res['配置名称']:<30} | {res['年化收益']:<10} | {res['最大回撤']:<10} | {res['夏普比率']:<6} | {res['日换手率']:<8} | {res['卡尔玛比率']:<6}")
    print("="*80)

if __name__ == "__main__":
    main()
