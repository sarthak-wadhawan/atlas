"""The eight user-requested deterministic calculations (C49,C50,C42,C53,C54,C9,C10,C27).

Methods are identified as standard textbook calculations; course syllabus names the
objectives but does not publish the equations or conventions.
"""
from __future__ import annotations
import math


class CalculationError(ValueError):
    pass


def number(raw, label, *, minimum=None, strict_min=False, maximum=None):
    try:
        x = float(raw)
    except (ValueError, TypeError, OverflowError):
        raise CalculationError(f"{label} must be a number.") from None
    if not math.isfinite(x):
        raise CalculationError(f"{label} must be finite.")
    if minimum is not None and (x <= minimum if strict_min else x < minimum):
        raise CalculationError(f"{label} must be {'greater than' if strict_min else 'at least'} {minimum}.")
    if maximum is not None and x > maximum:
        raise CalculationError(f"{label} must be at most {maximum}.")
    return x


def normal_cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def black_scholes(*, spot, strike, days, volatility, rate, dividend_yield):
    """European BS with continuous dividend yield. days/365 is declared as a convention."""
    s = number(spot, "Stock price", minimum=0, strict_min=True)
    k = number(strike, "Strike price", minimum=0, strict_min=True)
    d = number(days, "Days remaining", minimum=0, strict_min=True)
    sigma = number(volatility, "Volatility", minimum=0, strict_min=True)
    r = number(rate, "Risk-free rate")
    q = number(dividend_yield, "Dividend yield")
    t = d / 365.0
    root = sigma * math.sqrt(t)
    d1 = (math.log(s / k) + (r - q + 0.5 * sigma**2) * t) / root
    d2 = d1 - root
    call = s * math.exp(-q*t) * normal_cdf(d1) - k*math.exp(-r*t)*normal_cdf(d2)
    put = k * math.exp(-r*t) * normal_cdf(-d2) - s*math.exp(-q*t)*normal_cdf(-d1)
    return {"call": max(0, call), "put": max(0, put), "d1": d1, "d2": d2,
            "time_years": t,
            "inputs": {"spot":s,"strike":k,"days":d,"volatility":sigma,"rate":r,"dividend_yield":q}}


def implied_volatility(*, market_price, option_type, spot, strike, days, rate, dividend_yield):
    p = number(market_price, "Market option price", minimum=0, strict_min=True)
    s = number(spot, "Stock price", minimum=0, strict_min=True)
    k = number(strike, "Strike price", minimum=0, strict_min=True)
    d = number(days, "Days remaining", minimum=0, strict_min=True)
    r = number(rate, "Risk-free rate")
    q = number(dividend_yield, "Dividend yield")
    if option_type not in ("call", "put"):
        raise CalculationError("Option type must be call or put.")
    t = d/365
    disc_s = s*math.exp(-q*t)
    disc_k = k*math.exp(-r*t)
    lower = max(0, disc_s-disc_k) if option_type == "call" else max(0, disc_k-disc_s)
    upper = disc_s if option_type == "call" else disc_k
    if p <= lower or p >= upper:
        raise CalculationError(f"Market price must lie strictly between model bounds {lower:.6f} and {upper:.6f}. No unique positive volatility can be determined.")
    lo, hi = 1e-8, 1.0
    def price(v):
        return black_scholes(spot=s,strike=k,days=d,volatility=v,rate=r,dividend_yield=q)[option_type]
    while price(hi) < p and hi < 128:
        hi *= 2
    if price(hi) < p:
        raise CalculationError("Could not bracket an implied volatility solution.")
    for _ in range(140):
        mid = (lo + hi) / 2
        if price(mid) < p:
            lo = mid
        else:
            hi = mid
    sigma = (lo + hi) / 2
    return {"volatility":sigma,"recomputed_price":price(sigma),"market_price":p,
            "model_error":price(sigma)-p,"lower_bound":lower,"upper_bound":upper}


def payoff(legs, low, high, step):
    start = number(low,"Scenario minimum")
    end = number(high,"Scenario maximum",minimum=start,strict_min=True)
    incr = number(step,"Scenario step",minimum=0,strict_min=True)
    count = math.floor((end-start)/incr + 1e-10)+1
    if count > 401:
        raise CalculationError("At most 401 scenario points. Increase the step or reduce the range.")
    if not isinstance(legs,list) or not 1 <= len(legs) <= 12:
        raise CalculationError("Specify between 1 and 12 option legs.")
    clean=[]
    for i,leg in enumerate(legs,1):
        if not isinstance(leg,dict) or leg.get("type") not in ("call","put"):
            raise CalculationError(f"Leg {i} must be a call or put.")
        qty=number(leg.get("quantity"),f"Leg {i} signed contracts")
        if qty == 0 or int(qty)!=qty or abs(qty)>100000:
            raise CalculationError(f"Leg {i}: signed contracts must be a nonzero whole number.")
        clean.append({"type":leg["type"],"quantity":int(qty),
                      "strike":number(leg.get("strike"),f"Leg {i} strike",minimum=0,strict_min=True),
                      "premium":number(leg.get("premium"),f"Leg {i} premium",minimum=0),
                      "multiplier":number(leg.get("multiplier"),f"Leg {i} contract multiplier",minimum=0,strict_min=True)})
    out=[]
    for j in range(count):
        s=start+j*incr
        intrinsic=0; net_premium=0
        for l in clean:
            payoff_per_share=max(s-l["strike"],0) if l["type"]=="call" else max(l["strike"]-s,0)
            intrinsic+=l["quantity"]*l["multiplier"]*payoff_per_share
            net_premium+=l["quantity"]*l["multiplier"]*l["premium"]
        out.append({"underlying_price":round(s,9),"payoff":intrinsic,"profit":intrinsic-net_premium})
    return {"scenarios":out,"legs":clean,"net_premium_paid":sum(l["quantity"]*l["multiplier"]*l["premium"] for l in clean)}


