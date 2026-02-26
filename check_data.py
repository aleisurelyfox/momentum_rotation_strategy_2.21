import pandas as pd
import glob
import os
from config.basic_config import DATA_DIR

def check_files():
    files = glob.glob(os.path.join(DATA_DIR, "*.xlsx"))
    print(f"找到 {len(files)} 个数据文件")
    
    for f in files:
        try:
            df = pd.read_excel(f)
            if '交易时间' in df.columns:
                # 显式转换并处理错误
                df['交易时间'] = pd.to_datetime(df['交易时间'], errors='coerce')
                df = df.dropna(subset=['交易时间'])
                if not df.empty:
                    latest_date = df['交易时间'].max()
                    print(f"文件: {os.path.basename(f)}, 最新日期: {latest_date}, 行数: {len(df)}")
                else:
                    print(f"文件: {os.path.basename(f)}, 日期列全部无效")
            else:
                print(f"文件: {os.path.basename(f)}, 缺少 '交易时间' 列")
        except Exception as e:
            print(f"读取文件 {f} 失败: {e}")

if __name__ == "__main__":
    check_files()
