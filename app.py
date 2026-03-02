import streamlit as st
import pandas as pd
import numpy as np
import json
import os
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import sys

# 将项目根目录添加到路径，以便导入策略模块
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)

from backtest.backtest_engine import run_backtest
from data.data_loader import load_excel_data_from_dir
import config.basic_config as basic_conf

# ==========================================
# 策略看板应用 (Strategy Dashboard App)
# ==========================================
# 该文件是基于 Streamlit 框架构建的 Web 应用前端。
# 它的主要职责是：
# 1. 读取 `results/` 目录下的回测结果文件 (JSON, CSV)。
# 2. 提供交互式的可视化界面，展示净值曲线、回撤、持仓分布等。
# 3. 提供详细的数据查询和下载功能。
# 4. 通过侧边栏展示策略的配置参数。
# 
# 运行方式：
# 在终端输入 `streamlit run app.py` 或直接运行 `run_dashboard.bat`。

# ==========================================
# 页面配置 (Page Config)
# ==========================================
st.set_page_config(
    page_title="动量轮动策略看板",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义 CSS 样式
st.markdown("""
<style>
    .metric-card {
        background-color: #f8f9fa;
        padding: 20px;
        border-radius: 12px;
        border: 1px solid #e9ecef;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        text-align: center;
        margin-bottom: 20px;
    }
    .metric-label {
        font-size: 14px;
        color: #6c757d;
        font-weight: 600;
        margin-bottom: 5px;
        text-transform: uppercase;
    }
    .metric-value {
        font-size: 28px;
        color: #212529;
        font-weight: 700;
    }
    .metric-delta {
        font-size: 14px;
        margin-top: 5px;
    }
    .metric-delta.positive { color: #28a745; }
    .metric-delta.negative { color: #dc3545; }
    
    .section-header {
        font-size: 24px;
        font-weight: 600;
        color: #1f2937;
        margin-top: 40px;
        margin-bottom: 20px;
        padding-bottom: 10px;
        border-bottom: 2px solid #f3f4f6;
    }
    
    .chart-container {
        background-color: white;
        padding: 20px;
        border-radius: 12px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        margin-bottom: 20px;
    }
    
    /* 侧边栏样式 */
    [data-testid="stSidebar"] {
        background-color: #f8fafc;
        border-right: 1px solid #e2e8f0;
    }
    
    /* 表格样式 */
    .dataframe {
        font-size: 14px !important;
    }
</style>
""", unsafe_allow_html=True)

# 获取当前脚本所在目录的绝对路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULT_DIR = os.path.join(BASE_DIR, "results")

# ==========================================
# 工具函数 (Helper Functions)
# ==========================================

def get_valid_results():
    """获取所有包含 metrics.json 的有效结果文件夹，按时间倒序排列"""
    if not os.path.exists(RESULT_DIR):
        return []
    
    results = []
    for d in os.listdir(RESULT_DIR):
        full_path = os.path.join(RESULT_DIR, d)
        if os.path.isdir(full_path):
            if os.path.exists(os.path.join(full_path, "metrics.json")):
                results.append(d)
                
    results.sort(reverse=True)
    return results

def load_data(result_path):
    """加载指定结果目录下的所有数据"""
    data = {}
    
    metrics_path = os.path.join(result_path, "metrics.json")
    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf-8") as f:
            data["metrics"] = json.load(f)
            
    params_path = os.path.join(result_path, "params.json")
    if os.path.exists(params_path):
        with open(params_path, "r", encoding="utf-8") as f:
            data["params"] = json.load(f)
            
    nav_path = os.path.join(result_path, "net_value.csv")
    if os.path.exists(nav_path):
        df = pd.read_csv(nav_path, index_col=0, parse_dates=True)
        # 确保列名正确
        if 'Strategy' not in df.columns:
            # 尝试修复列名，如果只有两列，假设第一列是策略，第二列是基准
            if len(df.columns) >= 1:
                df.rename(columns={df.columns[0]: 'Strategy'}, inplace=True)
            if len(df.columns) >= 2:
                df.rename(columns={df.columns[1]: 'Benchmark'}, inplace=True)
        data["nav"] = df
        
    weights_path = os.path.join(result_path, "rebalance_log.csv")
    if os.path.exists(weights_path):
        data["weights"] = pd.read_csv(weights_path, index_col=0, parse_dates=True)
        
    contributions_path = os.path.join(result_path, "contributions.csv")
    if os.path.exists(contributions_path):
        data["contributions"] = pd.read_csv(contributions_path, index_col=0, parse_dates=True)
        
    return data

def calculate_monthly_returns(nav_series):
    """计算月度收益率"""
    monthly_ret = nav_series.resample('M').last().pct_change().dropna()
    monthly_ret.index = monthly_ret.index.to_period('M')
    return monthly_ret

def calculate_annual_returns(nav_series):
    """计算年度收益率"""
    annual_ret = nav_series.resample('Y').last().pct_change().dropna()
    annual_ret.index = annual_ret.index.year
    return annual_ret

def calculate_drawdowns(nav_series):
    """计算回撤详情"""
    cum_max = nav_series.cummax()
    drawdown = (nav_series - cum_max) / cum_max
    return drawdown

def get_top_drawdowns(drawdown_series, n=5):
    """获取前N大回撤详情"""
    # 转换为 Series
    dd = drawdown_series.copy()
    
    # 标记回撤期 (drawdown < 0)
    is_dd = dd < 0
    
    # 寻找回撤结束点 (从回撤状态变为非回撤状态，或者序列结束)
    # 使用 shift 来找到状态变化的边界
    # end_flags: 当前是非回撤，前一个是回撤 -> 回撤结束
    end_flags = (~is_dd) & (is_dd.shift(1).fillna(False))
    
    # 获取所有回撤结束的日期
    end_dates = dd.index[end_flags]
    
    # 如果当前还在回撤中，最后一个日期也是结束点（临时）
    if is_dd.iloc[-1]:
        end_dates = end_dates.append(pd.Index([dd.index[-1]]))
        
    drawdown_periods = []
    
    # 寻找每个结束点对应的开始点
    for end_date in end_dates:
        # 在 end_date 之前的回撤序列
        # 找到最近的一个 0 点（即创新高点）
        # 截取从开始到 end_date 的部分
        subset = dd[:end_date]
        # 找到最后一个值为 0 的位置，那是本次回撤前的峰值
        # 注意：如果 subset 全是 < 0 (除了可能的起点)，说明从一开始就在回撤
        
        # 反向查找最近的一个 0
        # 简单做法：找到 subset 中等于 0 的索引，取最后一个
        zeros = subset[subset == 0].index
        
        if len(zeros) > 0:
            start_date = zeros[-1]
        else:
            start_date = subset.index[0] # 数据开始即回撤
            
        # 在 start_date 到 end_date 之间寻找最大回撤
        period_dd = dd[start_date:end_date]
        max_dd = period_dd.min()
        max_dd_date = period_dd.idxmin()
        
        # 记录
        drawdown_periods.append({
            '开始日期': start_date.date(),
            '最大回撤日期': max_dd_date.date(),
            '结束日期': end_date.date() if not is_dd[end_date] else "未恢复",
            '最大回撤': max_dd,
            '持续天数': (end_date - start_date).days
        })
        
    # 转换为 DataFrame
    if not drawdown_periods:
        return pd.DataFrame()
        
    df_dd = pd.DataFrame(drawdown_periods)
    # 去重（可能因为逻辑重叠），保留最大回撤最深的
    df_dd = df_dd.drop_duplicates(subset=['开始日期', '结束日期'])
    
    # 按回撤深度排序
    df_dd = df_dd.sort_values(by='最大回撤', ascending=True).head(n)
    
    # 格式化
    df_dd['最大回撤'] = df_dd['最大回撤'].apply(lambda x: f"{x:.2%}")
    
    return df_dd.reset_index(drop=True)

# ==========================================
# 绘图函数 (Plotting Functions)
# ==========================================

def plot_monthly_heatmap(monthly_ret):
    """绘制月度收益率热力图"""
    # 转换数据格式：行=年份，列=月份
    df = monthly_ret.to_frame(name='Return')
    df['Year'] = df.index.year
    df['Month'] = df.index.month
    pivot_table = df.pivot(index='Year', columns='Month', values='Return')
    
    # 补全月份
    for m in range(1, 13):
        if m not in pivot_table.columns:
            pivot_table[m] = np.nan
    pivot_table = pivot_table.sort_index(ascending=False).sort_index(axis=1)
    
    # 绘图
    fig = px.imshow(
        pivot_table,
        labels=dict(x="月份", y="年份", color="收益率"),
        x=[f"{m}月" for m in range(1, 13)],
        y=pivot_table.index,
        color_continuous_scale="RdBu_r",
        color_continuous_midpoint=0,
        text_auto=".1%"
    )
    fig.update_layout(height=400 + len(pivot_table)*30)
    return fig

def plot_annual_returns(annual_ret):
    """绘制年度收益率条形图"""
    fig = px.bar(
        x=annual_ret.index,
        y=annual_ret.values,
        labels={'x': '年份', 'y': '收益率'},
        text=[f"{v:.1%}" for v in annual_ret.values]
    )
    fig.update_traces(marker_color=np.where(annual_ret.values >= 0, '#28a745', '#dc3545'))
    fig.update_layout(showlegend=False)
    return fig

# 资产与板块映射字典
ASSET_SECTOR_MAP = {
    "159201": "风格-自由现金流",
    "159691": "红利-港股红利",
    "159819": "科技-人工智能",
    "159915": "宽基-创业板",
    "159919": "宽基-沪深300",
    "159980": "周期-有色金属",
    "510880": "红利-上证红利",
    "511990": "现金-货币ETF",
    "512800": "金融-银行",
    "512880": "金融-证券",
    "563300": "宽基-中证2000",
    "588050": "宽基-科创50",
    "588100": "科技-科创信息"
}

def plot_attribution_analysis(contributions_df):
    """绘制归因分析图表"""
    if contributions_df is None or contributions_df.empty:
        return None, None
    
    # 1. 资产维度贡献
    asset_contrib = contributions_df.sum().sort_values(ascending=False)
    asset_names = [f"{a}({ASSET_SECTOR_MAP.get(a.split('.')[0], '未知')})" for a in asset_contrib.index]
    
    fig_asset = px.bar(
        x=asset_contrib.values,
        y=asset_names,
        orientation='h',
        labels={'x': '累计收益贡献', 'y': '资产'},
        title="💰 资产维度收益贡献",
        color=asset_contrib.values,
        color_continuous_scale="RdBu_r",
        color_continuous_midpoint=0
    )
    fig_asset.update_layout(yaxis={'categoryorder':'total ascending'})
    
    # 2. 板块维度贡献
    # 提取代码部分进行映射
    sector_contrib = contributions_df.copy()
    # 映射列名为板块名
    sector_columns = {}
    for col in sector_contrib.columns:
        code = col.split('.')[0]
        sector = ASSET_SECTOR_MAP.get(code, "其他")
        sector_columns[col] = sector
        
    # 按板块聚合
    sector_contrib = sector_contrib.rename(columns=sector_columns)
    sector_contrib = sector_contrib.groupby(level=0, axis=1).sum()
    sector_total = sector_contrib.sum().sort_values(ascending=False)
    
    fig_sector = px.pie(
        names=sector_total.index,
        values=np.abs(sector_total.values), # 使用绝对值展示占比，但颜色区分正负
        title="📂 板块维度收益分布 (绝对值占比)",
        hole=0.4,
        color=sector_total.index,
        color_discrete_sequence=px.colors.qualitative.Pastel
    )
    
    return fig_asset, fig_sector

class MockConfig:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)

