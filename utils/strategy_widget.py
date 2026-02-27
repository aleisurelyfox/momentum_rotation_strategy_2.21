
import sys
import os
import threading
import time
import argparse

# --- 环境初始化 (必须在导入其他模块前完成) ---
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
lib_dir = os.path.join(project_root, "lib")

# 1. 更新 sys.path
if project_root not in sys.path:
    sys.path.append(project_root)
if os.path.exists(lib_dir) and lib_dir not in sys.path:
    sys.path.insert(0, lib_dir)
    # win32 依赖目录
    for d in ["win32", "win32/lib"]:
        path = os.path.join(lib_dir, d)
        if os.path.exists(path) and path not in sys.path:
            sys.path.insert(0, path)

# 2. 处理 Windows DLL 依赖 (针对 pywin32)
pywin32_system32 = os.path.join(lib_dir, "pywin32_system32")
if os.path.exists(pywin32_system32):
    os.environ['PATH'] = pywin32_system32 + os.pathsep + os.environ.get('PATH', '')
    if hasattr(os, 'add_dll_directory'):
        try:
            os.add_dll_directory(pywin32_system32)
        except Exception:
            pass

# 3. 导入 Tkinter 和业务模块
import tkinter as tk
from tkinter import ttk
from utils.strategy_notifier import StrategyNotifier

