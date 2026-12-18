# Food Delivery Unit Economics Simulator

An independent portfolio project by Irfanuddin Syed. It has no affiliation with talabat or Delivery Hero.

## Business question

Can a marketplace cover its monthly operating costs when each completed order earns a commission and delivery fee? The Python engine links basket size, merchant commission, fulfillment, payments and promotions to contribution and break-even volume.

## Method

All nine drivers in [the base configuration](config/assumptions.json) are hypothetical. One month has 100,000 completed orders with an AED 65 food basket, 25% restaurant commission and AED 7 delivery fee. Delivery, platform-funded promotions and other variable costs are AED 12, AED 4 and AED 1 per order. Payment processing is modeled at 2.5% of the food basket. Fixed costs are AED 500,000 per month.

| Metric | Calculation |
| --- | --- |
| GMV | Food basket × completed orders |
| Platform revenue per order | Basket × commission rate + customer delivery fee |
| Variable cost per order | Delivery + platform promotion + basket × processing rate + other variable cost |
| Contribution per order | Platform revenue per order − variable cost per order |
| Monthly operating profit | Contribution per order × completed orders − monthly fixed costs |
| Contribution and operating margins | Contribution / platform revenue and operating profit / platform revenue, respectively, using amounts for the same period |
| Break-even orders | Round fixed costs / positive unit contribution up to a whole order |
| Maximum break-even promotion | Revenue per order − non-promotional variable costs per order − fixed costs / orders |
| Required commission | (Variable cost per order + fixed costs / orders − delivery fee) / basket |

GMV excludes the customer delivery fee. Only the commission on merchant sales enters platform revenue, so merchant payouts require no further deduction. The simplified P&L excludes taxes. Volume and unit economics are independent inputs; the model assumes no demand or retention response.

## Base results

The base run writes decimal-valued metrics to `outputs/base_metrics.json`. At AED 6,500,000 monthly GMV, the platform earns AED 2,325,000 revenue and incurs AED 1,862,500 variable costs. Each order contributes AED 4.625 on AED 23.25 revenue, a 19.89% contribution margin. Monthly contribution of AED 462,500 leaves a **monthly operating loss of AED 37,500** after fixed costs.

At unchanged unit economics, **108,109 completed orders** cover fixed costs. At the configured volume, the break-even promotion is AED 3.625 per order, or the break-even commission is approximately 25.576923% if only commission changes. The revenue-to-GMV ratio is 35.77% because platform revenue includes delivery fees.

### Boundary cases

Undefined ratios are returned as JSON null. Zero orders still incur fixed costs and leave per-order promotion and commission thresholds undefined. At zero basket value, a commission rate cannot change revenue. With positive fixed costs and nonpositive unit contribution, the volume threshold is “Not achievable”. With zero fixed costs the minimum break-even volume is zero, including when taking additional orders would generate losses. Negative promotion ceilings and commission thresholds outside 0–100% retain their calculated values with explanatory notes.

## Run on Windows

From the repository root with Python 3.12.x available:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.unit_economics
.\.venv\Scripts\python.exe -m pytest -v
```

The model and tests run offline after installation. To retrieve the original public reports separately:

```powershell
.\.venv\Scripts\python.exe scripts\download_sources.py
```

## Structure and sources

- `config/` contains the hypothetical assumptions. `src/unit_economics.py` validates the inputs and calculates the monthly model.
- `tests/` checks arithmetic, boundary conditions, and downloader behavior.
- `scripts/` retrieves public disclosures into the Git-ignored `data/raw/` directory.
- `benchmarks/` contains the attributed CSV and [source guide](benchmarks/sources.md). Corporate benchmarks retain their reported USD or EUR units. None set the AED model drivers.

Source code is licensed under the [MIT License](LICENSE).
