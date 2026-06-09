from datetime import date
from Alibaba.fuc import get_option_iv

# 获取最近的 expiry（你也可以用 yfinance.Ticker(ticker).options[0]）
ticker = UNDERLYING_TICKER
expiry_list = yf.Ticker(ticker).options
expiry = expiry_list[0] if expiry_list else "2024-08-16"  # 回退处理

iv = get_option_iv(ticker, expiry, INITIAL_STRIKE_PRICE_USD, call_put="call")
print(f"隐含波动率（{expiry}，strike={INITIAL_STRIKE_PRICE_USD}）：{iv:.2%}" if iv else "使用默认波动率")

WARRANT_INITIAL_PARAMETERS = {
    "initial_price": INITIAL_WARRANT_PRICE_USD,
    "strike_price": INITIAL_STRIKE_PRICE_USD,
    "maturity": WARRANT_MATURITY,
    "risk_free_rate": RISK_FREE_RATE,
    "underlying_price": INITIAL_UNDERLYING_PRICE_USD,
    "underlying_volatility": iv if iv else 0.30,  # ← 使用 IV 替代原本的静态波动率
    "multiplier": WARRANT_MULTIPLIER,
    "fx_rate": INITIAL_FX_RATE,
    "type": "call",
}
