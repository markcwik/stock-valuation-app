import streamlit as st
import yfinance as yf
import pandas as pd

st.set_page_config(page_title="Stock Valuation App", layout="wide")

st.title("Stock Valuation App (DCF Model)")

st.write(
    "This app estimates a stock's intrinsic value using a Discounted Cash Flow (DCF) model. "
    "Hover over each input to see company-specific guidance."
)

# -----------------------------
# Ticker input
# -----------------------------
ticker = st.text_input(
    "Enter Stock Ticker:",
    "AAPL",
    help="Enter the stock ticker symbol. Example: AAPL for Apple, MSFT for Microsoft, or TSLA for Tesla."
).upper()

stock = yf.Ticker(ticker)

# -----------------------------
# Defaults
# -----------------------------
price = None
company_name = ticker
fcf_value = 100000.0
shares_value = 15000.0
beta = None
suggested_growth = 0.07
suggested_discount = 0.08
suggested_terminal_growth = 0.03
fcf_series = None

# -----------------------------
# Pull stock price
# -----------------------------
try:
    price_data = stock.history(period="1d")
    if not price_data.empty:
        price = price_data["Close"].iloc[-1]
except:
    pass

# -----------------------------
# Pull company info
# -----------------------------
try:
    info = stock.info
    company_name = info.get("longName", ticker)

    if info.get("sharesOutstanding") is not None:
        shares_value = info.get("sharesOutstanding") / 1_000_000

    beta = info.get("beta", None)

    if beta is not None:
        risk_free_rate = 0.045
        market_risk_premium = 0.055
        suggested_discount = risk_free_rate + beta * market_risk_premium
        suggested_discount = max(0.06, min(suggested_discount, 0.15))
except:
    pass

# -----------------------------
# Pull free cash flow
# -----------------------------
try:
    cashflow = stock.cashflow

    if "Free Cash Flow" in cashflow.index:
        fcf_series = cashflow.loc["Free Cash Flow"] / 1_000_000
        fcf_value = float(fcf_series.iloc[0])
    elif "Operating Cash Flow" in cashflow.index and "Capital Expenditure" in cashflow.index:
        operating_cash_flow = cashflow.loc["Operating Cash Flow"]
        capital_expenditure = cashflow.loc["Capital Expenditure"]
        fcf_series = (operating_cash_flow + capital_expenditure) / 1_000_000
        fcf_value = float(fcf_series.iloc[0])
except:
    pass

# -----------------------------
# Pull revenue growth for suggested growth
# -----------------------------
try:
    financials = stock.financials

    if "Total Revenue" in financials.index:
        revenue = financials.loc["Total Revenue"]
        revenue_growth = revenue.pct_change(-1).dropna()
        avg_revenue_growth = float(revenue_growth.mean())

        if pd.notna(avg_revenue_growth):
            suggested_growth = max(0.00, min(avg_revenue_growth, 0.20))
except:
    pass

# -----------------------------
# Company info
# -----------------------------
st.subheader(f"Company: {company_name}")

if price is not None:
    st.write(f"Current Stock Price: ${price:.2f}")
else:
    st.warning("Current stock price could not be pulled automatically.")

st.write(
    "Free cash flow and shares outstanding are automatically pulled from the selected company and cannot be edited."
)

# -----------------------------
# Inputs
# -----------------------------
st.header("DCF Model Inputs")

col1, col2 = st.columns(2)

with col1:
    growth_rate = st.slider(
        "Growth Rate (%)",
        0.0,
        20.0,
        float(round(suggested_growth * 100, 2)),
        help=(
            f"Suggested for {company_name}: {suggested_growth:.2%}. "
            "This is based on the company's historical revenue growth. "
            "It represents the expected annual increase in free cash flow."
        )
    ) / 100

    discount_rate = st.slider(
        "Discount Rate (%)",
        1.0,
        20.0,
        float(round(suggested_discount * 100, 2)),
        help=(
            f"Suggested for {company_name}: {suggested_discount:.2%}. "
            "This is estimated using the company's beta as a risk measure. "
            "A higher discount rate lowers the valuation."
        )
    ) / 100

    terminal_growth = st.slider(
        "Terminal Growth Rate (%)",
        0.0,
        5.0,
        float(round(suggested_terminal_growth * 100, 2)),
        help=(
            f"Suggested long-term assumption: {suggested_terminal_growth:.2%}. "
            "Terminal growth is usually conservative, often around 2% to 3%, "
            "because no company can grow faster than the economy forever."
        )
    ) / 100

with col2:
    years = st.slider(
        "Forecast Years",
        3,
        10,
        5,
        help="Number of years of projected free cash flow before terminal value is calculated. A 5-year forecast is common."
    )

    st.text_input(
        "Starting Free Cash Flow (in millions)",
        value=f"{fcf_value:,.2f}",
        disabled=True,
        help=(
            f"{company_name}'s pulled free cash flow: ${fcf_value:,.2f} million. "
            "This comes from the company's cash flow statement and is used as the starting point for projections."
        )
    )

    st.text_input(
        "Shares Outstanding (in millions)",
        value=f"{shares_value:,.2f}",
        disabled=True,
        help=(
            f"{company_name}'s pulled shares outstanding: {shares_value:,.2f} million. "
            "This is used to divide total firm value into intrinsic value per share."
        )
    )

