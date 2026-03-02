
import os
import sys

# 添加项目根目录和本地库目录到 path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
lib_dir = os.path.join(project_root, "lib")

# 确保项目根目录在 path 中，以便导入 config, data 等
if project_root not in sys.path:
    sys.path.append(project_root)

# 确保本地库目录在 path 中，且优先级最高
if os.path.exists(lib_dir):
    # win10toast 依赖 pywin32，需要添加 win32 和 win32/lib 目录
    win32_dir = os.path.join(lib_dir, "win32")
    win32_lib_dir = os.path.join(win32_dir, "lib")
    pywin32_system32 = os.path.join(lib_dir, "pywin32_system32")
    
    for d in [lib_dir, win32_dir, win32_lib_dir]:
        if os.path.exists(d) and d not in sys.path:
            sys.path.insert(0, d)
            
    # 处理 DLL 依赖 (针对 pywin32_system32)
    if os.path.exists(pywin32_system32):
        os.environ['PATH'] = pywin32_system32 + os.pathsep + os.environ.get('PATH', '')
        if hasattr(os, 'add_dll_directory'):
            try:
                os.add_dll_directory(pywin32_system32)
            except Exception:
                pass

import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
# from win10toast import ToastNotifier  # 移至内部延迟加载，防止卡死

from config.basic_config import DATA_DIR, RESULT_DIR
from data.data_loader import load_excel_data_from_dir
from strategy.rebalance import make_rebalance_schedule
from strategy.momentum_strategy import select_top_k, apply_ma_filter
from backtest.backtest_engine import compute_momentum
import glob

def get_asset_name_mapping():
    """
    从 DATA_DIR 中的文件名提取代码到名称的映射
    例如: "K线导出_159915_创业板ETF.xlsx" -> {"159915": "创业板ETF"}
    """
    mapping = {}
    files = glob.glob(os.path.join(DATA_DIR, "*.xlsx"))
    for f in files:
        filename = os.path.basename(f)
        import re
        # 尝试匹配模式: 任意字符_6位代码_名称.xlsx
        match = re.search(r'_(\d{6})_(.*)\.xlsx', filename)
        if match:
            code = match.group(1)
            name = match.group(2).replace("日线数据_", "")
            mapping[code] = name
    return mapping

