import pandas as pd
import glob
import os

data_dir = r"C:\Users\WKY\Documents\trae_projects\strategy backtesting\dataset"
files = glob.glob(os.path.join(data_dir, "*.xlsx"))

if files:
    for f in files[:3]:
        try:
            df = pd.read_excel(f)
            print(f"File: {os.path.basename(f)}")
            print(f"Columns: {df.columns.tolist()}")
            # 尝试查找日期列
            date_col = None
            for col in df.columns:
                if '时间' in str(col) or '日期' in str(col) or 'Date' in str(col):
                    date_col = col
                    break
            if date_col:
                # 过滤掉 NaT
                valid_dates = df[date_col].dropna()
                if not valid_dates.empty:
                    print(f"Latest valid date: {valid_dates.iloc[-1]}")
                else:
                    print("No valid dates found.")
            else:
                print("No date column found.")
        except Exception as e:
            print(f"Error reading {f}: {e}")
else:
    print("No files found.")
