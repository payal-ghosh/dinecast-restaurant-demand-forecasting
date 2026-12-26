# Model card

**Use:** a planning aid for daily portions, by outlet and item, seven days ahead. A person decides what to prepare. It must not place purchase orders.

**Data:** synthetic orders for two outlets and three items over 140 days. See [DATA_PROVENANCE.md](DATA_PROVENANCE.md).

**Methods:** same weekday last week, and one pooled random forest (200 trees, at least 3 rows per leaf, half the features per split, seed 42). The settings were fixed in advance and not tuned.

**Inputs at the forecast date:** units on that day, 6 days before and 13 days before; 7-day and 28-day means ending that day; target weekday; days ahead; series.

**Leakage checks:** tests replace every value after the cutoff and confirm identical predictions, and confirm that no training label is dated after the cutoff. Encoders are fitted inside each fold.

## Synthetic demo results

Run `run_f86b66fb7184`. Forecast errors are in portions.

| Period | Method | Rows | MAE | RMSE | WAPE |
|---|---|---|---|---|---|
| Validation, 23 Apr to 13 May 2026 | Random forest | 126 | 5.743 | 7.777 | 20.89% |
| Validation | Same weekday last week | 126 | 6.984 | 9.310 | 25.40% |
| Final week, 14 to 20 May 2026 | Random forest | 42 | 5.007 | 6.222 | 18.88% |
| Final week | Same weekday last week | 42 | 5.310 | 6.947 | 20.02% |

By series, the forest's validation WAPE ranged from 17.43% (OUT-B dal-tadka) to 27.39% (OUT-B paneer-roll, the smallest seller). Its advantage was smallest for OUT-A biryani (MAE 10.117 against 10.238).

## Limits

The generator uses a fixed weekday pattern with random noise. Real orders have trends, holidays and stockouts that this data lacks. One holdout week is a small sample. The baseline repeats a closure as zero the following week. Closures missing from the calendar are scored as ordinary misses, because the model could not have known about them.
