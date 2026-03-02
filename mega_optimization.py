
import os
import pandas as pd
import numpy as np
from itertools import product
from multiprocessing import Pool, cpu_count
from data.data_loader import load_excel_data_from_dir
from backtest.backtest_engine import run_backtest
from utils.performance_metrics import calculate_metrics
import config.basic_config as basic_conf
import config.strategy_config as strat_conf
import time
import sys

# --- 屏蔽回测中的打印输出以加速寻优 ---
class SuppressPrint:
    def __enter__(self):
        self._original_stdout = sys.stdout
        sys.stdout = open(os.devnull, 'w')
    def __exit__(self, exc_type, exc_val, exc_tb):
        sys.stdout.close()
        sys.stdout = self._original_stdout

# ---------------------------------------------------------
# 大规模参数寻优脚本 (Mega Strategy Optimizer)
# ---------------------------------------------------------

class MockConfig:
    def __init__(self, **kwargs):
        # 复制原始配置中的所有大写变量
        for k, v in vars(strat_conf).items():
            if k.isupper():
                setattr(self, k, v)
        # 覆盖传入的参数
        for k, v in kwargs.items():
            setattr(self, k, v)

# 全局变量，用于子进程访问数据
GLOBAL_DATA = {}

def init_worker(price_open, price_close):
    GLOBAL_DATA['price_open'] = price_open
    GLOBAL_DATA['price_close'] = price_close

def run_single_backtest(params):
    """子进程运行的回测函数"""
    try:
        with SuppressPrint():
            price_open = GLOBAL_DATA['price_open']
            price_close = GLOBAL_DATA['price_close']
            
            # 处理动量权重逻辑
            lookback = params['LOOKBACK']
            if params.get('MOMENTUM_TYPE') == 'double':
                params['MOMENTUM_WEIGHTS'] = {lookback: 0.4, 60: 0.6}
            else:
                params['MOMENTUM_WEIGHTS'] = None
                
            config = MockConfig(**params)
            strat_ret, nav, weights, bench_ret, bench_nav, contributions = run_backtest(price_open, price_close, config)
            metrics = calculate_metrics(strat_ret, bench_ret, config.RISK_FREE_RATE, daily_weights=weights)
            
            res = params.copy()
            res.update({
                'Annual_Return': metrics['年化收益率'],
                'Max_Drawdown': metrics['最大回撤'],
                'Sharpe': metrics['夏普比率'],
                'Calmar': metrics['卡尔玛比率'],
                'Turnover': metrics['平均日换手率']
            })
            return res
    except Exception as e:
        return None

def main():
    print("START mega optimization...")
    data_dir = basic_conf.DATA_DIR
    price_open, price_close = load_excel_data_from_dir(data_dir)
    
    if price_close is None:
        print("ERROR: data not found.")
        return

    # 时间过滤
    price_close.index = pd.to_datetime(price_close.index)
    price_close = price_close.sort_index()
    if hasattr(basic_conf, 'START_DATE'):
        price_close = price_close.loc[basic_conf.START_DATE:]
        if price_open is not None:
            price_open.index = pd.to_datetime(price_open.index)
            price_open = price_open.sort_index().loc[basic_conf.START_DATE:]

    # --- 1. 定义全量参数网格 ---
    param_grid = {
        'LOOKBACK': [10, 20, 30, 45, 60],
        'HOLDING': [5, 10, 20, 30],
        'TOP_K': [1, 2, 3, 4, 5],
        'BUFFER_THRESHOLD': [0.0, 0.01, 0.02],
        'CORRELATION_THRESHOLD': [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
        'MA_WINDOW': [60, 120, 200, 250],
        'TARGET_VOL': [0.1, 0.2, 0.3, 0.4, 0.5],
        'MOMENTUM_TYPE': ['single', 'double']
    }

    keys, values = zip(*param_grid.items())
    combinations = [dict(zip(keys, v)) for v in product(*values)]
    
    total_tasks = len(combinations)
    print(f"total combinations: {total_tasks}")
    print(f"cpu cores used: {cpu_count()}")

    # --- 2. 使用进程池并行计算 ---
    start_time = time.time()
    results = []
    
    with Pool(processes=cpu_count(), initializer=init_worker, initargs=(price_open, price_close)) as pool:
        # 使用 imap 以节省内存并实时跟进进度
        for i, res in enumerate(pool.imap_unordered(run_single_backtest, combinations)):
            if res:
                results.append(res)
            
            if (i + 1) % 500 == 0:
                elapsed = time.time() - start_time
                speed = (i + 1) / elapsed
                remaining = (total_tasks - (i + 1)) / speed
                msg = f"进度: {i+1}/{total_tasks} | 耗时: {elapsed:.0f}s | 预计剩余: {remaining:.0f}s"
                print(msg)
                try:
                    with open("progress.txt", "w", encoding="utf-8") as f:
                        f.write(msg)
                except:
                    pass

    # --- 3. 结果整理与保存 ---
    df_results = pd.DataFrame(results)
    df_results.to_csv("mega_optimization_results.csv", index=False)
    
    # 筛选目标：年化 > 12% 且 |最大回撤| < 年化收益
    filtered = df_results[
        (df_results['Annual_Return'] > 0.12) & 
        (df_results['Max_Drawdown'].abs() < df_results['Annual_Return'])
    ]
    
    print("\n" + "="*120)
    print("🏆 最优策略组合筛选 (按卡尔玛比率排序):")
    print("-" * 120)
    
    if filtered.empty:
        print("⚠️ 未发现完全符合 (回撤 < 年化) 的组合。展示综合表现前 15 的组合：")
        top_15 = df_results.sort_values('Calmar', ascending=False).head(15)
    else:
        print(f"✅ 找到 {len(filtered)} 个符合目标的组合！展示前 15 名：")
        top_15 = filtered.sort_values('Calmar', ascending=False).head(15)
        
    print(top_15.to_string(index=False))
    print("="*120)
    
    print(f"\n✅ 完整寻优结果已保存至: mega_optimization_results.csv")
    print(f"📊 总耗时: {(time.time() - start_time)/60:.2f} 分钟")

if __name__ == "__main__":
    main()
