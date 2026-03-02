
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
    print("=== 相关性约束评估测试 (Correlation Constraint Evaluation) ===")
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

    # 定义测试用例：不加约束 vs 加约束 (0.7) vs 严苛约束 (0.5)
    test_cases = [
        {"name": "不加相关性约束 (Corr=1.0)", "params": {"CORRELATION_THRESHOLD": 1.0}},
        {"name": "标准相关性约束 (Corr=0.7)", "params": {"CORRELATION_THRESHOLD": 0.7}},
        {"name": "严苛相关性约束 (Corr=0.5)", "params": {"CORRELATION_THRESHOLD": 0.5}},
    ]

    results = []
    for case in test_cases:
        print(f"\n正在测试: {case['name']}...")
        metrics = run_test_case(price_open, price_close, case['params'])
        results.append({
            "配置名称": case['name'],
            "年化收益": metrics['年化收益率'],
            "最大回撤": metrics['最大回撤'],
            "夏普比率": metrics['夏普比率'],
            "日换手率": metrics['平均日换手率'],
            "卡尔玛比率": metrics['卡尔玛比率']
        })

    # 打印对比表格
    print("\n" + "="*95)
    print(f"{'配置方案':<30} | {'年化收益':<10} | {'最大回撤':<10} | {'夏普比率':<8} | {'卡尔玛比率':<8} | {'换手率':<8}")
    print("-" * 95)
    for res in results:
        print(f"{res['配置名称']:<30} | {res['年化收益']:>10.2%} | {res['最大回撤']:>10.2%} | {res['夏普比率']:>8.2f} | {res['卡尔玛比率']:>8.2f} | {res['日换手率']:>8.2%}")
    print("="*95)
    
    # 简单的分析结论
    print("\n评估建议:")
    base = results[0]
    std = results[1]
    
    ret_diff = std['年化收益'] - base['年化收益']
    dd_diff = std['最大回撤'] - base['最大回撤'] # 回撤是负数，dd_diff > 0 表示回撤减小
    
    if dd_diff > 0:
        print(f"1. 风险改善：引入标准约束后，最大回撤改善了 {dd_diff:.2%}。")
    else:
        print(f"1. 风险变化：引入标准约束后，最大回撤变化了 {dd_diff:.2%}。")
        
    if ret_diff > 0:
        print(f"2. 收益提升：年化收益提升了 {ret_diff:.2%}。")
    else:
        print(f"2. 收益牺牲：为了风险分散，年化收益牺牲了 {abs(ret_diff):.2%}。")
        
    print(f"3. 综合效率：夏普比率从 {base['夏普比率']:.2f} 变动至 {std['夏普比率']:.2f}。")

if __name__ == "__main__":
    main()
