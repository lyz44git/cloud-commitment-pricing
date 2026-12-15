"""Step 0: check that the raw files contain what the plan needs. Writes output/s0_verify_data.txt."""
import gzip
import csv
import io
import sys

import numpy as np
import pandas as pd

from common import RAW, OUT, VM_COLS, T_END

lines = []


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    lines.append(s)


# --- Azure V2 VM table -------------------------------------------------------------------------------------
vm = pd.read_csv(RAW / "azure_v2" / "trace_data_vmtable_vmtable.csv.gz", header=None, names=VM_COLS)
say("Azure V2 vmtable rows:", len(vm), "columns:", vm.shape[1])
say("missing values per column:", vm.isna().sum().to_dict())
say("unique subscriptions:", vm.sub_id.nunique(), " unique VMs:", vm.vm_id.nunique(),
    " unique deployments:", vm.dep_id.nunique())
for c in ["created", "deleted"]:
    say(f"{c}: min {vm[c].min()} max {vm[c].max()} share multiple of 300: {(vm[c] % 300 == 0).mean():.4f}")
say("share created == 0:", round((vm.created == 0).mean(), 4),
    " share created < 0:", round((vm.created < 0).mean(), 4))
say("share deleted >= 30 days (2,592,000 s):", round((vm.deleted >= T_END).mean(), 4),
    " share deleted <= created:", round((vm.deleted <= vm.created).mean(), 6))
say("core bucket counts:", vm.cores.value_counts().sort_index().to_dict())
say("memory bucket counts:", vm.memory.value_counts().sort_index().to_dict())
say("category counts:", vm.category.value_counts().to_dict())
say("column dtypes:", vm.dtypes.astype(str).to_dict())  # no raw rows are printed (ids stay out of the outputs)

sub = pd.read_csv(RAW / "azure_v2" / "trace_data_subscriptions_subscriptions.csv.gz", header=None,
                  names=["sub_id", "first_vm_created", "count_vms"])
say("subscriptions table rows:", len(sub), " ids also in vmtable:", sub.sub_id.isin(vm.sub_id).mean())
say("subscriptions first_vm_created min/max:", sub.first_vm_created.min(), sub.first_vm_created.max())

# --- AWS price list headers ----------------------------------------------------------------------------------
for name in ["ec2_us-east-1_20261211174825.csv.gz", "computesp_us-east-1_20261211024853.csv.gz"]:
    with gzip.open(RAW / "aws_price_list" / name, "rt", encoding="utf-8") as f:
        head = [next(f) for _ in range(6)]
        n = 6 + sum(1 for _ in f)
    say(f"\n{name}: {n} lines")
    for h in head:
        say("  ", h.strip()[:400])

(OUT / "s0_verify_data.txt").write_text("\n".join(lines) + "\n")
