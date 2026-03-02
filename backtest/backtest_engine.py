
import pandas as pd
import numpy as np
from strategy.rebalance import make_rebalance_schedule
from strategy.momentum_strategy import select_top_k, apply_ma_filter, apply_regime_filter
from data.data_processor import compute_daily_returns, compute_momentum

# ==========================================
# 回测引擎模块 (Backtest Engine)
# ==========================================
# 该模块将数据、策略逻辑组合起来，模拟策略的历史运行过程。
# 主要流程：
# 1. 计算因子（动量、收益率）。
# 2. 生成调仓计划。
# 3. 计算每日持仓权重。
# 4. 应用风控（均线过滤、波动率控制）。
# 5. 计算最终的策略净值曲线。

def run_backtest(price_open_df, price_close_df, config):
    '''
    执行回测的主函数。
    
    参数:
        price_open_df: 开盘价数据
        price_close_df: 收盘价数据
        config: 包含策略参数的配置对象
        
    返回:
        strat_ret: 策略每日收益率序列
        nav: 策略净值曲线
        weights_final: 最终每日持仓权重
        bench_ret: 基准每日收益率
        bench_nav: 基准净值曲线
    '''
    
    # --- 1. 计算基础指标 ---
    print("正在计算基础指标 (收益率、动量)...")
    
    # 确定用于计算收益率的价格
    # 优先使用开盘价，如果没有则使用收盘价。
    # 这里的逻辑主要是为了计算每日涨跌幅。
    price_for_ret = price_open_df if price_open_df is not None else price_close_df
    
    # 补全缺失列（防止开盘价和收盘价列不一致）
    if price_open_df is not None:
        missing_cols = set(price_close_df.columns) - set(price_open_df.columns)
        if missing_cols:
             for c in missing_cols:
                 price_for_ret[c] = price_close_df[c]
    
    # 计算所有资产的每日收益率 (Daily Returns)
    daily_returns = compute_daily_returns(price_for_ret)
    
    # --- 2. 计算动量因子 (Momentum) ---
    print("正在计算动量因子...")
    # 获取多窗口动量权重
    mom_weights = getattr(config, 'MOMENTUM_WEIGHTS', None)
    
    if mom_weights and isinstance(mom_weights, dict):
        # 多窗口加权动量
        momentum_df = pd.DataFrame(0.0, index=price_close_df.index, columns=price_close_df.columns)
        for window, weight in mom_weights.items():
            momentum_df += compute_momentum(price_close_df, window) * weight
        print(f"  使用多窗口加权动量: {mom_weights}")
    else:
        # 使用单一 LOOKBACK 动量
        momentum_df = compute_momentum(price_close_df, config.LOOKBACK)
        print(f"  使用单一窗口动量: {config.LOOKBACK}天")
    
    # --- 3. 生成调仓时间表 ---
    print("正在生成调仓计划...")
    # 确定最大回溯期，确保调仓计划生成正确
    max_lookback = max(mom_weights.keys()) if (mom_weights and isinstance(mom_weights, dict)) else config.LOOKBACK
    schedule = make_rebalance_schedule(price_close_df.index, max_lookback, config.HOLDING)
    
    # --- 4. 选股 (Raw Weights) ---
    print("正在执行选股逻辑 (包含换仓缓冲区与相关性约束)...")
    buffer = getattr(config, 'BUFFER_THRESHOLD', 0.0)
    corr_threshold = getattr(config, 'CORRELATION_THRESHOLD', 1.0)
    # 根据动量排名，生成初步的目标持仓权重
    weights_raw = select_top_k(
        momentum_df, 
        schedule, 
        config.TOP_K, 
        buffer=buffer, 
        returns_df=daily_returns, 
        corr_threshold=corr_threshold
    )
    
    # --- 4. 均线择时 (MA Filter) ---
    print("正在应用均线过滤器...")
    # 剔除那些价格低于均线的资产
    weights_ma = apply_ma_filter(weights_raw, price_close_df, config.MA_WINDOW)
    
    # --- 5. 风险控制 (Risk Control) ---
    print("正在应用风险控制 (波动率目标 & 市场状态)...")
    
    # 为了计算波动率控制，我们需要先模拟一下“未进行风控前”的策略收益
    asset_returns = daily_returns # 资产的每日涨跌幅
    
    # 计算初步策略收益
    # weights_ma.shift(1): 昨天的持仓，决定了今天的收益。
    # 逻辑：T日的收益 = T-1日的持仓 * T日的资产涨跌幅
    pre_strategy_ret = (weights_ma.shift(1) * asset_returns).sum(axis=1)
    
    # [风控 1] 目标波动率 (Target Volatility)
    # 计算策略过去 63 天（约一个季度）的滚动年化波动率
    strat_vol = pre_strategy_ret.rolling(63).std() * np.sqrt(252.0)
    
    # 计算仓位调整系数 (Exposure)
    # 如果当前波动率 > 目标波动率，系数 < 1 (降低仓位)
    # fillna(1.0) 处理开始阶段数据不足的情况
    # clip(upper=1.0) 确保不加杠杆（仓位不超过 100%）
    vol_exposure = (config.TARGET_VOL / strat_vol).fillna(1.0).clip(upper=1.0)
    
    # [风控 2] 市场状态过滤 (Regime Filter)
    # 计算基准（所有资产等权）的走势，用于判断大盘环境
    bench_ret = asset_returns.mean(axis=1)
    bench_nav = (1 + bench_ret).cumprod()
    
    # 如果大盘不好，降低仓位
    regime_exposure = apply_regime_filter(bench_nav, ma_window=200)
    
    # [合并风控] 总仓位系数
    total_exposure = vol_exposure * regime_exposure
    
    # --- 6. 计算最终权重 ---
    # 将初步权重乘以总仓位系数，得到最终实际持仓
    # axis=0 表示按日期对齐相乘
    weights_final = weights_ma.mul(total_exposure, axis=0).fillna(0.0)
    
    # --- 7. 计算最终策略净值 (含交易成本) ---
    print("正在计算最终净值 (扣除交易成本)...")
    
    # 每日资产贡献 (Asset Contributions)
    # 逻辑：T日的贡献 = T-1日的持仓 * T日的资产涨跌幅
    asset_contributions = weights_final.shift(1) * asset_returns
    
    # 原始策略收益 (Gross Return)
    gross_strategy_ret = asset_contributions.sum(axis=1)
    
    # 计算交易成本 (Transaction Costs)
    # 每日持仓变化量 (Delta Weights)
    # diff() 计算今天持仓与昨天持仓的差值
    delta_weights = weights_final.diff().fillna(0.0)
    
    # 买入金额：权重增加的部分
    buy_turnover = delta_weights[delta_weights > 0].sum(axis=1).fillna(0.0)
    
    # 卖出金额：权重减少的部分 (取绝对值)
    sell_turnover = -delta_weights[delta_weights < 0].sum(axis=1).fillna(0.0)
    
    # 总交易成本
    # 如果 config 中没有定义成本参数，默认设为 0
    buy_cost_rate = getattr(config, 'BUY_COST', 0.0)
    sell_cost_rate = getattr(config, 'SELL_COST', 0.0)
    
    total_cost = (buy_turnover * buy_cost_rate) + (sell_turnover * sell_cost_rate)
    
    # 净收益 (Net Return) = 原始收益 - 交易成本
    final_strategy_ret = gross_strategy_ret - total_cost
    
    # 计算净值 (Net Asset Value, NAV)
    # cumprod() 是累乘，计算复利
    nav = (1 + final_strategy_ret).cumprod()
    nav = nav / nav.iloc[0] # 归一化，从 1.0 开始
    
    return final_strategy_ret, nav, weights_final, bench_ret, bench_nav, asset_contributions
