
import os
import glob
import re
import pandas as pd
import numpy as np

# ==========================================
# 数据加载模块 (Data Loader)
# ==========================================
# 该模块负责从硬盘读取数据文件（Excel），并将其转换为程序可处理的 DataFrame 格式。
# 主要功能包括：
# 1. 扫描指定目录下的所有 Excel 文件。
# 2. 智能识别文件名中的资产代码。
# 3. 智能识别 Excel 中的日期、开盘价、收盘价列。
# 4. 清洗数据：排序、去重、处理缺失值。

def _detect_column(df, candidates):
    """
    辅助函数：在 DataFrame 的列名中查找匹配的候选列名。
    会忽略列名中的空格，并进行不区分大小写的匹配。
    
    参数:
        df: 数据表
        candidates: 可能的列名列表（例如 ["Close", "收盘价"]）
        
    返回:
        找到的列名，如果没找到则返回 None。
    """
    cols = df.columns.tolist()
    # 预处理列名：转为小写并去掉空格
    processed_cols = {str(c).replace(" ", "").lower(): c for c in cols}
    
    for cand in candidates:
        cand_processed = str(cand).replace(" ", "").lower()
        if cand_processed in processed_cols:
            return processed_cols[cand_processed]
            
    return None

def load_excel_data_from_dir(data_dir: str):
    """
    从指定目录加载所有 Excel 文件，并合并为价格矩阵。
    
    参数:
        data_dir: 包含 .xlsx 文件的文件夹路径
        
    返回:
        price_open_df: 开盘价矩阵 (行=日期, 列=资产代码)
        price_close_df: 收盘价矩阵 (行=日期, 列=资产代码)
    """
    print(f"正在从以下目录加载 Excel 文件: {data_dir}...")
    
    # 检查目录是否存在
    if not os.path.isdir(data_dir):
        print(f"错误: 目录未找到: {data_dir}")
        return None, None

    # 使用 glob 获取所有 .xlsx 文件路径
    files = glob.glob(os.path.join(data_dir, "*.xlsx"))
    if not files:
        print("未找到 .xlsx 文件。")
        return None, None
    
    print(f"找到 {len(files)} 个待加载文件...")

    # 用于存储每个资产的数据序列
    close_dict = {}  # 存储收盘价
    open_dict = {}   # 存储开盘价

    for i, path in enumerate(files):
        # 过滤临时文件
        if os.path.basename(path).startswith("~$"):
            continue
        if (i + 1) % 10 == 0:
            print(f"数据加载进度: {i+1}/{len(files)}...")
        try:
            # --- 1. 从文件名提取资产代码 ---
            # 假设文件名格式如 "K线导出_159915_创业板ETF.xlsx"
            filename = os.path.basename(path)
            
            # 尝试使用正则表达式提取数字代码
            # r"K线导出_(\d+)_" 匹配 "K线导出_" 和 "_" 之间的数字
            m = re.search(r"K线导出_(\d+)_", filename)
            if m:
                code = m.group(1)
            else:
                # 如果匹配失败，尝试查找文件名中的任意一串数字
                m_alt = re.findall(r"\d+", filename)
                if m_alt:
                    code = m_alt[0]
                else:
                    # 实在找不到数字，就用文件名（去掉后缀）作为代码
                    code = filename.replace(".xlsx", "")

            # --- 2. 读取 Excel 文件 ---
            # pd.read_excel 是 pandas 读取 Excel 的标准方法
            df = pd.read_excel(path)

            # --- 3. 智能识别关键列 ---
            # 因为不同的数据源列名可能不同（例如 "日期" vs "Date"），这里进行模糊匹配
            date_col = _detect_column(df, ["Date", "日期", "交易日期", "time", "时间", "交易时间"])
            close_col = _detect_column(df, ["Close", "收盘", "收盘价", "close", "净值"])
            open_col = _detect_column(df, ["Open", "开盘", "开盘价", "open"])

            # 只有当找到了日期和收盘价，数据才有效
            if date_col and close_col:
                # 剔除日期或收盘价为空的行
                df = df.dropna(subset=[date_col, close_col])
                
                # 将日期列转换为标准的 datetime 格式
                df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
                
                # 再次剔除日期转换失败的行
                df = df.dropna(subset=[date_col])
                
                # 按日期排序，并设置为索引（Index）
                # 设置为索引后，我们可以通过日期来快速查找数据
                df = df.sort_values(date_col).set_index(date_col)
                
                # 去除重复的日期（保留第一个出现的）
                df = df[~df.index.duplicated(keep='first')]
                
                # --- 4. 提取数据并存储 ---
                # 将收盘价转为数值类型，如果无法转换（如包含文字），则设为 NaN
                s_close = pd.to_numeric(df[close_col], errors='coerce')
                close_dict[code] = s_close

                # 处理开盘价
                if open_col:
                    s_open = pd.to_numeric(df[open_col], errors='coerce')
                    open_dict[code] = s_open
                else:
                    # 如果没有开盘价，为了程序不报错，暂时用收盘价代替
                    open_dict[code] = s_close 
            else:
                print(f"跳过文件 {filename}: 未找到日期或收盘价列。现有列: {df.columns.tolist()}")
        except Exception as e:
            print(f"加载文件 {path} 时出错: {e}")

    # 如果没有加载到任何有效数据
    if not close_dict:
        return None, None

    # --- 5. 数据对齐与合并 ---
    # 将字典转换为 DataFrame，列名为资产代码，索引为日期自动对齐
    # pandas 会自动处理不同资产日期不一致的情况（缺失处为 NaN）
    price_close_df = pd.DataFrame(close_dict).sort_index()
    price_open_df = pd.DataFrame(open_dict).sort_index()
    
    # --- 6. 缺失值处理 ---
    # 使用前向填充 (Forward Fill) 处理缺失数据
    # 逻辑：如果某天数据缺失（例如停牌），假设价格与前一天持平
    # 这在回测中是常用的处理方式，避免因停牌导致程序崩溃
    price_close_df = price_close_df.ffill()
    price_open_df = price_open_df.ffill()

    return price_open_df, price_close_df
