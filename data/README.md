# Data

Raw files are read-only and are not redistributed. Download them into `data/raw/` as below. All files were
retrieved on 2026-12-13.

## Azure Public Dataset V2 (VM trace, 2019)

Source: https://github.com/Azure/AzurePublicDataset (description in `AzurePublicDatasetV2.md`; file links in
`AzurePublicDatasetLinksV2.txt`). License: Creative Commons Attribution 4.0 International (the repository's
`LICENSE`, copied to `data/raw/azure_v2/LICENSE_CC-BY-4.0.txt`). The maintainers ask users to cite
[Cortez et al. (2017)](https://doi.org/10.1145/3132747.3132772). The trace is a representative subset of Microsoft's first-party (internal) VM workload in one Azure region
over 30 consecutive days. Subscription, deployment and VM IDs are encrypted.

Base URL: `https://github.com/Azure/AzurePublicDataset/releases/download/dataset-v2/`

| File (in `data/raw/azure_v2/`) | Bytes | SHA-256 |
|---|---|---|
| `trace_data_vmtable_vmtable.csv.gz` | 437,594,496 | `e8c9a0ab0e06b4322747147b49f8b44c07cf017327a150a92b6fb95aab8de3e5` |
| `trace_data_subscriptions_subscriptions.csv.gz` | 351,674 | `9219411b04c74afad124a85bef78e8c30f6f9f95bc80440846c1c9cf222fc0b6` |
| `trace_data_deployments_deployments.csv.gz` | 2,022,207 | `d72da5cecc81f9a2cc6eadf1a0cbcfc216c6e74716a190e99f8c311c7ad35049` |
| `schema.csv` | 1,485 | `638f5ed7792e9a3bb7e04120d92e4164c20e17adff34a84ff5b996adcbd6c518` |
| `azure2019_data_cores.txt`, `_memory.txt`, `_category.txt` | < 100 each | see `data/raw/azure_v2/SHA256SUMS` |

The analysis uses the VM table; the structure check (`code/s0_verify_data.py`) also reads the subscriptions table.
The other files were saved for reference. The 195 files of 5-minute CPU readings (156 GB compressed) are unnecessary
because commitments are billed on allocated capacity regardless of CPU utilization.

```bash
mkdir -p data/raw/azure_v2 data/raw/aws_price_list
A=https://github.com/Azure/AzurePublicDataset/releases/download/dataset-v2
for f in trace_data_vmtable_vmtable.csv.gz trace_data_subscriptions_subscriptions.csv.gz; do
  curl -sL "$A/$f" -o "data/raw/azure_v2/$f"
done
shasum -a 256 data/raw/azure_v2/*.csv.gz   # compare with the table above
```

## AWS Price List bulk files (us-east-1)

Source: AWS Price List bulk API, `https://pricing.us-east-1.amazonaws.com`. The files carry AWS's disclaimer
("This pricing list is for informational purposes only...") and no open license. This project derives a table of
192 list prices for eight instance types (`data/derived/aws_prices.csv`) and cites the version used. The CSVs were
gzipped on download; the SHA-256 refers to the uncompressed CSV as served. Each hash matches the `.csv.sha256`
file saved beside the download.

| File (in `data/raw/aws_price_list/`) | URL path | Served bytes | SHA-256 of served CSV |
|---|---|---|---|
| `ec2_us-east-1_20261211174825.csv.gz` | `/offers/v1.0/aws/AmazonEC2/20261211174825/us-east-1/index.csv` | 303,844,990 | `a00702e761b209c73aec41f76f3071fdbd8051daad67d7767ad916305abdaca6` |
| `computesp_us-east-1_20261211024853.csv.gz` | `/savingsPlan/v1.0/aws/AWSComputeSavingsPlan/20261211024853/us-east-1/index.csv` | 315,216,492 | `d11f8c0b54f08b67550b37a7124cb96d86d3d7335e357cba20d8826aabf7a961` |

The current version of each file is listed in the region index files `ec2_region_index.json` and
`sp_region_index.json` (also saved). Later versions will carry different prices; to reproduce the numbers here,
use the versions above.

```bash
B=https://pricing.us-east-1.amazonaws.com
curl -sL "$B/offers/v1.0/aws/AmazonEC2/20261211174825/us-east-1/index.csv" | gzip > data/raw/aws_price_list/ec2_us-east-1_20261211174825.csv.gz
curl -sL "$B/savingsPlan/v1.0/aws/AWSComputeSavingsPlan/20261211024853/us-east-1/index.csv" | gzip > data/raw/aws_price_list/computesp_us-east-1_20261211024853.csv.gz
for f in data/raw/aws_price_list/*.csv.gz; do echo "$(gunzip -c "$f" | shasum -a 256 | cut -c1-64)  $f"; done   # compare with the table above
```

## Derived files (written by the code)

| File | Contents |
|---|---|
| `data/derived/aws_prices.csv` | on-demand and committed hourly rates and discounts, 8 types x products x terms x payment options |
| `data/derived/usage_hourly.npy` | 6,687 x 719 matrix of hourly vCPUs in use per subscription |
| `data/derived/subscriptions.csv` | per-subscription size, idle share, CV, base-load ratio, size decile, dominant VM category |
| `data/derived/per_sub_reference.csv` | per-subscription commitment, saving and coverage at the two reference discounts |
| `data/derived/subscription_ids.csv` | the trace's encrypted subscription id for each row index; written locally, not in the repository |

The derived tables identify subscriptions by a row index (`sub_idx`), not by the trace's ids. `usage_hourly.npy`
(19 MB) is not in the repository either; `code/s2_usage_panel.py` rebuilds it from the VM table.