@st.cache_data
def run_monte_carlo_sim(base_params, n_sims=10):
    """
    运行蒙特卡洛模拟：在 LOOKBACK 参数 ±20% 范围内随机抽样，观察策略表现。
    """
    # 加载数据
    data_dir = basic_conf.DATA_DIR
    price_open, price_close = load_excel_data_from_dir(data_dir)
    if price_close is None:
        return None
        
    # 时间对齐
    price_close.index = pd.to_datetime(price_close.index)
    price_close = price_close.sort_index()
    if price_open is not None:
        price_open.index = pd.to_datetime(price_open.index)
        price_open = price_open.sort_index()
        
    # 截取数据
    if hasattr(basic_conf, 'START_DATE'):
        price_close = price_close.loc[basic_conf.START_DATE:]
        if price_open is not None:
            price_open = price_open.loc[basic_conf.START_DATE:]
            
    base_lookback = base_params.get("LOOKBACK", 20)
    results = []
    
    # 进度条
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    # 模拟
    for i in range(n_sims):
        # ±20% 范围内波动
        variation = np.random.uniform(-0.2, 0.2)
        new_lookback = int(base_lookback * (1 + variation))
        
        # 确保最小值为 5
        new_lookback = max(5, new_lookback)
        
        # 构造新参数
        sim_params = base_params.copy()
        sim_params["LOOKBACK"] = new_lookback
        
        # 运行回测
        config_obj = MockConfig(**sim_params)
        strat_ret, nav, _, _, _, _ = run_backtest(price_open, price_close, config_obj)
        
        results.append({
            'lookback': new_lookback,
            'nav': nav,
            'final_nav': nav.iloc[-1]
        })
        
        progress_bar.progress((i + 1) / n_sims)
        status_text.text(f"正在进行第 {i+1}/{n_sims} 次模拟 (LOOKBACK={new_lookback})...")
        
    progress_bar.empty()
    status_text.empty()
    
    return results

