
# 清除代理环境变量，避免 akshare 连接失败
import os
import sys

# 添加项目根目录和本地库目录到 path，以便导入 config 和 akshare
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
lib_dir = os.path.join(project_root, "lib")

if project_root not in sys.path:
    sys.path.append(project_root)
if os.path.exists(lib_dir) and lib_dir not in sys.path:
    sys.path.insert(0, lib_dir)

def clear_proxy():
    """彻底清除代理环境变量，并设置合理的请求头"""
    proxy_vars = [
        'HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy',
        'ALL_PROXY', 'all_proxy', 'NO_PROXY', 'no_proxy'
    ]
    for var in proxy_vars:
        if var in os.environ:
            del os.environ[var]
    
    # 注入全局请求头，伪装成浏览器
    import requests
    # 设置全局 headers 供 requests 使用
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': '*/*',
        'Connection': 'keep-alive'
    }
    
    # 这里我们不能直接修改 akshare 内部的 session，但可以尝试通过环境变量影响一些底层库
    os.environ['PYTHONHTTPSVERIFY'] = '0' # 禁用 SSL 验证 (慎用，但在某些内网环境下有效)

clear_proxy()

import pandas as pd
import akshare as ak
import glob
import re
from datetime import datetime
import time

from config.basic_config import DATA_DIR

# 定义每日数据保存路径
DAILY_DATA_DIR = os.path.join(DATA_DIR, "daily_data")
if not os.path.exists(DAILY_DATA_DIR):
    os.makedirs(DAILY_DATA_DIR)

def get_expected_latest_date():
    """
    计算当前应该具备的最新的交易日期（粗略判断）
    用于决定是否需要调用接口更新数据
    """
    now = datetime.now()
    # 周六/周日
    if now.weekday() == 5: # Sat
        return (now - pd.Timedelta(days=1)).date()
    if now.weekday() == 6: # Sun
        return (now - pd.Timedelta(days=2)).date()
    
    # 周一至周五
    # A 股收盘时间 15:00，接口数据通常在 15:30 后完全同步
    if now.hour < 15 or (now.hour == 15 and now.minute < 35):
        # 还没收盘或刚收盘，期望日期是上一个交易日
        if now.weekday() == 0: # 周一
            return (now - pd.Timedelta(days=3)).date()
        else:
            return (now - pd.Timedelta(days=1)).date()
    else:
        # 已收盘，期望日期是今天
        return now.date()

def check_needs_update(filepath):
    """
    检查文件是否需要更新
    如果文件中的最后日期已经 >= 期望的最新日期，则返回 False
    """
    try:
        # 只读取最后几行以提高速度
        df_old = pd.read_excel(filepath)
        if df_old.empty:
            return True
            
        # 自动识别日期列 (复用 data_loader 的逻辑或简单判断)
        date_cols = [c for c in df_old.columns if '时间' in c or '日期' in c or 'Date' in c]
        if not date_cols:
            return True
            
        last_date = pd.to_datetime(df_old[date_cols[0]]).max().date()
        expected_date = get_expected_latest_date()
        
        if last_date >= expected_date:
            print(f"  ✨ 数据已是最新 ({last_date})，跳过接口调用。")
            return False
        return True
    except Exception as e:
        print(f"  ⚠️ 检查文件日期失败: {e}，将强制更新。")
        return True

def extract_code_from_filename(filename):
    """
    从文件名中提取股票/基金代码
    例如: "K线导出_159915_创业板ETF.xlsx" -> "159915"
    """
    # 尝试匹配常见的 6 位数字代码
    match = re.search(r'(\d{6})', filename)
    if match:
        return match.group(1)
    return None

def save_to_daily_data(code, df):
    """
    将最新的数据维护到 daily_data 文件夹下的文件中。
    如果文件已存在，则读取并合并，避免重复，确保数据不断扩充。
    """
    daily_path = os.path.join(DAILY_DATA_DIR, f"daily_{code}.xlsx")
    
    if df is None or df.empty:
        return
        
    try:
        # 统一日期列名
        date_col = '交易时间'
        if date_col not in df.columns:
            # 尝试寻找日期列
            possible_date_cols = [c for c in df.columns if '时间' in str(c) or '日期' in str(c)]
            if possible_date_cols:
                df = df.rename(columns={possible_date_cols[0]: date_col})
            else:
                return

        # 确保日期格式统一为 date 对象
        df[date_col] = pd.to_datetime(df[date_col]).dt.date
        
        if os.path.exists(daily_path):
            try:
                df_old = pd.read_excel(daily_path)
                if not df_old.empty:
                    # 统一旧数据的日期格式
                    old_date_col = [c for c in df_old.columns if '时间' in str(c) or '日期' in str(c)][0]
                    df_old[old_date_col] = pd.to_datetime(df_old[old_date_col]).dt.date
                    if old_date_col != date_col:
                        df_old = df_old.rename(columns={old_date_col: date_col})
                    
                    # 合并、去重、排序
                    df_combined = pd.concat([df_old, df], ignore_index=True)
                    df_combined = df_combined.drop_duplicates(subset=[date_col], keep='last')
                    df_combined = df_combined.sort_values(date_col)
                    df_combined.to_excel(daily_path, index=False)
                    return
            except Exception as e:
                print(f"  ⚠️ 读取旧 daily_data 失败 ({code}): {e}，将直接覆盖。")
        
        # 如果文件不存在或读取失败，直接保存当前数据
        df.sort_values(date_col).to_excel(daily_path, index=False)
        
    except Exception as e:
        print(f"  ⚠️ 维护 daily_data 失败 ({code}): {e}")

def update_etf_data(code, filepath):
    """
    使用多数据源获取 ETF 历史数据并更新到 Excel 文件
    优先级: 1. 东方财富(EM) 2. 新浪(Sina) 3. 备用股票接口
    """
    print(f"正在更新: {code} -> {os.path.basename(filepath)}")
    
    # 根据代码判断市场前缀 (新浪接口需要)
    prefix = 'sh' if code.startswith(('5', '6')) else 'sz'
    sina_symbol = f"{prefix}{code}"

    methods = [
        # 方法 1: 新浪基金接口 (由于东方财富接口最近不稳定且存在代理干扰，提升新浪优先级)
        ("新浪财经-基金", lambda: ak.fund_etf_hist_sina(symbol=sina_symbol)),
        # 方法 2: 东方财富基金接口
        ("东方财富-基金", lambda: ak.fund_etf_hist_em(symbol=code, adjust="qfq", period="daily")),
        # 方法 3: 东方财富股票接口 (部分 LOF 可能在这里)
        ("东方财富-股票", lambda: ak.stock_zh_a_hist(symbol=code, adjust="qfq", period="daily"))
    ]

    for name, method_func in methods:
        max_retries = 2
        for attempt in range(max_retries):
            try:
                print(f"  尝试使用 {name} 接口... (尝试 {attempt+1}/{max_retries})")
                df = method_func()
                
                if df is not None and not df.empty:
                    # 统一列名
                    # 不同接口列名映射
                    if "新浪" in name:
                        column_mapping = {
                            'date': '交易时间',
                            'open': '开盘价',
                            'high': '最高价',
                            'low': '最低价',
                            'close': '收盘价',
                            'volume': '成交量'
                        }
                        df = df.rename(columns=column_mapping)
                    elif "东方财富" in name:
                        column_mapping = {
                            '日期': '交易时间',
                            '开盘': '开盘价',
                            '最高': '最高价',
                            '最低': '最低价',
                            '收盘': '收盘价',
                            '成交量': '成交量'
                        }
                        df = df.rename(columns=column_mapping)
                    
                    # 确保日期格式统一
                    df['交易时间'] = pd.to_datetime(df['交易时间']).dt.date
                    
                    # 保存主文件
                    df.to_excel(filepath, index=False)
                    
                    # 维护 daily_data (增量更新)
                    save_to_daily_data(code, df)
                    
                    print(f"  ✅ {name} 更新成功! (最新日期: {df['交易时间'].iloc[-1]})")
                    return True
                else:
                    print(f"    {name} 返回空数据")
                    time.sleep(1)
            except Exception as e:
                print(f"    {name} 接口报错: {e}")
                time.sleep(1)
    
    return False

def update_stock_data(code, filepath):
    """
    更新股票数据
    """
    print(f"正在更新: {code} -> {os.path.basename(filepath)}")
    
    methods = [
        ("东方财富-个股", lambda: ak.stock_zh_a_hist(symbol=code, adjust="qfq", period="daily")),
    ]

    for name, method_func in methods:
        max_retries = 2
        for attempt in range(max_retries):
            try:
                print(f"  尝试使用 {name} 接口... (尝试 {attempt+1}/{max_retries})")
                df = method_func()
                
                if df is not None and not df.empty:
                    # 统一列名
                    column_mapping = {
                        '日期': '交易时间',
                        '开盘': '开盘价',
                        '最高': '最高价',
                        '最低': '最低价',
                        '收盘': '收盘价',
                        '成交量': '成交量'
                    }
                    df = df.rename(columns=column_mapping)
                    
                    # 确保日期格式统一
                    df['交易时间'] = pd.to_datetime(df['交易时间']).dt.date
                    
                    # 保存主文件
                    df.to_excel(filepath, index=False)
                    
                    # 维护 daily_data (增量更新)
                    save_to_daily_data(code, df)
                    
                    print(f"  ✅ {name} 更新成功!")
                    return True
                else:
                    time.sleep(1)
            except Exception as e:
                print(f"    {name} 报错: {e}")
                time.sleep(1)
    return False

def main():
    print("开始自动更新策略数据...")
    
    # 查找 dataset 目录下的所有 excel 文件
    files = glob.glob(os.path.join(DATA_DIR, "*.xlsx"))
    
    if not files:
        print(f"在 {DATA_DIR} 下未找到 Excel 数据文件。")
        return 0
        
    print(f"共发现 {len(files)} 个待更新资产。")
    
    success_count = 0
    fail_count = 0
    
    for f in files:
        code = extract_code_from_filename(os.path.basename(f))
        if not code:
            continue
            
        # 在调用接口前检查数据是否已是最新
        if not check_needs_update(f):
            # 即使跳过了更新，也确保 daily_data 目录中有完整备份
            try:
                df_temp = pd.read_excel(f)
                if not df_temp.empty:
                    save_to_daily_data(code, df_temp)
            except Exception as e:
                print(f"  ⚠️ 自动补充 daily_data 失败 ({code}): {e}")
            
            success_count += 1
            continue
            
        # 判断是 ETF 还是股票 (简单判断: 159, 51 开头为 ETF)
        if code.startswith(('159', '51', '56', '58')):
            if update_etf_data(code, f):
                success_count += 1
            else:
                fail_count += 1
        else:
            if update_stock_data(code, f):
                success_count += 1
            else:
                fail_count += 1
        
        # 频率控制，避免被封 IP
        time.sleep(0.5)
        
    print("\n" + "="*30)
    print(f"更新任务结束!")
    print(f"成功: {success_count}")
    print(f"失败: {fail_count}")
    print(f"备份目录: {DAILY_DATA_DIR}")
    print("="*30 + "\n")
    
    if fail_count > 10:
        print("警告: 失败次数过多，可能触发了接口频率限制或网络问题。")
        return 1
    else:
        return 0

if __name__ == "__main__":
    sys.exit(main())
