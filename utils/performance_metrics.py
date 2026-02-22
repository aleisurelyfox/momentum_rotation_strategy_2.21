
import numpy as np
import pandas as pd

# ==========================================
# 绩效评估模块 (Performance Metrics)
# ==========================================
# 该模块用于计算量化策略的各项核心评价指标。
# 通过这些指标，我们可以客观地评价策略的好坏。

def calculate_metrics(strategy_ret, benchmark_ret, risk_free_rate=0.0, daily_weights=None):
    '''
    计算策略的绩效指标。
    
    参数:
        strategy_ret: 策略的每日收益率序列
        benchmark_ret: 基准的每日收益率序列 (可选)
        risk_free_rate: 无风险利率 (年化，例如 0.03)
        daily_weights: 每日持仓权重 DataFrame (用于计算换手率)
        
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

    # --- 新增指标 (B类: 交易与盈亏特征) ---
    
    # 日胜率 (Daily Win Rate)
    # 收益 > 0 的交易日天数 / 总交易日天数
    win_days = (strategy_ret > 0).sum()
    loss_days = (strategy_ret < 0).sum()
    total_trade_days = win_days + loss_days
    if total_trade_days > 0:
        daily_win_rate = win_days / total_trade_days
    else:
        daily_win_rate = 0.0
    metrics['日胜率'] = daily_win_rate

    # 日盈亏比 (Profit/Loss Ratio)
    # 平均盈利日的收益 / |平均亏损日的收益|
    avg_win = strategy_ret[strategy_ret > 0].mean() if win_days > 0 else 0.0
    avg_loss = strategy_ret[strategy_ret < 0].mean() if loss_days > 0 else 0.0
    if abs(avg_loss) > 0:
        pl_ratio = avg_win / abs(avg_loss)
    else:
        pl_ratio = 0.0 # 避免除以零
    metrics['日盈亏比'] = pl_ratio
    
    # 平均日收益 (Average Daily Return)
    metrics['平均日收益'] = strategy_ret.mean()

    # --- 新增指标 (A类补充: 进阶风险收益比) ---
    
    # 卡尔玛比率 (Calmar Ratio)
    # 年化收益率 / |最大回撤|
    max_dd = abs(dd.min())
    if max_dd > 0:
        calmar = ann_ret / max_dd
    else:
        calmar = 0.0
    metrics['卡尔玛比率'] = calmar

    # --- 新增指标 (C类: 极端情况与连胜连败) ---
    
    # 单日最大涨跌幅
    metrics['单日最大涨幅'] = strategy_ret.max()
    metrics['单日最大跌幅'] = strategy_ret.min()
    
    # 最大连续盈利/亏损天数
    # 通过判断收益率正负符号的变化来计算
    signs = np.sign(strategy_ret)
    # 过滤掉 0 (无交易日)
    signs = signs[signs != 0]
    
    if len(signs) > 0:
        # 寻找连续段
        # 比较当前元素和下一个元素是否不相等，不相等的位置即为分界点
        change_points = (signs != signs.shift()).cumsum()
        # 统计每个分界段的长度
        streaks = signs.groupby(change_points).count()
        # 获取每段的符号（取每段第一个值即可）
        streak_signs = signs.groupby(change_points).first()
        
        max_win_streak = streaks[streak_signs > 0].max() if (streak_signs > 0).any() else 0
        max_loss_streak = streaks[streak_signs < 0].max() if (streak_signs < 0).any() else 0
    else:
        max_win_streak = 0
        max_loss_streak = 0
        
    metrics['最大连续盈利天数'] = max_win_streak
    metrics['最大连续亏损天数'] = max_loss_streak

    # --- 新增指标 (D类: 运营成本/换手率) ---
    
    # 换手率 (Turnover Rate)
    # 计算每日持仓权重的变化量 (双边换手率通常指买入+卖出，这里计算单边或者总变动)
    # 这里计算总变动 sum(|w_t - w_{t-1}|)
    if daily_weights is not None:
        # 填充缺失值，确保计算连续
        w_filled = daily_weights.fillna(0.0)
        # 计算每日变动绝对值之和
        daily_turnover = w_filled.diff().abs().sum(axis=1)
        # 平均日换手率
        avg_turnover = daily_turnover.mean()
        metrics['平均日换手率'] = avg_turnover
    else:
        metrics['平均日换手率'] = 0.0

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
