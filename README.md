# Who would you call if you only had 500 calls?

I ranked 7,043 telecom customers by their risk of leaving. **391 of the first 500 had left.** That sounded promising until I tried a rule a retention team could use without a model.

I started with customers on month-to-month fibre plans and picked the 500 who’d signed up most recently. That list included **379 customers who left**. With the same 500 calls, the model identified 12 more people who’d left.

![Power BI comparison of three 500-call lists](docs/Overview.png)

[View all four Power BI pages](docs/Retention.pdf)

## Would I use the model?

I’d test it against the fibre rule first. The lists [had 287 customers in common](results/overlap.csv). Switching to the model would change 213 of the calls. Of the customers only the model picked, 151 left. Of those only the rule picked, 139 left.

That’s a small difference for a team taking on the work of maintaining a model. I also had the benefit of hindsight. I tried the fibre rule after seeing that 491 of the model’s first 500 customers had fibre service and all 500 had monthly contracts. I’d fix both approaches in advance and compare them on a later group.

I compared logistic regression and random forests across five test groups. Each customer’s score came from a model trained without their record. I chose models and cutoffs for broad coverage, then checked how well the scores ranked customers under a 500-call limit. [How I tested the models](docs/REBUILD.md)

## What a 500-call limit leaves out

Of the 1,869 customers who left, **1,478 fell outside the first 500**. If the team wanted to reach more of them, how much work would that take?

| Approach | Accounts to review | Left | Stayed | Share of all departures found |
|---|---:|---:|---:|---:|
| First 500 by score | 500 | 391 | 109 | 20.9% |
| Broader review | 2,852 | 1,479 | 1,373 | 79.1% |

For the broader review I aimed to identify 80% of departures during training. Each training group produced its own cutoff, so the flagged list differs from simply taking the highest 2,852 scores. [Compare other workloads](results/workload.csv).

## Would a call make a difference?

The sample tells me who left. It can’t tell me who would have stayed after a call. I’d randomly offer a service review to some eligible customers and keep usual support for the others. I’d compare cancellations, complaints and the cost per additional customer retained before expanding outreach.

## Try the filters

On **500 calls**, choose DSL. Just nine of the 500 had DSL, and seven of those nine left. Changing the filter shows who made the original list. It doesn’t pick a new set of 500.

On **Broader review**, switch between contracts. The overall 79.1% hides a gap that would change where I’d rely on the model.

| Contract | Departures identified | Total departures | Share found |
|---|---:|---:|---:|
| Month-to-month | 1,450 | 1,655 | 87.6% |
| One year | 29 | 166 | 17.5% |
| Two years | 0 | 48 | 0.0% |

I’d investigate the missed departures on longer contracts before using this approach across the business.

## Explore the analysis

- **Power BI Desktop** — Download the full repository, open [Retention.pbip](powerbi/Retention.pbip) and choose **Home → Refresh**. The data is embedded. Use the filters on the first three pages to explore the results. The cards update for your selection. The benchmark on page one always compares three complete lists of 500.
- **Methods** — [Rebuild and check the results](docs/REBUILD.md) or inspect [the scoring code](analysis.py) and [selection rules](workload.py).
- **Source** — [IBM Telco Customer Churn](https://github.com/IBM/telco-customer-churn-on-icp4d/blob/master/data/Telco-Customer-Churn.csv). These are sample records for analysis only.
- **Earlier work** — The [original notebooks and dashboard](https://github.com/NK05/churn-analysis-powerbi/tree/9cf827d) document my first approach.

Nakai Mashamba
