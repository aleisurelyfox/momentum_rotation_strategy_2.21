
# 项目代码结构与逻辑索引 (Project Structure & Logic Index)

本文档旨在为整个动量轮动策略回测项目提供详尽的代码结构说明和逻辑索引，帮助开发者快速理解各个模块的功能及其相互关系。

## 1. 项目概览 (Overview)

本项目实现了一个基于动量效应的多资产轮动策略回测系统。
**核心逻辑**：
1.  **数据加载**：读取本地 CSV 格式的历史行情数据（开盘价、收盘价等）。
2.  **策略执行**：根据配置参数（回溯期、持仓数、调仓周期等）计算动量，选择表现最好的资产。
3.  **风险控制**：应用均线过滤（MA Filter）、波动率目标控制（Target Volatility）和市场状态过滤（Regime Filter）。
4.  **回测引擎**：模拟交易过程，计算每日持仓、扣除交易成本，并生成净值曲线。
5.  **结果展示**：计算关键绩效指标（KPI），生成可视化图表，并通过 Streamlit Dashboard 进行交互式展示。

## 2. 目录结构说明 (Directory Structure)

```text
momentum_rotation_strategy_2.21/
├── main.py                     # [入口] 主程序入口，负责串联整个回测流程
├── app.py                      # [入口] Streamlit Dashboard 前端展示应用
├── run_dashboard.bat           # [脚本] 启动 Dashboard 的快捷脚本
├── requirements.txt            # [配置] 项目依赖库列表
├── README.md                   # [文档] 项目说明文档
│
├── config/                     # [配置模块]
│   ├── basic_config.py         #   - 基础配置：文件路径、回测时间段等
│   └── strategy_config.py      #   - 策略配置：动量参数、风控参数、交易成本等
│
├── data/                       # [数据模块]
│   ├── data_loader.py          #   - 数据加载：读取 Excel 文件，处理日期索引
│   ├── data_processor.py       #   - 数据处理：数据清洗、对齐、重采样
│   └── data_updater.py         #   - 数据更新：自动从接口 (AkShare) 获取最新行情并更新 Excel
│
├── strategy/                   # [策略模块]
│   ├── momentum_strategy.py    #   - 核心策略：动量计算、选股逻辑 (Top K)、风控逻辑
│   └── rebalance.py            #   - 调仓逻辑：生成调仓时间表
│
├── backtest/                   # [回测模块]
│   └── backtest_engine.py      #   - 回测引擎：执行回测循环，计算收益、成本、净值
│
├── utils/                      # [工具模块]
│   ├── file_io.py              #   - 文件 I/O：结果保存、日志记录
│   ├── performance_metrics.py  #   - 绩效指标：计算年化收益、夏普、回撤等
│   ├── visualization.py        #   - 可视化：绘制静态图表 (matplotlib/seaborn)
│   └── strategy_notifier.py    #   - 智能提醒：计算当前持仓、下次调仓日并发送桌面通知
│
├── update_data.bat             # [脚本] 一键更新数据并发送策略状态提醒
├── check_strategy.bat          # [脚本] 一键检查当前策略状态并发送桌面通知
├── silent_check.vbs            # [脚本] 静默运行提醒脚本（无黑框，适合开机自启）
└── requirements.txt            # [配置] 项目依赖库列表 (新增 akshare, win10toast)
```

## 3. 自动化与智能提醒功能 (Automation & Notification)

为了提升实盘指导意义，项目集成了自动化数据更新与桌面智能提醒功能：

### 3.1 自动数据更新 (`data/data_updater.py`)
*   **功能**：通过 `AkShare` 接口自动获取 A 股 ETF 和股票的最新日线行情。
*   **逻辑**：脚本会自动扫描 `dataset/` 目录下的所有 Excel 文件，提取文件名中的 6 位代码，并更新对应的历史数据，无需人工干预。

### 3.2 策略智能提醒 (`utils/strategy_notifier.py`)
*   **功能**：基于最新数据实时计算策略状态，并通过 Windows 桌面气泡进行通知。
*   **提示内容**：
    *   **非调仓日**：提示当前持有的资产列表、下次预计调仓日期以及数据截至时间。
    *   **调仓日**：对比前一日持仓，精准提示“买入”、“卖出”、“加仓”、“减仓”的具体指令。

### 3.3 使用说明 (Usage)
*   **一键更新与提醒**：双击运行 `update_data.bat`。它会先更新所有数据，随后弹出最新的策略操作建议。
*   **仅检查状态**：双击运行 `check_strategy.bat`。
*   **开机自启动设置**：
    1.  按下 `Win + R`，输入 `shell:startup`。
    2.  将 `silent_check.vbs` 的**快捷方式**放入该文件夹。
    3.  **效果**：每天开机后，系统会自动在后台完成计算并在右下角弹出最新的策略提醒。

