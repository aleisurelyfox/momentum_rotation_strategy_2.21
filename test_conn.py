import requests
try:
    r = requests.get('https://www.baidu.com', timeout=5)
    print(f"Baidu status: {r.status_code}")
except Exception as e:
    print(f"Baidu failed: {e}")

try:
    r = requests.get('http://push2his.eastmoney.com/api/qt/stock/kline/get', timeout=5)
    print(f"Eastmoney status: {r.status_code}")
except Exception as e:
    print(f"Eastmoney failed: {e}")
