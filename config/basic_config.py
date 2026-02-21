
import os

# ==========================================
# 基础配置模块 (Basic Configuration)
# ==========================================
# 该文件用于定义项目的基础路径和回测的时间范围。
# 将路径配置分离出来，可以方便在不同电脑或环境下运行代码时进行修改，
# 而不需要深入修改核心代码逻辑。

# 1. 路径配置
# ------------------------------------------
# 获取当前文件的绝对路径，并向上推两级目录，得到项目的根目录。
# 例如：如果当前文件在 C:/Projects/MyStrat/config/basic_config.py
# 那么 BASE_DIR 就是 C:/Projects/MyStrat
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 数据存储目录
# 这里指定了存放行情数据（如Excel文件）的文件夹路径。
# 请确保该路径下包含所需的 .xlsx 数据文件。
DATA_DIR = r"C:\Users\WKY\Documents\trae_projects\strategy backtesting\dataset"

# 结果输出目录
# 回测生成的结果（图表、CSV、日志等）将保存在项目根目录下的 results 文件夹中。
RESULT_DIR = os.path.join(BASE_DIR, "results")

# 2. 回测全局配置
# ------------------------------------------
# 初始资金：模拟账户的起始金额，用于计算收益率和净值。
INITIAL_CAPITAL = 1000000.0

# 回测开始日期：策略开始运行的时间。在此日期之前的数据将被忽略。
START_DATE = "2020-01-01"

# 回测结束日期：策略停止运行的时间。
END_DATE = "2023-12-31"
