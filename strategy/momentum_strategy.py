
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

def select_top_k(momentum_df, schedule, top_k, buffer=0.0, returns_df=None, corr_threshold=1.0):
    '''
    根据动量指标选择排名前 K 的资产，支持换仓缓冲区 (Buffer) 机制和相关性约束。
    
    参数:
        momentum_df: 动量因子矩阵 (行=日期, 列=资产)
        schedule: 调仓时间表 (Boolean Series, True表示该日需要调仓)
        top_k: 需要持有的资产数量
        buffer: 换仓缓冲区阈值 (例如 0.01 表示新资产动量需比旧资产高 1% 才换仓)
        returns_df: 资产每日收益率矩阵 (用于计算相关性)
        corr_threshold: 相关性阈值 (0.0 ~ 1.0)，若新选资产与已选资产相关性高于此值，则跳过
        
    返回:
        weights: 目标持仓权重矩阵 (行=日期, 列=资产)
    '''
    # 初始化权重矩阵，全部设为 NaN
    weights = pd.DataFrame(np.nan, index=momentum_df.index, columns=momentum_df.columns)
    
    # 获取所有需要调仓的日期
    rebalance_dates = schedule[schedule].index
    
    # 用于记录上一次调仓选择的资产
    last_selected = []
    
    # 预计算相关性矩阵（如果需要）
    # 为了效率，我们只在调仓日计算相关性
    
    for date in rebalance_dates:
        # 如果某个调仓日在数据中不存在（例如节假日），跳过
        if date not in momentum_df.index:
            continue
            
        # 获取当天的所有资产动量值
        row = momentum_df.loc[date]
        
        # 将资产按动量从大到小排序
        sorted_assets = row.sort_values(ascending=False)
        
        # 筛选出动量为正的所有合格资产
        eligible_assets = sorted_assets[sorted_assets > 0].index.tolist()
        
        if not eligible_assets:
            selected = []
        else:
            # 获取用于计算相关性的历史数据 (过去 60 天)
            if returns_df is not None and corr_threshold < 1.0:
                hist_returns = returns_df.loc[:date].iloc[-60:]
                # 仅保留在备选池中的资产
                hist_returns = hist_returns[eligible_assets]
                # 计算相关性矩阵
                corr_matrix = hist_returns.corr()
            else:
                corr_matrix = None

            def is_highly_correlated(new_asset, current_selected):
                if corr_matrix is None or not current_selected:
                    return False
                for asset in current_selected:
                    if asset in corr_matrix.index and new_asset in corr_matrix.columns:
                        if corr_matrix.loc[new_asset, asset] > corr_threshold:
                            return True
                return False

            # 如果没有上一次持仓，或者缓冲区为 0，直接选前 K 个（考虑相关性）
            if not last_selected or buffer <= 0:
                selected = []
                for asset in eligible_assets:
                    if len(selected) >= top_k:
                        break
                    if not is_highly_correlated(asset, selected):
                        selected.append(asset)
            else:
                # 缓冲区逻辑：
                # 1. 保留仍在合格列表中的旧资产
                # 2. 只有当新资产的动量比旧资产高出 buffer 时，才进行替换
                
                # 当前正在持有的且依然合格的资产
                current_still_eligible = [a for a in last_selected if a in eligible_assets]
                
                # 备选的新资产（不在当前持仓中的合格资产）
                candidates = [a for a in eligible_assets if a not in current_still_eligible]
                
                selected = current_still_eligible.copy()
                
                # 如果当前持有的合格资产少于 K 个，先补齐 (考虑相关性)
                while len(selected) < top_k and candidates:
                    cand = candidates.pop(0)
                    if not is_highly_correlated(cand, selected):
                        selected.append(cand)
                
                # 如果当前持有的合格资产等于 K 个，检查是否需要替换 (考虑相关性)
                if len(selected) == top_k and candidates:
                    selected_sorted = row[selected].sort_values()
                    
                    for i in range(len(selected_sorted)):
                        old_asset = selected_sorted.index[i]
                        old_mom = selected_sorted.iloc[i]
                        
                        if not candidates:
                            break
                        
                        # 找到第一个不高度相关且动量足够强的新资产
                        best_new_asset = None
                        for j in range(len(candidates)):
                            cand = candidates[j]
                            # 核心逻辑：新资产动量 > 旧资产动量 + buffer
                            if row[cand] > (old_mom + buffer):
                                # 检查相关性 (排除掉当前的 old_asset)
                                others = [a for a in selected if a != old_asset]
                                if not is_highly_correlated(cand, others):
                                    best_new_asset = cand
                                    candidates.pop(j)
                                    break
                            else:
                                # 候选者动量不够强
                                break
                                
                        if best_new_asset:
                            selected.remove(old_asset)
                            selected.append(best_new_asset)
                            selected_sorted = row[selected].sort_values()
                        else:
                            # 没找到合适的替换者
                            break

        # 分配权重
        weights.loc[date] = 0.0
        if selected:
            w = 1.0 / len(selected)
            for asset in selected:
                weights.loc[date, asset] = w
        
        # 更新上一次选择的资产
        last_selected = selected
                
    # --- 权重填充 (Forward Fill) ---
    weights = weights.ffill().fillna(0.0)
    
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
