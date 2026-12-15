"""Step 1 (analysis A): list prices and commitment discounts from the AWS Price List bulk files (us-east-1).

Writes data/derived/aws_prices.csv (one row per instance type x product) and output/s1_aws_discounts.json.
Filters: Linux/UNIX without pre-installed software (operation "RunInstances"), shared tenancy
(usage type "BoxUsage:<type>"), capacity status "Used", AWS Region location.
"""
import csv
import gzip
import json
from collections import defaultdict

import numpy as np
import pandas as pd

from common import RAW, DERIVED, OUT, CONFIG, check_ri_components, write_json

TYPES = CONFIG["instance_types"]
HOURS = {"1yr": 8760, "3yr": 26280}

ec2_file = RAW / "aws_price_list" / f"ec2_us-east-1_{CONFIG['ec2_offer_version']}.csv.gz"
sp_file = RAW / "aws_price_list" / f"computesp_us-east-1_{CONFIG['savings_plan_offer_version']}.csv.gz"


def rows(path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for _ in range(5):
            next(f)
        yield from csv.DictReader(f)


# --- EC2 on-demand and Reserved Instances --------------------------------------------------------------------
od = defaultdict(list)
ri = defaultdict(dict)  # (type, length, option, class) -> {"Hrs": x, "Quantity": y}
for r in rows(ec2_file):
    t = r["Instance Type"]
    if t not in TYPES:
        continue
    if not (r["operation"] == "RunInstances" and r["usageType"] == f"BoxUsage:{t}" and r["Tenancy"] == "Shared"
            and r["CapacityStatus"] == "Used" and r["Location Type"] == "AWS Region"):
        continue
    if r["TermType"] == "OnDemand" and r["Unit"] == "Hrs":
        od[t].append(float(r["PricePerUnit"]))
    elif r["TermType"] == "Reserved":
        key = (t, r["LeaseContractLength"], r["PurchaseOption"], r["OfferingClass"])
        value = float(r["PricePerUnit"])
        if r["Unit"] in ri[key] and ri[key][r["Unit"]] != value:
            raise ValueError(f"Conflicting RI prices for {key}, {r['Unit']}")
        ri[key][r["Unit"]] = value
        ri[key]["vcpu"] = int(r["vCPU"])

meta = {}
for t in TYPES:
    vals = sorted(set(od[t]))
    if len(vals) != 1:
        raise ValueError(f"Expected one on-demand price for {t}, found {vals}")
    meta[t] = vals[0]
check_ri_components(ri)

# --- Compute Savings Plans -----------------------------------------------------------------------------------
sp = defaultdict(list)
for r in rows(sp_file):
    t = r["DiscountedInstanceType"]
    if t not in TYPES:
        continue
    if r["DiscountedUsageType"] != f"BoxUsage:{t}" or r["DiscountedOperation"] != "RunInstances":
        continue
    fam = {"ComputeSavingsPlans": "Compute Savings Plan", "EC2InstanceSavingsPlans": "EC2 Instance Savings Plan"}
    sp[(t, fam[r["Product Family"]], r["LeaseContractLength"] + "yr", r["PurchaseOption"])].append(
        float(r["DiscountedRate"]))

out = []
for t in TYPES:
    p = meta[t]
    for (tt, length, option, klass), v in sorted(ri.items()):
        if tt != t:
            continue
        eff = v["Hrs"] + v.get("Quantity", 0.0) / HOURS[length]  # components checked above
        out.append(dict(instance_type=t, on_demand=p, product=f"RI {klass}", term=length, purchase_option=option,
                        hourly_fee=v["Hrs"], upfront_fee=v.get("Quantity", 0.0),
                        effective_hourly=eff, discount=1 - eff / p))
    for (tt, product, length, option), v in sorted(sp.items()):
        if tt != t:
            continue
        vals = sorted(set(v))
        if len(vals) != 1:
            raise ValueError(f"Expected one Savings Plan rate for {(tt, product, length, option)}, found {vals}")
        out.append(dict(instance_type=t, on_demand=p, product=product, term=length,
                        purchase_option=option, hourly_fee=vals[0], upfront_fee=np.nan, effective_hourly=vals[0],
                        discount=1 - vals[0] / p))

df = pd.DataFrame(out)
keys = ["instance_type", "product", "term", "purchase_option"]
expected = pd.MultiIndex.from_product([
    TYPES, ["Compute Savings Plan", "EC2 Instance Savings Plan", "RI standard", "RI convertible"],
    list(HOURS), ["No Upfront", "Partial Upfront", "All Upfront"]], names=keys)
observed = pd.MultiIndex.from_frame(df[keys])
if not observed.is_unique or len(expected.difference(observed)) or len(observed.difference(expected)):
    raise ValueError("Unexpected product coverage in the price calibration")
if not np.isfinite(df[["on_demand", "effective_hourly", "discount"]].to_numpy()).all():
    raise ValueError("Nonfinite calibration price or discount")
df.to_csv(DERIVED / "aws_prices.csv", index=False)

sp_nu = df[(df["product"] == "Compute Savings Plan") & (df.purchase_option == "No Upfront")]
summary = {
    "source": {"ec2": ec2_file.name, "savings_plan": sp_file.name},
    "n_rows": len(df),
    "on_demand_per_hour": meta,
    "d_1y": float(sp_nu[sp_nu.term == "1yr"].discount.median()),
    "d_3y": float(sp_nu[sp_nu.term == "3yr"].discount.median()),
    "range_by_product": df.groupby(["product", "term", "purchase_option"]).discount.agg(["min", "median", "max"])
    .round(4).reset_index().to_dict(orient="records"),
}
write_json(summary, OUT / "s1_aws_discounts.json")
print(json.dumps({k: summary[k] for k in ["n_rows", "on_demand_per_hour", "d_1y", "d_3y"]}, indent=2))
print(pd.DataFrame(summary["range_by_product"]).to_string())
