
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

def plot_dashboard(nav, bench_nav, drawdown, weights, save_path):
    '''
    绘制策略仪表盘，包含净值图、回撤图和持仓分布图。
    
    参数:
        nav: 策略净值序列
        bench_nav: 基准净值序列
        drawdown: 回撤序列
        weights: 持仓权重矩阵
        save_path: 图片保存路径
    '''
    # 创建画布，大小为 16x10 英寸
    fig = plt.figure(figsize=(16, 10))
    
    # 使用 GridSpec 将画布分为 3 行 1 列
    # height_ratios=[2, 1, 1] 表示第一张图高度是后面的两倍
    gs = fig.add_gridspec(3, 1, height_ratios=[2, 1, 1])
    
    # --- 子图 1: 净值曲线 (Net Asset Value) ---
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(nav, label='策略净值', linewidth=1.5)
    if bench_nav is not None:
        ax1.plot(bench_nav, label='基准净值', alpha=0.7, linestyle='--')
    
    ax1.set_title("策略净值表现")
    ax1.set_ylabel("净值 (归一化)")
    ax1.legend(loc="upper left")
    ax1.grid(True, alpha=0.3)
    
    # --- 子图 2: 回撤曲线 (Drawdown) ---
    # sharex=ax1 表示与第一张图共用 X 轴（时间轴），方便对比
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    # fill_between 填充颜色，红色区域表示亏损幅度
    ax2.fill_between(drawdown.index, drawdown.values, 0, color='red', alpha=0.3, label='回撤')
    ax2.set_title("最大回撤")
    ax2.set_ylabel("回撤幅度")
    ax2.grid(True, alpha=0.3)
    
    # --- 子图 3: 持仓分布 (Portfolio Allocation) ---
    ax3 = fig.add_subplot(gs[2], sharex=ax1)
    
    # stackplot 堆叠图，展示不同资产在不同时间的仓位占比
    # weights.T 是转置，因为 stackplot 需要每一行代表一个资产的时间序列
    ax3.stackplot(weights.index, weights.T, labels=weights.columns, alpha=0.6)
    
    ax3.set_title("持仓权重分布")
    ax3.set_ylabel("权重 (0-1)")
    
    # 如果资产数量不多，显示图例；否则图例会挡住图表
    if weights.shape[1] < 10:
        # 将图例放在图表外侧
        ax3.legend(loc='upper left', bbox_to_anchor=(1, 1), fontsize='small')
    
    # 自动调整布局，防止标签重叠
    plt.tight_layout()
    
    # 保存图片
    plt.savefig(save_path)
    # 关闭画布释放内存
    plt.close()