## 4. 核心模块逻辑详解 (Core Logic)

### 3.1 配置模块 (`config/`)
*   **`basic_config.py`**: 定义了数据的输入路径 (`DATA_PATH`) 和回测结果的保存路径 (`RESULTS_PATH`)。它还设定了回测的起止时间 (`START_DATE`, `END_DATE`)。
*   **`strategy_config.py`**: 定义了策略的核心参数，如：
    *   `LOOKBACK`: 动量计算的回溯窗口（如 20 天）。
    *   `MOMENTUM_WEIGHTS`: **[优化]** 多窗口加权动量权重（如 `{20: 0.4, 60: 0.6}`），兼顾短中长期趋势。
    *   `HOLDING`: 持仓周期（如 10 天调仓一次）。
    *   `TOP_K`: 每次持有的资产数量（如 3 只）。
    *   `BUFFER_THRESHOLD`: **[优化]** 换仓缓冲区阈值（如 `0.01` 即 1%），减少微小波动导致的过度换手。
    *   `TARGET_VOL`: 目标波动率（如 0.10 即 10%）。
    *   `BUY_COST` / `SELL_COST`: 交易费率。

### 3.2 数据模块 (`data/`)
*   **`data_loader.py`**: 负责从指定目录读取 CSV 文件。它会自动识别日期列并将其设置为索引，确保数据按时间序列排列。
*   **`data_processor.py`**: 对加载的数据进行清洗。包括去除无效列、处理缺失值（填充或删除）、确保所有资产的数据在时间轴上对齐。

### 3.3 策略模块 (`strategy/`)
这是项目的核心大脑。
*   **`momentum_strategy.py`**:
    *   `select_top_k()`: 根据动量指标排名，选出前 `TOP_K` 只资产。**支持缓冲区机制**：仅当新资产动量显著高于旧资产时才换仓。
    *   `apply_ma_filter()`: 检查资产价格是否高于其 `MA_WINDOW` 日均线，若低于均线则不持有（个股风控）。
    *   `apply_vol_target()`: 根据历史波动率调整总仓位，确保组合风险可控。
    *   `apply_regime_filter()`: 根据基准指数（Benchmark）的走势判断市场状态，若处于熊市则降低仓位。
*   **`rebalance.py`**:
    *   `make_rebalance_schedule()`: 根据交易日历和 `HOLDING` 参数，生成一个布尔序列，标记哪些日期是调仓日。

### 3.4 回测模块 (`backtest/`)
*   **`backtest_engine.py`**:
    *   `run_backtest()`: 这是回测的主函数。它按顺序调用上述模块：
        1.  计算动量因子。
        2.  生成调仓计划。
        3.  执行选股 (`select_top_k`)。
        4.  应用风控 (`ma_filter`, `vol_target`, `regime_filter`)。
        5.  **核心计算**: 根据最终持仓权重，计算每日策略收益。
        6.  **成本扣除**: 计算每日换手率，扣除买入和卖出成本。
        7.  计算最终净值曲线 (`NAV`)。

### 3.5 工具模块 (`utils/`)
*   **`performance_metrics.py`**: 包含计算各种金融指标的函数，如 `calculate_cagr` (年化收益), `calculate_sharpe` (夏普比率), `calculate_max_drawdown` (最大回撤)。
*   **`file_io.py`**: 负责将回测结果（参数、指标、日志）保存到 JSON 和 CSV 文件中，以便后续分析。

### 3.6 前端展示 (`app.py`)
*   这是一个基于 Streamlit 的 Web 应用。
*   它读取 `results/` 目录下的回测结果。
*   提供交互式图表（Plotly），展示净值走势、回撤曲线、月度收益热力图等。
*   包含“原始数据查询”功能，支持查看和下载详细的调仓记录。

## 5. 数据流向 (Data Flow)

1.  **Raw CSVs** -> `data_loader` -> **DataFrames** (Open/Close Prices)
2.  **DataFrames** + **Config** -> `backtest_engine` (计算多窗口加权动量) -> **Weighted Momentum**
3.  **Weighted Momentum** + **Buffer Logic** -> `momentum_strategy` -> **Target Weights** (目标持仓权重)
4.  **Target Weights** + **Prices** -> `backtest_engine` -> **Daily Returns & NAV** (净值)
5.  **NAV** -> `performance_metrics` -> **KPIs** (各项指标)
6.  **Saved Files** -> `app.py` -> **User Interface** (前端展示)

---
*文档生成时间: 2026-02-21*