if beta is not None:
    st.caption(f"Company beta used for discount rate guidance: {beta:.2f}")

# -----------------------------
# Error check
# -----------------------------
if terminal_growth >= discount_rate:
    st.error("Terminal growth rate must be lower than the discount rate.")
    st.stop()

# -----------------------------
# DCF calculation
# -----------------------------
fcf_list = []
discount_factor_list = []
pv_list = []
explanation_list = []

for i in range(1, years + 1):
    projected_fcf = fcf_value * (1 + growth_rate) ** i
    discount_factor = 1 / (1 + discount_rate) ** i
    present_value = projected_fcf * discount_factor

    fcf_list.append(projected_fcf)
    discount_factor_list.append(discount_factor)
    pv_list.append(present_value)

    explanation_list.append(
        f"FCF = {fcf_value:,.2f} × (1 + {growth_rate:.2%})^{i}; "
        f"PV = FCF × discount factor"
    )

terminal_value = (fcf_list[-1] * (1 + terminal_growth)) / (discount_rate - terminal_growth)
terminal_pv = terminal_value / (1 + discount_rate) ** years

sum_of_pvs = sum(pv_list)
total_value = sum_of_pvs + terminal_pv
intrinsic_value = total_value / shares_value

# -----------------------------
# Results
# -----------------------------
st.header("Final Valuation Results")

st.write(f"Intrinsic Value per Share: ${intrinsic_value:.2f}")

if price is not None:
    st.write(f"Current Market Price: ${price:.2f}")

    difference = intrinsic_value - price
    st.write(f"Difference: ${difference:.2f}")

    if intrinsic_value > price:
        st.success("Based on this DCF model, the stock appears UNDERVALUED.")
    else:
        st.error("Based on this DCF model, the stock appears OVERVALUED.")

# -----------------------------
# DCF breakdown
# -----------------------------
st.header("DCF Breakdown")

dcf_table = pd.DataFrame({
    "Year": list(range(1, years + 1)),
    "Projected FCF (millions)": fcf_list,
    "Discount Factor": discount_factor_list,
    "Present Value of FCF (millions)": pv_list,
    "Explanation": explanation_list
})

st.dataframe(dcf_table, use_container_width=True)

st.subheader("Step-by-Step Explanation")

st.write(
    f"The starting free cash flow is ${fcf_value:,.2f} million. "
    f"Each year, it grows by the selected growth rate of {growth_rate:.2%}."
)

st.write(
    f"The discount factor brings each future cash flow back to today's value using the discount rate of {discount_rate:.2%}."
)

st.write(
    "The present value of each year's cash flow equals projected free cash flow multiplied by the discount factor."
)

with st.expander("View detailed yearly calculations"):
    for i in range(years):
        st.write(f"Year {i+1}:")
        st.write(
            f"- Projected FCF = ${fcf_value:,.2f} × (1 + {growth_rate:.2%})^{i+1} "
            f"= ${fcf_list[i]:,.2f} million"
        )
        st.write(
            f"- Discount Factor = 1 ÷ (1 + {discount_rate:.2%})^{i+1} "
            f"= {discount_factor_list[i]:.4f}"
        )
        st.write(
            f"- Present Value = ${fcf_list[i]:,.2f} × {discount_factor_list[i]:.4f} "
            f"= ${pv_list[i]:,.2f} million"
        )

# -----------------------------
# Terminal value
# -----------------------------
st.subheader("Terminal Value Calculation")

st.write(
    f"Terminal Value = Final Year FCF × (1 + Terminal Growth Rate) ÷ "
    f"(Discount Rate - Terminal Growth Rate)"
)

st.write(
    f"Terminal Value = ${fcf_list[-1]:,.2f} × (1 + {terminal_growth:.2%}) ÷ "
    f"({discount_rate:.2%} - {terminal_growth:.2%}) = ${terminal_value:,.2f} million"
)

st.write(
    f"Present Value of Terminal Value = ${terminal_value:,.2f} ÷ "
    f"(1 + {discount_rate:.2%})^{years} = ${terminal_pv:,.2f} million"
)

st.write(f"Sum of Present Value of FCFs: ${sum_of_pvs:,.2f} million")
st.write(f"Total Firm Value: ${total_value:,.2f} million")

st.write(
    f"Intrinsic Value per Share = Total Firm Value ÷ Shares Outstanding "
    f"= ${total_value:,.2f} ÷ {shares_value:,.2f} = ${intrinsic_value:.2f}"
)

st.subheader("Model Summary")

st.write(
    "This DCF model estimates value by projecting future free cash flows, discounting them back to the present, "
    "adding terminal value, and dividing by shares outstanding. Company-specific guidance is included in the hover text for each input."
)