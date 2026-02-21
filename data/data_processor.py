
import pandas as pd
import numpy as np

# ==========================================
# 数据处理模块 (Data Processor)
# ==========================================
# 该模块提供基础的金融数据计算功能，如计算收益率、动量、均线和波动率。

def compute_daily_returns(price_df):
    '''
    计算每日收益率。
    公式：(今天价格 - 昨天价格) / 昨天价格
    使用 fillna(0.0) 将第一天的 NaN 填充为 0。
    '''
    return price_df.pct_change().fillna(0.0)

def compute_momentum(price_df, lookback):
    '''
    计算动量指标 (Momentum)。
    这里使用简单的收益率作为动量指标。
    公式：(今天价格 / N天前价格) - 1
    '''
    return price_df.pct_change(lookback)

def compute_moving_average(price_df, window):
    '''
    计算移动平均线 (Moving Average)。
    '''
    return price_df.rolling(window).mean()

def compute_volatility(returns_df, window=63):
    '''
    计算滚动波动率 (Rolling Volatility)。
    通常使用收益率的标准差来衡量。
    乘以 sqrt(252) 是为了将日波动率转化为年化波动率。
    '''
    return returns_df.rolling(window).std() * np.sqrt(252.0)
