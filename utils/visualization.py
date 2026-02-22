
import matplotlib.pyplot as plt
import pandas as pd
import os

# ==========================================
# 可视化模块 (Visualization)
# ==========================================
# 该模块负责将回测结果绘制成图表，直观展示策略表现。

# 设置中文字体，防止图表中中文显示为乱码
# SimHei 是黑体，适用于 Windows
plt.rcParams['font.sans-serif'] = ['SimHei'] 
# 解决负号显示为方块的问题
plt.rcParams['axes.unicode_minus'] = False

def plot_dashboard(nav, bench_nav, drawdown, weights, metrics, save_path):
    '''
    绘制策略仪表盘，包含净值图、回撤图、持仓分布图、换手率图以及核心指标表格。
    
    参数:
        nav: 策略净值序列
        bench_nav: 基准净值序列
        drawdown: 回撤序列
        weights: 持仓权重矩阵
        metrics: 绩效指标字典 (新增)
        save_path: 图片保存路径
    '''
    # 创建画布，大小增加以容纳更多子图
    fig = plt.figure(figsize=(20, 16))
    
    # 使用 GridSpec 将画布分为 4 行 2 列
    # 布局设计：
    # 第一行：净值曲线 (跨两列)
    # 第二行：回撤曲线 (跨两列)
    # 第三行：左边-持仓分布，右边-日收益分布直方图
    # 第四行：左边-每日换手率，右边-指标统计表格
    gs = fig.add_gridspec(4, 2, height_ratios=[2, 1, 1.5, 1.5])
    
    # --- 子图 1: 净值曲线 (Net Asset Value) ---
    ax1 = fig.add_subplot(gs[0, :])
    ax1.plot(nav.index, nav.values, label='策略净值', linewidth=2, color='#1f77b4')
    if bench_nav is not None:
        ax1.plot(bench_nav.index, bench_nav.values, label='基准净值', alpha=0.7, linestyle='--', color='#ff7f0e')
    
    ax1.set_title("策略净值表现 (Net Asset Value)", fontsize=14, fontweight='bold')
    ax1.set_ylabel("净值 (归一化)", fontsize=12)
    ax1.legend(loc="upper left", fontsize=10)
    ax1.grid(True, alpha=0.3, linestyle='--')
    
    # --- 子图 2: 回撤曲线 (Drawdown) ---
    ax2 = fig.add_subplot(gs[1, :], sharex=ax1)
    ax2.fill_between(drawdown.index, drawdown.values, 0, color='#d62728', alpha=0.3, label='回撤')
    ax2.plot(drawdown.index, drawdown.values, color='#d62728', linewidth=1)
    ax2.set_title("最大回撤 (Drawdown)", fontsize=14, fontweight='bold')
    ax2.set_ylabel("回撤幅度", fontsize=12)
    ax2.grid(True, alpha=0.3, linestyle='--')
    
    # --- 子图 3: 持仓分布 (Portfolio Allocation) ---
    ax3 = fig.add_subplot(gs[2, 0], sharex=ax1)
    ax3.stackplot(weights.index, weights.T, labels=weights.columns, alpha=0.6)
    ax3.set_title("持仓权重分布 (Allocation)", fontsize=14, fontweight='bold')
    ax3.set_ylabel("权重 (0-1)", fontsize=12)
    if weights.shape[1] < 15:
        ax3.legend(loc='upper left', fontsize='small', ncol=2)
    
    # --- 子图 4: 日收益分布 (Daily Return Distribution) ---
    ax4 = fig.add_subplot(gs[2, 1])
    # 计算日收益率
    daily_ret = nav.pct_change().dropna()
    ax4.hist(daily_ret, bins=50, color='#2ca02c', alpha=0.7, edgecolor='black')
    ax4.axvline(0, color='black', linestyle='--', linewidth=1)
    ax4.set_title("日收益率分布 (Daily Returns)", fontsize=14, fontweight='bold')
    ax4.set_xlabel("收益率", fontsize=12)
    ax4.set_ylabel("频次", fontsize=12)
    
    # --- 子图 5: 每日换手率 (Daily Turnover) ---
    ax5 = fig.add_subplot(gs[3, 0], sharex=ax1)
    # 计算每日换手率: sum(|w_t - w_{t-1}|)
    turnover = weights.diff().abs().sum(axis=1)
    ax5.bar(turnover.index, turnover.values, color='#9467bd', alpha=0.6, width=2) # width设为2天左右宽度，避免太细看不清
    ax5.set_title("每日换手率 (Daily Turnover)", fontsize=14, fontweight='bold')
    ax5.set_ylabel("换手率", fontsize=12)
    ax5.grid(True, alpha=0.3)

    # --- 子图 6: 核心指标统计表 (Metrics Table) ---
    ax6 = fig.add_subplot(gs[3, 1])
    ax6.axis('off') # 不显示坐标轴
    
    # 准备表格数据
    # 挑选关键指标展示
    display_keys = [
        ('总收益率', '{:.2%}'),
        ('年化收益率', '{:.2%}'),
        ('年化波动率', '{:.2%}'),
        ('夏普比率', '{:.2f}'),
        ('卡尔玛比率', '{:.2f}'),
        ('最大回撤', '{:.2%}'),
        ('日胜率', '{:.2%}'),
        ('日盈亏比', '{:.2f}'),
        ('平均日换手率', '{:.2%}'),
        ('最大连续盈利天数', '{:.0f}'),
        ('最大连续亏损天数', '{:.0f}'),
        ('跑赢基准胜率', '{:.2%}')
    ]
    
    table_data = []
    for key, fmt in display_keys:
        val = metrics.get(key, 0)
        formatted_val = fmt.format(val)
        table_data.append([key, formatted_val])
        
    # 绘制表格
    table = ax6.table(cellText=table_data, 
                      colLabels=['指标名称', '数值'], 
                      loc='center', 
                      cellLoc='center',
                      colWidths=[0.4, 0.4])
    
    table.auto_set_font_size(False)
    table.set_fontsize(11)
    table.scale(1, 1.5) # 调整表格行高
    ax6.set_title("策略核心绩效指标 (Key Metrics)", fontsize=14, fontweight='bold', y=0.95)

    # 自动调整布局
    plt.tight_layout()
    
    # 保存图片
    plt.savefig(save_path)
    # 关闭画布
    plt.close()
