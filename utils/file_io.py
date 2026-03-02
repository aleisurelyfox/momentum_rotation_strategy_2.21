
import os
import json
import pandas as pd
import datetime

# ==========================================
# 文件读写模块 (File I/O)
# ==========================================
# 负责结果的保存和日志记录。

def ensure_dir(path):
    '''确保目录存在，如果不存在则创建。'''
    if not os.path.exists(path):
        os.makedirs(path)

def save_results(result_dir, metrics, params, rebalance_log, nav_df, contributions=None):
    '''
    将所有回测结果保存到指定目录。
    
    参数:
        result_dir: 结果文件夹路径
        metrics: 绩效指标字典
        params: 策略参数字典
        rebalance_log: 调仓记录 (DataFrame) - 这里暂存为权重矩阵
        nav_df: 净值数据 (DataFrame)
        contributions: 资产贡献 (DataFrame)
    '''
    ensure_dir(result_dir)
    
    # 1. 保存绩效指标 (metrics.json)
    with open(os.path.join(result_dir, "metrics.json"), "w", encoding='utf-8') as f:
        # 将 numpy 数据类型转换为 Python 原生 float，否则 json 无法序列化
        # 并将部分指标格式化为百分数
        m_serializable = {}
        percentage_metrics = [
            '总收益率', '年化收益率', '年化波动率', '最大回撤', '跑赢基准胜率',
            '日胜率', '平均日收益', '单日最大涨幅', '单日最大跌幅', '平均日换手率'
        ]
        
        for k, v in metrics.items():
            if k in percentage_metrics:
                m_serializable[k] = "{:.2%}".format(float(v))
            else:
                m_serializable[k] = float(v)
                
        json.dump(m_serializable, f, indent=4, ensure_ascii=False)
        
    # 2. 保存调仓记录/权重 (rebalance_log.csv)
    if rebalance_log is not None:
        rebalance_log.to_csv(os.path.join(result_dir, "rebalance_log.csv"))
        
    # 3. 保存每日净值 (net_value.csv)
    nav_df.to_csv(os.path.join(result_dir, "net_value.csv"))
    
    # 4. 保存资产贡献 (contributions.csv)
    if contributions is not None:
        contributions.to_csv(os.path.join(result_dir, "contributions.csv"))
        
    # 5. 保存策略参数 (params.json)
    # 这样我们以后看结果时，知道是用了什么参数跑出来的
    with open(os.path.join(result_dir, "params.json"), "w", encoding='utf-8') as f:
        json.dump(params, f, indent=4, ensure_ascii=False)