def price_comparison(model_price, market_price):
    model=number(model_price,"Model price",minimum=0)
    market=number(market_price,"Market price",minimum=0)
    return {"model_price":model,"market_price":market,"difference_model_minus_market":model-market}


def npv(cash_flows, rate):
    r=number(rate,"Discount rate",minimum=-1,strict_min=True)
    if not isinstance(cash_flows,list) or len(cash_flows)<2 or len(cash_flows)>200:
        raise CalculationError("Supply between 2 and 200 cash flows, beginning at period 0.")
    cf=[number(c,f"Cash flow in period {i}") for i,c in enumerate(cash_flows)]
    value=sum(v/(1+r)**i for i,v in enumerate(cf))
    if not math.isfinite(value):
        raise CalculationError("NPV cannot be represented with these inputs.")
    return {"value":value,"cash_flows":cf,"rate":r,"periods":list(range(len(cf)))}


def irr(cash_flows):
    if not isinstance(cash_flows,list) or len(cash_flows)<2 or len(cash_flows)>200:
        raise CalculationError("Supply between 2 and 200 cash flows, beginning at period 0.")
    cf=[number(c,f"Cash flow in period {i}") for i,c in enumerate(cash_flows)]
    if not any(x>0 for x in cf) or not any(x<0 for x in cf):
        raise CalculationError("IRR needs at least one positive and one negative cash flow.")
    def f(r):
        try:
            return sum(x * math.exp(-i*math.log1p(r)) for i,x in enumerate(cf))
        except OverflowError:
            last=next(x for x in reversed(cf) if x != 0)
            return math.copysign(math.inf,last)
    # Search the entire permitted domain (-1, +infinity) using log(1+r).
    # Ambiguous multiple roots are rejected instead of arbitrarily selecting one.
    grid=[math.expm1(-24+ i*0.04) for i in range(1801)]
    prev=grid[0]; vp=f(prev); roots=[]
    for nxt in grid[1:]:
        vn=f(nxt)
        if (vp<0 and vn>0) or (vp>0 and vn<0) or vn==0:
            a,b=prev,nxt; va=vp
            for _ in range(110):
                m=(a+b)/2; vm=f(m)
                if (va<=0<=vm) or (va>=0>=vm):
                    b=m
                else:
                    a=m;va=vm
            root=(a+b)/2
            if not roots or abs(root-roots[-1])>max(1e-7,abs(root)*1e-7):roots.append(root)
        prev=nxt;vp=vn
    if len(roots)==0:
        raise CalculationError("No IRR root found over the tested rate range. Source does not specify how to handle this case.")
    if len(roots)>1:
        raise CalculationError("Multiple IRR solutions exist; source does not specify which solution to choose. Rates: "+", ".join(f"{x*100:.5g}%" for x in roots[:8]))
    return {"rate":roots[0],"cash_flows":cf,"residual_npv":f(roots[0])}


def sample_covariance(series):
    if not isinstance(series,dict) or not 2<=len(series)<=12:
        raise CalculationError("Supply return series for 2–12 assets.")
    if any(not isinstance(k,str) or not k.strip() or len(k)>20 for k in series):
        raise CalculationError("Each asset needs a valid label.")
    vals={}
    for key,arr in series.items():
        if not isinstance(arr,list): raise CalculationError(f"{key}: provide a list of returns.")
        vals[key]=[number(x,f"{key} return") for x in arr]
    lengths={len(x) for x in vals.values()}
    if len(lengths)!=1 or min(lengths)<2 or max(lengths)>10000:
        raise CalculationError("All asset series must be aligned with the same number of observations (2–10,000).")
    names=list(vals);n=len(vals[names[0]])
    means={k:sum(a)/n for k,a in vals.items()}
    matrix=[[sum((x-means[a])*(y-means[b]) for x,y in zip(vals[a],vals[b]))/(n-1) for b in names] for a in names]
    return {"symbols":names,"observations":n,"means":means,"matrix":matrix,"series":vals}


def calculate(action,data):
    if not isinstance(data,dict):raise CalculationError("Provide a JSON object of input values.")
    if action=="black_scholes":
        return black_scholes(**{k:data.get(k) for k in ("spot","strike","days","volatility","rate","dividend_yield")})
    if action=="implied_volatility":
        return implied_volatility(**{k:data.get(k) for k in ("market_price","option_type","spot","strike","days","rate","dividend_yield")})
    if action=="payoff":return payoff(data.get("legs"),data.get("low"),data.get("high"),data.get("step"))
    if action=="comparison":
        option_type=data.get("option_type")
        if option_type not in ("call","put"):
            raise CalculationError("Option type must be call or put.")
        contract=data.get("contract_id")
        if not isinstance(contract,str) or not contract.strip() or len(contract)>100:
            raise CalculationError("Provide the observed contract identifier (ticker, expiration and option type).")
        model=black_scholes(**{k:data.get(k) for k in ("spot","strike","days","volatility","rate","dividend_yield")})
        result=price_comparison(model[option_type],data.get("market_price"))
        result.update({"contract_id":contract.strip(),"option_type":option_type,"model_inputs":model["inputs"]})
        return result
    if action=="npv":return npv(data.get("cash_flows"),data.get("rate"))
    if action=="irr":return irr(data.get("cash_flows"))
    if action=="covariance":return sample_covariance(data.get("series"))
    raise CalculationError("Unknown calculation.")