class StrategyNotifier:
    def __init__(self):
        # 延迟初始化 toaster，避免在某些环境下卡死
        self._toaster = None
        # 动态获取配置
        from config import strategy_config as cfg
        self.cfg = cfg

    @property
    def toaster(self):
        if self._toaster is None:
            try:
                from win10toast import ToastNotifier
                self._toaster = ToastNotifier()
            except Exception as e:
                print(f"Warning: Failed to initialize ToastNotifier: {e}")
                # 定义一个空的 show_toast 避免后续调用报错
                class MockToaster:
                    def show_toast(self, *args, **kwargs):
                        print(f"Mock Notification: {args}")
                self._toaster = MockToaster()
        return self._toaster

    def get_latest_state(self):
        """
        计算当前的策略状态：持仓、调仓日等
        """
        # 1. 加载最新数据
        price_open_df, price_close_df = load_excel_data_from_dir(DATA_DIR)
        if price_close_df is None:
            print(f"ERROR: No data loaded from {DATA_DIR}", flush=True)
            return None
        print(f"SUCCESS: Loaded data for {len(price_close_df.columns)} assets.", flush=True)

        # 2. 计算动量
        momentum_df = compute_momentum(price_close_df, self.cfg.LOOKBACK)
        
        # 3. 生成调仓计划
        schedule = make_rebalance_schedule(price_close_df.index, self.cfg.LOOKBACK, self.cfg.HOLDING)
        
        # 4. 计算所有日期的目标权重
        weights_raw = select_top_k(momentum_df, schedule, self.cfg.TOP_K)
        weights_final = apply_ma_filter(weights_raw, price_close_df, self.cfg.MA_WINDOW)
        
        if weights_final.empty:
            return None
            
        # 5. 获取最新状态
        last_date = weights_final.index[-1]
        
        # 检查是否是 NaT
        if pd.isna(last_date):
            # 尝试寻找最后一个非空日期
            valid_index = weights_final.index[~pd.isna(weights_final.index)]
            if len(valid_index) == 0:
                return None
            last_date = valid_index[-1]
            current_weights = weights_final.loc[last_date]
        else:
            current_weights = weights_final.iloc[-1]
            
        current_holdings = current_weights[current_weights > 0].index.tolist()

        # 获取名称映射
        name_mapping = get_asset_name_mapping()
        holdings_with_names = []
        for code in current_holdings:
            name = name_mapping.get(code, "未知资产")
            holdings_with_names.append(f"{code} ({name})")
        
        # 6. 找出调仓日
        rebalance_dates = schedule[schedule].index
        # 修正逻辑：找出晚于当前数据的调仓日
        future_rebalance = rebalance_dates[rebalance_dates > last_date]
        
        # 如果数据中没有未来的调仓日，根据规则预测下一个
        if len(future_rebalance) == 0:
            # 获取最后一个已知的调仓日
            last_rebalance = rebalance_dates[-1]
            
            # 找到最后一个调仓日在全量交易日中的位置
            all_dates = price_close_df.index
            try:
                last_rebal_idx = all_dates.get_loc(last_rebalance)
                # 预计下一个调仓日的索引位置
                next_rebal_idx = last_rebal_idx + self.cfg.HOLDING
                
                if next_rebal_idx < len(all_dates):
                    # 如果索引还在范围内（说明是在回测历史中，这通常不会发生，因为 future_rebalance 会捕获它）
                    next_rebalance_date = all_dates[next_rebal_idx]
                else:
                    # 如果索引超出了范围（最常见的情况：我们处于最新数据点）
                    # 计算还需要多少个交易日
                    remaining_trade_days = next_rebal_idx - (len(all_dates) - 1)
                    # 粗略估算自然日：1个交易日约等于 1.4 个自然日
                    days_to_add = int(remaining_trade_days * 1.4)
                    next_rebalance_date = last_date + timedelta(days=days_to_add)
            except:
                # 兜底方案
                next_rebalance_date = last_date + timedelta(days=int(self.cfg.HOLDING * 1.4))
        else:
            next_rebalance_date = future_rebalance[0]
            
        # 7. 判断今天是否是调仓日 (基于最新数据日期)
        if last_date in schedule.index:
            is_rebalance_day = schedule.loc[last_date]
        else:
            is_rebalance_day = False
        
        # 8. 获取“最近一次”已发生的调仓信息 (不包含今天)
        past_rebalance_dates = rebalance_dates[rebalance_dates < last_date]
        last_rebalance_info = {"date": "无记录", "actions": []}
        
        if len(past_rebalance_dates) > 0:
            last_rebal_date = past_rebalance_dates[-1]
            last_rebalance_info["date"] = last_rebal_date.strftime("%Y-%m-%d")
            
            # 计算那天的操作
            idx_list = weights_final.index.tolist()
            try:
                curr_idx = idx_list.index(last_rebal_date)
                if curr_idx > 0:
                    p_date = idx_list[curr_idx - 1]
                    p_weights = weights_final.loc[p_date]
                    c_weights = weights_final.loc[last_rebal_date]
                    
                    rebal_actions = []
                    for asset in p_weights.index:
                        name = name_mapping.get(asset, "未知资产")
                        if p_weights[asset] > 0 and c_weights[asset] == 0:
                            rebal_actions.append(f"卖出 {asset}({name})")
                    for asset in c_weights.index:
                        name = name_mapping.get(asset, "未知资产")
                        if c_weights[asset] > 0 and p_weights[asset] == 0:
                            rebal_actions.append(f"买入 {asset}({name})")
                    last_rebalance_info["actions"] = rebal_actions
            except:
                pass

        # 9. 如果是调仓日，计算今日操作指令
        actions = []
        if is_rebalance_day and len(weights_final) > 1:
            # 找到前一个有效的交易日索引
            idx_list = weights_final.index.tolist()
            try:
                curr_idx = idx_list.index(last_date)
                if curr_idx > 0:
                    prev_date = idx_list[curr_idx - 1]
                    prev_weights = weights_final.loc[prev_date]
                    
                    # 卖出：之前有，现在没有或减少
                    for asset in prev_weights.index:
                        name = name_mapping.get(asset, "未知资产")
                        if prev_weights[asset] > 0 and current_weights[asset] == 0:
                            actions.append(f"【卖出】{asset} ({name})")
                        elif prev_weights[asset] > current_weights[asset] and current_weights[asset] > 0:
                            actions.append(f"【减仓】{asset} ({name})")
                    
                    # 买入：之前没有，现在有或增加
                    for asset in current_weights.index:
                        name = name_mapping.get(asset, "未知资产")
                        if current_weights[asset] > 0 and prev_weights[asset] == 0:
                            actions.append(f"【买入】{asset} ({name})")
                        elif current_weights[asset] > prev_weights[asset] and prev_weights[asset] > 0:
                            actions.append(f"【加仓】{asset} ({name})")
            except (ValueError, IndexError):
                pass

        return {
            "date": last_date.strftime("%Y-%m-%d"),
            "holdings": holdings_with_names,
            "next_rebalance": next_rebalance_date.strftime("%Y-%m-%d"),
            "last_rebalance_info": last_rebalance_info,
            "is_rebalance_day": is_rebalance_day,
            "actions": actions
        }

    def notify(self):
        state = self.get_latest_state()
        if not state:
            msg = "未能加载数据，请检查数据目录。"
            print(f"ERROR: {msg}")
            self.toaster.show_toast("策略提醒", msg, duration=10)
            return

        title = "📈 动量策略状态提醒"
        
        if state["is_rebalance_day"]:
            title = "🔔 【调仓日提醒】 🔔"
            msg = f"今日日期: {state['date']}\n"
            if state["actions"]:
                msg += "需要执行的操作：\n" + "\n".join(state["actions"])
            else:
                msg += "今日调仓结论：维持空仓或无变动。"
        else:
            holdings_str = ", ".join(state["holdings"]) if state["holdings"] else "当前空仓"
            msg = f"当前持仓: {holdings_str}\n下次调仓日: {state['next_rebalance']}\n数据截至: {state['date']}"

        print(f"\n=== {title} ===", flush=True)
        print(msg, flush=True)
        print("=============================\n", flush=True)

        # 发送通知 (在某些环境下可能无法弹出，控制台输出作为备份)
        try:
            self.toaster.show_toast(title, msg, duration=10, threaded=False)
        except Exception as e:
            print(f"Notification error: {e}")

if __name__ == "__main__":
    notifier = StrategyNotifier()
    notifier.notify()
