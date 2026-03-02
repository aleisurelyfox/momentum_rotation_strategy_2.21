
import os
import datetime
import pandas as pd
import config.basic_config as basic_conf
import config.strategy_config as strat_conf
from data.data_loader import load_excel_data_from_dir
from backtest.backtest_engine import run_backtest
from utils.performance_metrics import calculate_metrics
from utils.visualization import plot_dashboard
from utils.file_io import save_results

# ==========================================
# 主程序入口 (Main Program)
# ==========================================
# 这是整个策略回测程序的“指挥中心”。
# 它按顺序调用各个模块，完成从数据加载到结果展示的全过程。

def main():
    print("=== 动量轮动策略回测 (Momentum Rotation Strategy Backtest) ===")
    
    # -----------------------------------------------------------
    # 第一步：加载数据 (Load Data)
    # -----------------------------------------------------------
    data_dir = basic_conf.DATA_DIR
    print(f"1. 正在加载数据，路径: {data_dir}")
    
    # 调用 data_loader 模块读取 Excel 数据
    price_open, price_close = load_excel_data_from_dir(data_dir)
    
    # 检查数据是否加载成功
    if price_close is None:
        print("错误: 未加载到任何数据，请检查 data 目录和 Excel 文件。")
        return

    print(f"成功加载 {len(price_close.columns)} 个资产: {price_close.columns.tolist()}")
    
    # -----------------------------------------------------------
    # 数据预处理：时间过滤
    # -----------------------------------------------------------
    # 确保索引是 datetime 格式并排序
    price_close.index = pd.to_datetime(price_close.index)
    price_close = price_close.sort_index()
    if price_open is not None:
        price_open.index = pd.to_datetime(price_open.index)
        price_open = price_open.sort_index()

    # 根据配置的 START_DATE 截取数据
    if hasattr(basic_conf, 'START_DATE'):
        print(f"正在筛选数据，开始日期: {basic_conf.START_DATE}...")
        try:
            # 尝试直接按日期切片
            price_close = price_close.loc[basic_conf.START_DATE:]
            if price_open is not None:
                price_open = price_open.loc[basic_conf.START_DATE:]
        except Exception as e:
            print(f"日期筛选警告: {e}")
            # 如果直接切片失败（例如索引格式问题），改用布尔索引筛选
            price_close = price_close[price_close.index >= pd.to_datetime(basic_conf.START_DATE)]
            if price_open is not None:
                price_open = price_open[price_open.index >= pd.to_datetime(basic_conf.START_DATE)]
    
    # -----------------------------------------------------------
    # 第二步：运行回测 (Run Backtest)
    # -----------------------------------------------------------
    print("\n2. 启动回测引擎...")
    # 核心步骤：传入数据和配置，计算策略收益
    # strat_ret: 策略收益率, nav: 净值, weights: 持仓权重, bench_ret: 基准收益, bench_nav: 基准净值, contributions: 资产贡献
    strat_ret, nav, weights, bench_ret, bench_nav, contributions = run_backtest(price_open, price_close, strat_conf)
    
    # -----------------------------------------------------------
    # 第三步：计算绩效指标 (Calculate Metrics)
    # -----------------------------------------------------------
    print("\n3. 计算绩效指标...")
    metrics = calculate_metrics(strat_ret, bench_ret, strat_conf.RISK_FREE_RATE, daily_weights=weights)
    
    # 在控制台打印核心指标
    print("-" * 30)
    print("年化收益率 (Annual Return): {:.2%}".format(metrics['年化收益率']))
    print("夏普比率 (Sharpe Ratio):   {:.2f}".format(metrics['夏普比率']))
    print("最大回撤 (Max Drawdown):   {:.2%}".format(metrics['最大回撤']))
    print("日胜率 (Win Rate):         {:.2%}".format(metrics['日胜率']))
    print("日盈亏比 (P/L Ratio):      {:.2f}".format(metrics['日盈亏比']))
    print("平均日换手率 (Turnover):   {:.2%}".format(metrics['平均日换手率']))
    print("-" * 30)
    
    # -----------------------------------------------------------
    # 第四步：保存结果与绘图 (Save & Visualize)
    # -----------------------------------------------------------
    # 创建带时间戳的结果文件夹，防止覆盖旧结果
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    result_dir = os.path.join(basic_conf.RESULT_DIR, timestamp)
    print(f"\n4. 保存结果至: {result_dir}")
    
    # 创建目录
    if not os.path.exists(result_dir):
        os.makedirs(result_dir)
        
    # 准备绘图数据：计算回撤曲线
    cum_ret = (1 + strat_ret).cumprod()
    peak = cum_ret.cummax()
    dd = (cum_ret - peak) / peak
    
    # 调用 visualization 模块绘制仪表盘
    print("正在绘制图表...")
    plot_dashboard(
        nav=nav,
        bench_nav=bench_nav,
        drawdown=dd,
        weights=weights,
        metrics=metrics, # 传入计算好的指标
        save_path=os.path.join(result_dir, "dashboard.png")
    )
    
    # 保存数据文件
    print("正在保存数据...")
    # 组合净值数据
    nav_df = pd.DataFrame({
        'Strategy': nav,
        'Benchmark': bench_nav
    })
    
    # 只保存配置模块中的大写变量（即配置参数），过滤掉内置变量
    params = {k: v for k, v in vars(strat_conf).items() if k.isupper()}
    
    # 传入 weights 和 contributions 以保存结果
    save_results(result_dir, metrics, params, weights, nav_df, contributions)
    
    print("\n=== 回测完成 (Backtest Completed) ===")
    print(f"结果已保存至: {result_dir}")

if __name__ == "__main__":
    main()