def plot_monte_carlo(mc_results, original_nav):
    """绘制蒙特卡洛模拟结果"""
    if not mc_results:
        return None
        
    fig = go.Figure()
    
    # 绘制所有模拟曲线 (灰色细线)
    for i, res in enumerate(mc_results):
        fig.add_trace(go.Scatter(
            x=res['nav'].index,
            y=res['nav'].values,
            mode='lines',
            line=dict(color='lightgrey', width=1),
            opacity=0.5,
            name=f"Sim {i+1} (LB={res['lookback']})",
            showlegend=False
        ))
        
    # 绘制原始净值曲线 (红色粗线)
    fig.add_trace(go.Scatter(
        x=original_nav.index,
        y=original_nav.values,
        mode='lines',
        line=dict(color='#FF4B4B', width=3),
        name="当前策略 (原始参数)"
    ))
    
    # 统计信息
    final_navs = [res['final_nav'] for res in mc_results]
    mean_final = np.mean(final_navs)
    std_final = np.std(final_navs)
    
    fig.update_layout(
        title=f"🎲 蒙特卡洛模拟 (±20% LOOKBACK 鲁棒性测试)<br><sup>平均期末净值: {mean_final:.2f}, 标准差: {std_final:.2f}</sup>",
        xaxis_title="日期",
        yaxis_title="净值",
        hovermode="x",
        height=500
    )
    
    return fig

