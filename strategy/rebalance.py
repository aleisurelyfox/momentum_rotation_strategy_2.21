
import pandas as pd
import numpy as np

# ==========================================
# 调仓计划模块 (Rebalance Schedule)
# ==========================================
# 该模块负责生成调仓时间表，决定在哪一天进行买卖操作。

def make_rebalance_schedule(dates, lookback, holding_period):
    '''
    生成调仓日历。
    
    参数:
        dates: 所有交易日的列表 (DatetimeIndex)
        lookback: 回溯期 (最初的一段时间由于数据不足，无法计算指标，需要跳过)
        holding_period: 持仓周期 (每隔多少天调仓一次)
        
    返回:
        schedule: 一个布尔序列 (Series)，True 表示该日是调仓日。
    '''
    # 初始化一个全为 False 的序列
    schedule = pd.Series(False, index=dates)
    
    # 跳过最初的 lookback 天（因为那时候动量指标还没算出来）
    valid_dates = dates[lookback:]
    
    # 每隔 holding_period 天取一个日期
    # range(start, stop, step)
    rebalance_indices = range(0, len(valid_dates), holding_period)
    
    # 获取这些日期
    rebalance_dates = valid_dates[rebalance_indices]
    
    # 在 schedule 中将这些日期标记为 True
    schedule.loc[rebalance_dates] = True
    
    return schedule