class StrategyWidget:
    def __init__(self, skip_initial_update=False):
        print("Initializing StrategyWidget...")
        self.root = tk.Tk()
        self.root.title("策略实时监控面板")
        
        # 居中显示窗口
        width = 340
        height = 480
        try:
            screenwidth = self.root.winfo_screenwidth()
            screenheight = self.root.winfo_screenheight()
            if screenwidth > 0 and screenheight > 0:
                alignstr = '%dx%d+%d+%d' % (width, height, int((screenwidth - width) / 2), int((screenheight - height) / 2))
            else:
                alignstr = '%dx%d+%d+%d' % (width, height, 100, 100)
        except:
            alignstr = '%dx%d+%d+%d' % (width, height, 100, 100)
        
        self.root.geometry(alignstr)
        
        print("Initializing StrategyNotifier...")
        try:
            self.notifier = StrategyNotifier()
            print("StrategyNotifier initialized.")
        except Exception as e:
            print(f"FAILED to initialize StrategyNotifier: {e}")
            import traceback
            traceback.print_exc()
            raise
        
        # UI 颜色配置
        self.colors = {
            'bg': '#F5F7FA',
            'card': '#FFFFFF',
            'primary': '#4A90E2',
            'text': '#2C3E50',
            'text_light': '#7F8C8D',
            'success': '#27AE60',
            'warning': '#E67E22',
            'danger': '#E74C3C',
            'border': '#DCDFE6'
        }
        
        # 窗口基本设置
        self.root.configure(bg=self.colors['bg'])
        self.root.attributes("-topmost", True)
        self.setup_styles()
        
        # --- 新增滚动条支持 ---
        # 1. 创建底部固定栏 (刷新按钮和状态)
        self.fixed_footer = tk.Frame(self.root, bg=self.colors['bg'], padx=15, pady=(0, 10))
        self.fixed_footer.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.refresh_btn = tk.Button(self.fixed_footer, text="🔄 刷新数据", command=self.update_data,
                                   font=("Microsoft YaHei UI", 10), bg=self.colors['primary'], 
                                   fg='white', activebackground='#357ABD', activeforeground='white',
                                   relief=tk.FLAT, pady=8, cursor="hand2")
        self.refresh_btn.pack(fill=tk.X)
        
        self.status_var = tk.StringVar(value="准备就绪")
        self.status_bar = tk.Label(self.fixed_footer, textvariable=self.status_var, font=("Microsoft YaHei UI", 8),
                                 bg=self.colors['bg'], fg=self.colors['text_light'], pady=5)
        self.status_bar.pack()

        # 2. 创建滚动区域
        self.canvas = tk.Canvas(self.root, bg=self.colors['bg'], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)
        
        # 主容器 (放在 Canvas 中)
        self.main_container = tk.Frame(self.canvas, bg=self.colors['bg'], padx=15, pady=15)
        
        # 绑定滚动事件
        self.canvas_window = self.canvas.create_window((0, 0), window=self.main_container, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 绑定尺寸变化
        self.main_container.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        
        # 头部: 标题和日期
        self.header_frame = tk.Frame(self.main_container, bg=self.colors['bg'])
        self.header_frame.pack(fill=tk.X, pady=(0, 15))
        
        tk.Label(self.header_frame, text="动量轮动策略监控", font=("Microsoft YaHei UI", 14, "bold"), 
                 bg=self.colors['bg'], fg=self.colors['text']).pack(anchor=tk.W)
        
        self.date_var = tk.StringVar(value="数据日期: 加载中...")
        tk.Label(self.header_frame, textvariable=self.date_var, font=("Microsoft YaHei UI", 9), 
                 bg=self.colors['bg'], fg=self.colors['text_light']).pack(anchor=tk.W)
        
        # 卡片 1: 当前持仓
        self.create_card("当前持仓", "holdings")
        
        # 卡片 2: 调仓记录 (新增)
        self.create_card("最近一次调仓记录", "history")
        
        # 卡片 3: 下次调仓建议
        self.create_card("调仓提示", "rebalance")
        
        # 初始加载
        if skip_initial_update:
            self.status_var.set("正在加载本地数据...")
            self.refresh_btn.config(state=tk.DISABLED, text="⌛ 加载中...")
            threading.Thread(target=self._load_local_data_only, daemon=True).start()
        else:
            self.update_data()

    def _on_frame_configure(self, event):
        """当主容器尺寸变化时，更新 Canvas 的滚动范围"""
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
         """当 Canvas 宽度变化时，让主容器宽度也跟着变"""
         self.canvas.itemconfigure(self.canvas_window, width=event.width)
         # 动态调整文本换行宽度 (减去边距)
         new_wraplength = event.width - 40
         if hasattr(self, 'history_info'):
             self.history_info.config(wraplength=new_wraplength)
         if hasattr(self, 'rebalance_info'):
             self.rebalance_info.config(wraplength=new_wraplength)

    def _on_mousewheel(self, event):
        """支持鼠标滚轮"""
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    def setup_styles(self):
        # 主要是为了给 Text 框等设置圆角效果（Tkinter 模拟）
        pass

    def create_card(self, title, name):
        frame = tk.Frame(self.main_container, bg=self.colors['card'], 
                        highlightbackground=self.colors['border'], highlightthickness=1)
        frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        inner = tk.Frame(frame, bg=self.colors['card'], padx=10, pady=10)
        inner.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(inner, text=title, font=("Microsoft YaHei UI", 10, "bold"), 
                 bg=self.colors['card'], fg=self.colors['primary']).pack(anchor=tk.W, pady=(0, 5))
        
        if name == "holdings":
            self.holdings_list = tk.Text(inner, height=4, font=("Microsoft YaHei UI", 9),
                                       bg=self.colors['card'], fg=self.colors['text'],
                                       relief=tk.FLAT, padx=5)
            self.holdings_list.pack(fill=tk.BOTH, expand=True)
        elif name == "history":
            self.history_info = tk.Label(inner, text="等待加载...", font=("Microsoft YaHei UI", 9),
                                         bg=self.colors['card'], fg=self.colors['text_light'],
                                         justify=tk.LEFT, wraplength=280)
            self.history_info.pack(anchor=tk.W, fill=tk.X)
        else:
            self.rebalance_info = tk.Label(inner, text="等待加载...", font=("Microsoft YaHei UI", 9),
                                         bg=self.colors['card'], fg=self.colors['text'],
                                         justify=tk.LEFT, wraplength=280)
            self.rebalance_info.pack(anchor=tk.W, fill=tk.X)

    def update_data(self):
        self.status_var.set("正在获取最新行情...")
        self.refresh_btn.config(state=tk.DISABLED, text="⌛ 刷新中...")
        threading.Thread(target=self._fetch_data_thread, daemon=True).start()
        
    def _fetch_data_thread(self):
        try:
            # 导入 data_updater 并执行
            try:
                from data.data_updater import main as run_update
                self.root.after(0, lambda: self.status_var.set("正在从网络同步最新数据..."))
                run_update()
            except SystemExit:
                # 捕获 data_updater 的熔断退出，不要杀死 GUI
                print("Data updater requested exit (likely failure).")
                self.root.after(0, lambda: self.status_var.set("❌ 更新失败 (见控制台)"))
            except Exception as e:
                print(f"Update error: {e}")
            
            self._load_local_data_only()
        except Exception as e:
            print(f"Error in thread: {e}")
        finally:
            self.root.after(0, lambda: self.refresh_btn.config(state=tk.NORMAL, text="🔄 刷新数据"))

    def _load_local_data_only(self):
        """直接从本地加载策略状态"""
        self.root.after(0, lambda: self.status_var.set("正在计算策略信号..."))
        state = self.notifier.get_latest_state()
        if state:
            self.root.after(0, self._update_ui, state)
        else:
            self.root.after(0, lambda: self.status_var.set("❌ 数据加载失败"))

    def _update_ui(self, state):
        print(f"Updating UI with state from {state['date']}...")
        self.date_var.set(f"数据日期: {state['date']}")
        self.status_var.set(f"最后更新: {time.strftime('%H:%M:%S')}")
        
        # 1. 更新当前持仓
        self.holdings_list.delete(1.0, tk.END)
        if state['holdings']:
            for asset in state['holdings']:
                self.holdings_list.insert(tk.END, f"✅ {asset}\n")
        else:
            self.holdings_list.insert(tk.END, "当前空仓\n")
        
        # 2. 更新历史调仓 (新增)
        hist = state.get('last_rebalance_info', {})
        hist_text = f"最近调仓日: {hist.get('date', 'N/A')}"
        if hist.get('actions'):
            hist_text += "\n" + "\n".join([f"• {a}" for a in hist['actions'][:3]]) # 最多显示3条
            if len(hist['actions']) > 3: hist_text += "\n..."
        else:
            hist_text += "\n(暂无记录)"
        self.history_info.config(text=hist_text)
        
        # 3. 更新调仓提示 (今日/下次)
        msg = f"下次调仓: {state.get('next_rebalance', 'N/A')}\n"
        if state.get('is_rebalance_day'):
            msg += "⚠️ 今日建议调仓！\n"
            self.rebalance_info.config(fg=self.colors['danger'])
            if state.get('actions'):
                msg += "今日建议操作:\n" + "\n".join([f"• {a}" for a in state['actions']])
            else:
                msg += "今日无变动动作。"
        else:
            msg += "✨ 今日暂无调仓动作"
            self.rebalance_info.config(fg=self.colors['success'])
            
        self.rebalance_info.config(text=msg)

    def run(self):
        print("Starting Tkinter mainloop...")
        # 允许窗口缩放
        self.root.resizable(True, True)
        # 设置最小尺寸，防止缩得太小
        self.root.update()
        self.root.minsize(300, 400)
        try:
            self.root.mainloop()
            print("Tkinter mainloop exited.")
        except Exception as e:
            print(f"Error in mainloop: {e}")
            raise

if __name__ == "__main__":
    # 设置日志
    log_file = os.path.join(project_root, "monitor_error.log")
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--skip-update", action="store_true", help="Skip initial data update")
        args = parser.parse_args()
        
        app = StrategyWidget(skip_initial_update=args.skip_update)
        app.run()
    except Exception as e:
        with open(log_file, "w", encoding="utf-8") as f:
            import traceback
            f.write(f"Error at {time.strftime('%Y-%m-%d %H:%M:%S')}:\n")
            f.write(str(e) + "\n")
            f.write(traceback.format_exc())
        # 如果不是 pythonw，尝试打印出来
        print(f"Critical Error: {e}")
        import traceback
        traceback.print_exc()
