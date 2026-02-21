
import numpy as np
import pandas as pd

# ==========================================
# 绩效评估模块 (Performance Metrics)
# ==========================================
# 该模块用于计算量化策略的各项核心评价指标。
# 通过这些指标，我们可以客观地评价策略的好坏。

def calculate_metrics(strategy_ret, benchmark_ret, risk_free_rate=0.0):
    '''
    计算策略的绩效指标。
    
    参数:
        strategy_ret: 策略的每日收益率序列
        benchmark_ret: 基准的每日收益率序列 (可选)
        risk_free_rate: 无风险利率 (年化，例如 0.03)
        
    返回:
        metrics: 包含各项指标的字典
    '''
    metrics = {}
    
    # 1. 总收益率 (Total Return)
    # 策略从开始到结束的累计涨幅。
    # 公式：(1+r1)*(1+r2)*... - 1
    total_ret = (1 + strategy_ret).prod() - 1
    metrics['总收益率'] = total_ret
    
    # 2. 年化收益率 (Annual Return)
    # 将总收益率折算成每年的平均收益率，方便比较。
    # 假设一年有 252 个交易日。
    n_days = len(strategy_ret)
    if n_days > 0:
        ann_ret = (1 + total_ret) ** (252.0 / n_days) - 1
    else:
        ann_ret = 0.0
    metrics['年化收益率'] = ann_ret
    
    # 3. 年化波动率 (Annual Volatility)
    # 衡量策略收益的不稳定性。波动率越大，风险越高。
    ann_vol = strategy_ret.std() * np.sqrt(252.0)
    metrics['年化波动率'] = ann_vol
    
    # 4. 夏普比率 (Sharpe Ratio)
    # 衡量“每承担一单位风险，获得了多少超额收益”。
    # 公式：(策略年化收益 - 无风险利率) / 年化波动率
    # 夏普比率越高越好，通常 >1 算不错，>2 非常优秀。
    excess_ret = strategy_ret - risk_free_rate/252.0
    if ann_vol > 0:
        sharpe = (excess_ret.mean() * 252.0) / ann_vol
    else:
        sharpe = 0.0
    metrics['夏普比率'] = sharpe
    
    # 5. 最大回撤 (Max Drawdown)
    # 历史上最大的从高点跌落的幅度。
    # 衡量策略最坏情况下的亏损程度。
    cum_ret = (1 + strategy_ret).cumprod()
    peak = cum_ret.cummax() # 历史最高点序列
    dd = (cum_ret - peak) / peak # 当前点距离最高点的跌幅
    metrics['最大回撤'] = dd.min() # 取最小（即负得最多）的值
    
    # 6. Alpha 和 Beta (相对于基准)
    if benchmark_ret is not None:
        # 确保日期对齐
        common_idx = strategy_ret.index.intersection(benchmark_ret.index)
        y = strategy_ret.loc[common_idx] # 策略
        x = benchmark_ret.loc[common_idx] # 基准
        
        if len(y) > 10:
            # 计算协方差矩阵
            cov = np.cov(y, x)[0, 1]
            var = np.var(x)
            
            # Beta (贝塔): 衡量策略对大盘变动的敏感度。
            # Beta = 1 表示随大盘同涨同跌；Beta = 0 表示与大盘无关。
            beta = cov / var if var > 0 else 0
            
            # Alpha (阿尔法): 衡量策略剔除大盘影响后的超额收益能力。
            # Alpha > 0 表示策略有战胜大盘的能力。
            alpha = (y.mean() * 252) - beta * (x.mean() * 252)
            
            metrics['阿尔法(Alpha)'] = alpha
            metrics['贝塔(Beta)'] = beta
            
            # 胜率 (Win Rate vs Benchmark)
            # 策略跑赢基准的天数占比
            win = (y > x).mean()
            metrics['跑赢基准胜率'] = win
            
    return metrics
