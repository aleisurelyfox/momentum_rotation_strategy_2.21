
import pandas as pd
import numpy as np

# ==========================================
# 动量策略核心逻辑 (Momentum Strategy Logic)
# ==========================================
# 该模块实现了动量轮动策略的核心算法，包括：
# 1. 选股：根据动量排名选择资产 (select_top_k)。
# 2. 择时：使用均线过滤规避下跌趋势 (apply_ma_filter)。
# 3. 风控：根据波动率目标调整仓位 (apply_vol_target)。
# 4. 宏观风控：根据大盘走势调整仓位 (apply_regime_filter)。

def select_top_k(momentum_df, schedule, top_k):
    '''
    根据动量指标选择排名前 K 的资产。
    
    参数:
        momentum_df: 动量因子矩阵 (行=日期, 列=资产)
        schedule: 调仓时间表 (Boolean Series, True表示该日需要调仓)
        top_k: 需要持有的资产数量
        
    返回:
        weights: 目标持仓权重矩阵 (行=日期, 列=资产)
    '''
    # 初始化权重矩阵，全部设为 0.0
    weights = pd.DataFrame(0.0, index=momentum_df.index, columns=momentum_df.columns)
    
    # 获取所有需要调仓的日期
    rebalance_dates = schedule[schedule].index
    
    for date in rebalance_dates:
        # 如果某个调仓日在数据中不存在（例如节假日），跳过
        if date not in momentum_df.index:
            continue
            
        # 获取当天的所有资产动量值
        row = momentum_df.loc[date]
        
        # 将资产按动量从大到小排序
        sorted_assets = row.sort_values(ascending=False)
        
        # 筛选出动量为正的前 Top K 个资产
        # 逻辑：即使排名前几，如果动量是负的（在跌），我们也不买
        selected = []
        for asset, mom in sorted_assets.items():
            if mom > 0 and not np.isnan(mom):
                selected.append(asset)
            # 选够了 K 个就停止
            if len(selected) >= top_k:
                break
        
        # 分配权重
        # 采用等权重分配：如果有 N 个被选中的资产，每个分配 1/N 的仓位
        if selected:
            w = 1.0 / len(selected)
            for asset in selected:
                weights.loc[date, asset] = w
                
    # --- 权重填充 (Forward Fill) ---
    # 上面的循环只在“调仓日”填入了权重，其他日子的权重还是 0。
    # 实际操作中，如果你在调仓日买入了资产，你会一直持有直到下一个调仓日。
    # 所以我们使用 ffill() 将调仓日的权重“延续”到后续的日子。
    # fillna(0.0) 是为了处理最开始的一段时间（第一次调仓前），仓位为 0。
    weights = weights.replace(0.0, np.nan).ffill().fillna(0.0)
    
    return weights

def apply_ma_filter(weights, prices, ma_window):
    '''
    均线过滤器 (Moving Average Filter)。
    逻辑：如果某资产当前价格低于其 N 日均线，强制平仓（权重置为0）。
    这是一个趋势跟踪的风控手段，防止在下跌趋势中持有资产。
    
    参数:
        weights: 原始权重矩阵
        prices: 价格矩阵
        ma_window: 均线窗口（例如 200日均线）
    '''
    # 计算移动平均线 (Moving Average)
    ma = prices.rolling(ma_window).mean()
    
    # 复制一份权重，以免修改原始数据
    filtered_weights = weights.copy()
    
    # 对齐索引（确保价格和权重的日期一致）
    aligned_prices = prices.reindex(weights.index)
    aligned_ma = ma.reindex(weights.index)
    
    # 遍历每一天，检查持仓是否满足均线条件
    # 这里使用循环虽然慢一点，但逻辑最清晰，且能处理“剔除一个后重新分配权重”的逻辑
    idx = weights.index
    cols = weights.columns
    
    for i in range(len(idx)):
        d = idx[i]
        # 获取当天的原始目标权重
        row_w = weights.iloc[i]
        
        # 找出原本计划持有的资产 (权重 > 0)
        assets_held = row_w[row_w > 0].index.tolist()
        
        if not assets_held:
            continue
            
        # 检查每个持有资产是否在均线之上
        allowed = []
        for asset in assets_held:
            p = aligned_prices.loc[d, asset]
            m = aligned_ma.loc[d, asset]
            # 条件：价格 >= 均线 且 数据有效
            if not np.isnan(p) and not np.isnan(m) and p >= m:
                allowed.append(asset)
        
        # 如果有资产被剔除（allowed 数量变少），需要重新分配权重吗？
        # 原逻辑：如果被剔除，该部分仓位通常变成现金（即权重置0，不重新分配给其他）。
        # 但有些策略会重新分配。此处逻辑：重新分配给剩下的合规资产。
        if len(allowed) != len(assets_held):
            new_row = pd.Series(0.0, index=cols)
            if allowed:
                # 重新计算权重：平分给剩下的资产
                w_new = 1.0 / len(allowed)
                for a in allowed:
                    new_row[a] = w_new
            # 更新当天的权重
            filtered_weights.iloc[i] = new_row
            
    return filtered_weights

def apply_vol_target(weights, returns, target_vol):
    '''
    目标波动率控制 (Volatility Targeting)。
    （此函数在当前回测流程中暂未直接调用，逻辑被集成在 backtest_engine 中）
    逻辑：预测投资组合的波动率，如果预测值高于目标值，降低整体仓位。
    '''
    # 预留函数接口
    pass 

def apply_regime_filter(benchmark_nav, ma_window=200):
    '''
    市场状态过滤器 (Regime Filter)。
    逻辑：判断大盘（Benchmark）的趋势。
    如果大盘跌破 200 日均线，说明处于熊市，策略将大幅降低总仓位（例如只保留 30%）。
    
    参数:
        benchmark_nav: 业绩基准的净值曲线
        ma_window: 判断趋势的均线窗口
        
    返回:
        exposure: 仓位暴露比例序列 (0.0 ~ 1.0)
    '''
    # 计算基准的均线
    ma = benchmark_nav.rolling(ma_window).mean()
    
    # 默认满仓 (1.0)
    exposure = pd.Series(1.0, index=benchmark_nav.index)
    
    # 找出基准跌破均线的日期
    # mask 是一个布尔序列，True 表示跌破均线
    mask = benchmark_nav < ma
    
    # 在这些日期，将仓位限制在 30% (0.3)
    exposure[mask] = 0.3
    
    return exposure