# ==========================================
# 主程序 (Main App)
# ==========================================

def main():
    # --- 侧边栏 ---
    with st.sidebar:
        st.header("🎛️ 策略控制台")
        
        if st.button("🔄 刷新数据", use_container_width=True):
            st.rerun()

        all_results = get_valid_results()
        if not all_results:
            st.error("未找到回测结果")
            return

        selected_result = st.selectbox("📂 选择回测记录", all_results)
        
        # 导航菜单
        st.markdown("### 📌 快速导航")
        st.markdown("""
        - [核心指标](#kpi)
        - [净值曲线](#equity)
        - [周期收益](#returns)
        - [归因分析](#attribution)
        - [鲁棒性测试](#robustness)
        - [风险分析](#risk)
        - [持仓分析](#portfolio)
        - [数据明细](#data)
        """)
        
        # 加载数据
        result_path = os.path.join(RESULT_DIR, selected_result)
        data = load_data(result_path)
        
        if "params" in data:
            with st.expander("⚙️ 参数配置", expanded=True):
                params = data["params"]
                
                # 参数说明字典
                param_desc = {
                    "LOOKBACK": "动量回溯期 (天): 计算过去多少天的收益率来衡量动量。",
                    "HOLDING": "持仓周期 (天): 每隔多少天进行一次调仓。",
                    "TOP_K": "持仓数量: 每次调仓时选择表现最好的前 K 只资产。",
                    "BUY_COST": "买入费率: 每次买入资产时的交易成本比例 (如 0.0003)。",
                    "SELL_COST": "卖出费率: 每次卖出资产时的交易成本比例 (如 0.0013)。",
                    "MA_WINDOW": "均线择时窗口 (天): 当价格低于该均线时触发防御 (空仓)。",
                    "TARGET_VOL": "目标波动率: 用于控制组合整体风险的目标年化波动率。",
                    "RISK_FREE_RATE": "无风险利率: 计算夏普比率时的基准收益率 (如 0)。"
                }
                
                for key, value in params.items():
                    help_text = param_desc.get(key, "暂无详细说明")
                    # 使用 text_input 模拟带标签的显示框
                    st.text_input(label=key, value=value, help=help_text, disabled=True)

    if "metrics" not in data or "nav" not in data:
        st.error("数据加载不完整")
        return

    metrics = data["metrics"]
    nav_df = data["nav"]
    weights_df = data.get("weights")
    
    # 确保日期索引
    if not pd.api.types.is_datetime64_any_dtype(nav_df.index):
        nav_df.index = pd.to_datetime(nav_df.index)

    # --- 1. 标题区 ---
    st.title("🚀 动量轮动策略全景看板")
    st.markdown(f"**回测区间**: {nav_df.index[0].date()} 至 {nav_df.index[-1].date()} | **记录ID**: `{selected_result}`")
    st.markdown("---")

    # --- 2. 核心指标 (KPIs) ---
    st.markdown("<div id='kpi'></div>", unsafe_allow_html=True)
    kpi_help = """
    ### 作用
    概览策略整体的历史表现。

    ### 指标含义
    - **总收益率**: 累计收益百分比。
    - **年化收益率 (CAGR)**: 复合年均增长率。
    - **夏普比率 (Sharpe)**: 衡量每单位风险带来的超额收益 (通常 >1 为优秀)。
    - **最大回撤**: 历史最大亏损幅度。
    - **卡尔玛比率**: 年化收益率 / 最大回撤 (衡量收益风险比)。
    """
    st.header("📊 核心绩效概览", help=kpi_help)
    st.markdown("---")
    
    kpi_cols = st.columns(4)
    with kpi_cols[0]: 
        st.metric("总收益率", metrics.get("总收益率", "N/A"), 
                  help="策略期末净值相对于期初净值的增长百分比。\n\n公式: (期末净值 - 期初净值) / 期初净值")
    with kpi_cols[1]: 
        st.metric("年化收益率", metrics.get("年化收益率", "N/A"), delta="CAGR",
                  help="策略收益率换算成年化复利增长率 (CAGR)。\n\n公式: (期末净值 / 期初净值) ^ (252 / 交易天数) - 1")
    with kpi_cols[2]: 
        st.metric("夏普比率", f"{metrics.get('夏普比率', 0):.2f}",
                  help="衡量每承担一单位风险所获得的超额收益。\n\n公式: (年化收益率 - 无风险利率) / 年化波动率\n\n含义: 越高越好，通常 >1 为良好，>2 为优秀。")
    with kpi_cols[3]: 
        st.metric("最大回撤", metrics.get("最大回撤", "N/A"), delta_color="inverse",
                  help="历史上任意时刻买入后可能遭受的最大亏损幅度。\n\n公式: Max((历史高点 - 当前点) / 历史高点)\n\n含义: 衡量最坏情况下的风险。")
    
    kpi_cols2 = st.columns(4)
    with kpi_cols2[0]: 
        st.metric("日胜率", metrics.get("日胜率", "N/A"),
                  help="获得正收益的交易日占比。\n\n公式: 正收益天数 / 总交易天数")
    with kpi_cols2[1]: 
        st.metric("盈亏比", f"{metrics.get('日盈亏比', 0):.2f}",
                  help="平均盈利金额与平均亏损金额的比值。\n\n公式: 平均盈利 / |平均亏损|\n\n含义: 衡量策略盈利时的赚幅是否足以覆盖亏损时的赔幅。")
    with kpi_cols2[2]: 
        st.metric("换手率", metrics.get("平均日换手率", "N/A"),
                  help="平均每日持仓变化的比例。\n\n公式: mean(sum(|今日权重 - 昨日权重|)) / 2\n\n含义: 反映交易活跃度，换手率越高交易成本越高。")
    with kpi_cols2[3]: 
        st.metric("卡尔玛比率", f"{metrics.get('卡尔玛比率', 0):.2f}",
                  help="收益与最大回撤的比率。\n\n公式: 年化收益率 / |最大回撤|\n\n含义: 衡量承受每单位最大回撤所获得的年化收益，通常 >1 为佳。")

    # --- 策略描述 (Strategy Description) ---
    st.markdown("<div id='desc'></div>", unsafe_allow_html=True)
    desc_help = """
    ### 作用
    详细阐述策略的运行逻辑、选股标准及风控机制。
    """
    st.header("📖 策略逻辑详解", help=desc_help)
    st.markdown("---")
    
    with st.container():
        st.markdown("""
        本策略是一个 **基于动量效应的多资产轮动策略 (Momentum Rotation)**，辅以多重风险控制机制，旨在捕捉市场上涨趋势并在下跌趋势中进行防御。
        
        #### 1. 核心选股逻辑 (Core Logic)
        *   **动量计算**: 计算每个资产过去 **`LOOKBACK`** 天的收益率作为动量指标。
        *   **优胜劣汰**: 在每个调仓日，选取动量排名最高的 **`TOP_K`** 只资产。
        *   **权重分配**: 对选中的资产进行 **等权重 (Equal Weight)** 分配。
        *   **调仓频率**: 每隔 **`HOLDING`** 个交易日进行一次再平衡。
        
        #### 2. 多重风控机制 (Risk Management)
        策略包含三层风控体系，以降低回撤和波动：
        
        *   **个股趋势过滤 (MA Filter)**: 
            *   若某选中资产的当前价格 **低于** 其 **`MA_WINDOW`** 日均线，则视为处于下跌趋势，**不持有该资产**。
            *   该资产原本的权重将被重新分配给其他符合条件的资产（若无符合条件的资产，则空仓）。
            
        *   **目标波动率控制 (Volatility Targeting)**:
            *   实时监测策略的滚动年化波动率（63日窗口）。
            *   若预测波动率超过 **`TARGET_VOL`**，则按比例 **降低总仓位** (De-leverage)，以控制整体风险暴露。
            
        *   **市场状态过滤 (Regime Filter)**:
            *   通过计算所有备选资产的等权基准指数 (Benchmark Index)。
            *   若基准指数跌破其 **200日均线** (定义为熊市)，则强制将总仓位限制在 **30%** 以下，转为防御模式。
            
        #### 3. 交易成本 (Transaction Costs)
        *   **买入费率**: **`BUY_COST`** (例如万分之三)。
        *   **卖出费率**: **`SELL_COST`** (例如千分之一点三)。
        *   每次调仓时，根据实际产生的成交额扣除相应的交易费用，真实反映策略净值。
        """)

    # --- 3. 净值曲线 ---
    st.markdown("<div id='equity'></div>", unsafe_allow_html=True)
    equity_help = """
    ### 作用
    直观展示策略财富随时间的增长路径。

    ### 图表说明
    - **红线 (Strategy)**: 策略每日净值。
    - **灰线 (Benchmark)**: 基准（所有资产等权持有）净值。
    - **交互**: 可拖动下方滑块缩放时间范围。
    """
    st.header("📈 账户净值走势", help=equity_help)
    st.markdown("---")
    
    with st.container():
        fig_nav = px.line(nav_df, x=nav_df.index, y=nav_df.columns,
                          labels={"value": "净值 (归一化)", "index": "日期", "variable": "资产"},
                          color_discrete_map={"Strategy": "#FF4B4B", "Benchmark": "#808495"})
        fig_nav.update_layout(height=500, hovermode="x unified", 
                              legend=dict(orientation="h", y=1.02, x=0.5, xanchor="center"))
        fig_nav.update_xaxes(rangeslider_visible=True) # 添加时间滑块
        st.plotly_chart(fig_nav, use_container_width=True)

    # --- 4. 周期收益分析 ---
    st.markdown("<div id='returns'></div>", unsafe_allow_html=True)
    ret_help = """
    ### 作用
    从不同时间维度（月度、年度）拆解策略收益，识别季节性特征和长期稳定性。
    """
    st.header("📅 周期收益透视", help=ret_help)
    st.markdown("---")
    
    col_ret1, col_ret2 = st.columns([1, 1])
    
    # 预计算
    if 'Strategy' in nav_df.columns:
        monthly_ret = calculate_monthly_returns(nav_df['Strategy'])
        annual_ret = calculate_annual_returns(nav_df['Strategy'])
        
        with col_ret1:
            heat_help = """
            ### 作用
            展示每个月度的具体盈亏情况。
            
            ### 图例
            - **红色**: 正收益 (颜色越深收益越高)。
            - **蓝色**: 负收益 (颜色越深亏损越大)。
            """
            st.subheader("📆 月度收益热力图", help=heat_help)
            if not monthly_ret.empty:
                fig_heat = plot_monthly_heatmap(monthly_ret)
                st.plotly_chart(fig_heat, use_container_width=True)
            else:
                st.info("数据不足以计算月度收益")
                
        with col_ret2:
            ann_help = """
            ### 作用
            展示每一年的累计收益率，便于对比不同年份的市场适应性。
            """
            st.subheader("📊 年度收益表现", help=ann_help)
            if not annual_ret.empty:
                fig_ann = plot_annual_returns(annual_ret)
                st.plotly_chart(fig_ann, use_container_width=True)
                
                # 统计表格
                st.write("年度数据统计:")
                st.dataframe(annual_ret.to_frame(name='年度收益').style.format("{:.2%}"), use_container_width=True)
            else:
                st.info("数据不足以计算年度收益")

    # --- 5. 归因分析 (Attribution Analysis) ---
    st.markdown("<div id='attribution'></div>", unsafe_allow_html=True)
    attr_help = """
    ### 作用
    分析收益的来源，识别哪些资产或板块是主要的贡献者，哪些是拖累。
    """
    st.header("🎯 收益归因分析", help=attr_help)
    st.markdown("---")
    
    if "contributions" in data:
        fig_asset, fig_sector = plot_attribution_analysis(data["contributions"])
        
        col_attr1, col_attr2 = st.columns([1, 1])
        with col_attr1:
            if fig_asset:
                st.plotly_chart(fig_asset, use_container_width=True)
        with col_attr2:
            if fig_sector:
                st.plotly_chart(fig_sector, use_container_width=True)
    else:
        st.info("该回测记录未包含归因数据，请运行最新代码生成 contributions.csv")

    # --- 6. 鲁棒性测试 (Monte Carlo) ---
    st.markdown("<div id='robustness'></div>", unsafe_allow_html=True)
    mc_help = """
    ### 作用
    测试策略对参数变化的敏感度。如果参数发生微小变化（如 ±20%），策略表现依然稳定，说明策略具有较强的鲁棒性，而非“参数陷阱”。
    """
    st.header("🎲 鲁棒性测试 (蒙特卡洛)", help=mc_help)
    st.markdown("---")
    
    with st.expander("点击展开蒙特卡洛模拟"):
        st.write("我们将随机调整 `LOOKBACK` 参数 (±20%) 并运行多次回测，观察收益分布。")
        n_sims = st.slider("模拟次数", 5, 30, 10)
        
        if st.button("🚀 开始模拟分析"):
            if "params" in data:
                mc_results = run_monte_carlo_sim(data["params"], n_sims=n_sims)
                if mc_results:
                    fig_mc = plot_monte_carlo(mc_results, nav_df['Strategy'])
                    st.plotly_chart(fig_mc, use_container_width=True)
                else:
                    st.error("模拟运行失败，请检查数据路径。")
            else:
                st.warning("未找到策略参数，无法运行模拟。")

    # --- 7. 风险分析 ---
    st.markdown("<div id='risk'></div>", unsafe_allow_html=True)
    risk_help = """
    ### 作用
    深入评估策略面临的下行风险和收益分布的稳定性。

    ### 涉及参数
    - **LOOKBACK (动量回溯)**: 影响动量计算的灵敏度。
    - **MA_WINDOW (均线择时)**: 决定何时进行防御（空仓）。
    - **TARGET_VOL (目标波动率)**: 控制仓位的激进程度。
    """
    st.header("🛡️ 风险深度分析", help=risk_help)
    st.markdown("---")
    
    col_risk1, col_risk2 = st.columns([2, 1])
    
    with col_risk1:
        dd_help = """
        ### 作用
        展示策略净值从历史最高点回落的幅度。

        ### 计算公式
        $$ Drawdown_t = \\frac{NAV_t - max(NAV_{0...t})}{max(NAV_{0...t})} $$

        ### 含义
        - **0%**: 创新高。
        - **下潜越深**: 亏损越严重。
        - **阴影面积**: 代表“水下”痛苦期的时间和深度。
        """
        st.subheader("🌊 动态回撤 (Underwater Plot)", help=dd_help)
        if 'Strategy' in nav_df.columns:
            drawdown = calculate_drawdowns(nav_df['Strategy'])
            fig_dd = px.area(x=drawdown.index, y=drawdown.values, labels={"y": "回撤幅度", "x": "日期"})
            fig_dd.update_traces(line_color="#dc3545", fillcolor="rgba(220, 53, 69, 0.2)")
            fig_dd.update_layout(height=350, margin=dict(l=0, r=0, t=30, b=0))
            st.plotly_chart(fig_dd, use_container_width=True)
            
            # 显示最大回撤详情表
            st.markdown("##### 📉 历史最大回撤 Top 5")
            top_dd = get_top_drawdowns(drawdown)
            if not top_dd.empty:
                st.dataframe(top_dd, use_container_width=True, hide_index=True)
            else:
                st.info("暂无显著回撤记录")
            
    with col_risk2:
        dist_help = """
        ### 作用
        统计日收益率的分布情况，识别“肥尾”风险。

        ### 统计量含义
        - **偏度 (Skewness)**: 
            - $>0$: 右偏，正收益极端值多。
            - $<0$: 左偏，负收益极端值多（暴跌风险）。
        - **峰度 (Kurtosis)**: 
            - 高峰度 (>3): 极端行情（暴涨暴跌）概率高。
        """
        st.subheader("🔔 收益分布特征", help=dist_help)
        if 'Strategy' in nav_df.columns:
            daily_ret = nav_df['Strategy'].pct_change().dropna()
            fig_hist = px.histogram(daily_ret, nbins=60, labels={"value": "日收益率"}, marginal="box")
            fig_hist.update_layout(height=350, showlegend=False)
            st.plotly_chart(fig_hist, use_container_width=True)
            
            # 统计描述
            st.caption(f"偏度 (Skew): {daily_ret.skew():.2f} | 峰度 (Kurt): {daily_ret.kurt():.2f}")

    # 滚动指标
    vol_help = """
    ### 作用
    展示策略风险（波动率）随时间的变化情况。

    ### 计算方法
    $$ \sigma_{annual} = \sigma_{daily} \\times \sqrt{252} $$
    基于 20 个交易日的滚动窗口计算。
    """
    st.subheader("📈 滚动波动率 (20日)", help=vol_help)
    if 'Strategy' in nav_df.columns:
        rolling_vol = nav_df['Strategy'].pct_change().rolling(20).std() * np.sqrt(252)
        fig_vol = px.line(x=rolling_vol.index, y=rolling_vol.values, labels={"y": "年化波动率", "x": "日期"})
        fig_vol.update_traces(line_color="#17a2b8")
        fig_vol.update_layout(height=300)
        st.plotly_chart(fig_vol, use_container_width=True)

    # --- 6. 持仓与交易 ---
    st.markdown("<div id='portfolio'></div>", unsafe_allow_html=True)
    port_help = """
    ### 作用
    追踪策略在不同时间的持仓构成及换手情况。

    ### 涉及参数
    - **TOP_K (持仓数量)**: 决定持仓的分散程度（当前为 3）。
    - **HOLDING (持仓周期)**: 决定调仓的频率（当前为 10 天）。
    """
    st.header("🍰 持仓与交易监控", help=port_help)
    st.markdown("---")
    
    if weights_df is not None:
        weights_help = """
        ### 作用
        展示每日的持仓权重分布。
        
        ### 图例
        - **堆叠区域**: 各资产权重之和代表总仓位。
        - **未填满部分**: 代表现金或空仓。
        """
        st.subheader("每日持仓分布 (Stacked Area)", help=weights_help)
        fig_weights = px.area(weights_df, x=weights_df.index, y=weights_df.columns,
                              labels={"value": "权重", "index": "日期", "variable": "资产"})
        fig_weights.update_layout(height=400, hovermode="x unified", legend=dict(orientation="h", y=-0.1))
        st.plotly_chart(fig_weights, use_container_width=True)
        
        col_trade1, col_trade2 = st.columns(2)
        with col_trade1:
            to_help = """
            ### 作用
            衡量策略调仓的频繁程度。
            
            ### 含义
            - **高换手**: 交易活跃，冲击成本和手续费较高。
            - **低换手**: 持仓稳定，适合长期趋势。
            """
            st.subheader("🔄 每日换手率", help=to_help)
            turnover = weights_df.diff().abs().sum(axis=1) / 2
            fig_to = px.bar(x=turnover.index, y=turnover.values, labels={"y": "换手率"})
            fig_to.update_traces(marker_color='#fd7e14')
            st.plotly_chart(fig_to, use_container_width=True)
            
        with col_trade2:
            alloc_help = """
            ### 作用
            统计回测期间各资产的平均持仓权重，反映策略对不同资产的偏好。
            """
            st.subheader("📊 资产平均持仓占比", help=alloc_help)
            avg_weights = weights_df.mean().sort_values(ascending=True)
            fig_pie = px.bar(x=avg_weights.values, y=avg_weights.index, orientation='h', labels={"x": "平均权重", "y": "资产"})
            st.plotly_chart(fig_pie, use_container_width=True)

    # --- 7. 数据明细 ---
    st.markdown("<div id='data'></div>", unsafe_allow_html=True)
    data_help = """
    ### 作用
    查看和验证策略运行的详细底层数据。
    """
    st.header("📋 原始数据查询", help=data_help)
    st.markdown("---")
    
    with st.expander("查看详细指标列表", expanded=True):
        # 将 metrics 字典转换为 DataFrame，并添加说明列
        metrics_data = []
        
        # 指标说明字典
        metric_desc = {
            "总收益率": "期末净值 / 期初净值 - 1",
            "年化收益率": "(1 + 总收益率)^(252/交易天数) - 1",
            "年化波动率": "日收益率标准差 * sqrt(252)",
            "夏普比率": "(年化收益率 - 无风险利率) / 年化波动率",
            "最大回撤": "max((历史高点 - 当前点) / 历史高点)",
            "日胜率": "正收益天数 / 总交易天数",
            "日盈亏比": "平均盈利金额 / |平均亏损金额|",
            "平均日收益": "日收益率的平均值",
            "卡尔玛比率": "年化收益率 / |最大回撤|",
            "单日最大涨幅": "历史上最大的单日正收益",
            "单日最大跌幅": "历史上最大的单日负收益",
            "最大连续盈利天数": "连续获得正收益的最长天数",
            "最大连续亏损天数": "连续获得负收益的最长天数",
            "平均日换手率": "mean(sum(|今日权重 - 昨日权重|)) / 2",
            "阿尔法(Alpha)": "策略年化收益 - Beta * 基准年化收益\n(衡量剔除市场风险后的超额能力)",
            "贝塔(Beta)": "Cov(策略收益, 基准收益) / Var(基准收益)\n(衡量相对于基准的波动敏感度)",
            "跑赢基准胜率": "策略日收益 > 基准日收益的天数占比"
        }
        
        for k, v in metrics.items():
            # 格式化数值
            if isinstance(v, (int, float)):
                if "天数" in k:
                    val_str = f"{v}"
                elif abs(v) > 100: # 可能是金额或其他大数值
                    val_str = f"{v:.2f}"
                elif abs(v) < 0.0001 and v != 0:
                    val_str = f"{v:.6f}"
                else:
                    # 尝试判断是否应该用百分比
                    # 简单规则：除了夏普、盈亏比、Beta、卡尔玛等，其他大多是百分比
                    if k in ["夏普比率", "日盈亏比", "贝塔(Beta)", "卡尔玛比率", "最大连续盈利天数", "最大连续亏损天数"]:
                        val_str = f"{v:.4f}"
                    else:
                        val_str = f"{v:.2%}"
            else:
                val_str = str(v)
                
            metrics_data.append({
                "指标": k,
                "值": val_str,
                "说明": metric_desc.get(k, "暂无详细说明")
            })
            
        df_metrics = pd.DataFrame(metrics_data)
        
        # 使用 dataframe 展示，并配置列宽
        st.dataframe(
            df_metrics,
            column_config={
                "指标": st.column_config.TextColumn("指标", help="指标名称", width="medium"),
                "值": st.column_config.TextColumn("数值", help="计算结果", width="small"),
                "说明": st.column_config.TextColumn("含义与公式", help="指标的详细定义及计算方式", width="large"),
            },
            hide_index=True,
            use_container_width=True
        )

    with st.expander("查看调仓记录 (Rebalance Log)", expanded=False):
        if weights_df is not None:
            # 仅仅展示调仓日的数据（过滤掉非调仓日的记录，通常非调仓日权重不变或仅微调）
            # 这里简单处理：展示所有日期的权重，或者只展示有变化的
            # 为了用户方便，我们展示完整的 weights_df，但提供下载
            
            st.dataframe(weights_df.style.format("{:.4f}"), use_container_width=True)
            
            # 下载按钮
            csv = weights_df.to_csv().encode('utf-8')
            st.download_button(
                label="📥 下载调仓记录 (CSV)",
                data=csv,
                file_name=f'rebalance_log_{selected_result}.csv',
                mime='text/csv',
            )
        else:
            st.info("暂无调仓记录")

    with st.expander("查看每日净值数据", expanded=False):
        st.dataframe(nav_df, use_container_width=True)

if __name__ == "__main__":
    main()