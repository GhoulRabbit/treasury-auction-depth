# Treasury Auction Depth from Proration and Award Rounding

Zirun Nie · Qiuzhen College, Tsinghua University · 13 December 2026 · Version 1.0

[Paper (PDF)](paper.pdf) · [Paper page](https://ghoulrabbit.github.io/treasury-auction-depth/) · [TeX source](paper.tex)

## Can the remaining bidders fill a Treasury auction at the original yield if one class withdraws?

Public tender totals alone miss many certified shortfalls. In 1,220 regular US nominal note and bond auctions, a frozen-book test identifies 854 shortfalls on removing primary dealer orders, 302 for direct bidders and 706 for indirect bidders. All-yield tender totals identify 707, zero and zero.

The paper projects the allocation restrictions onto the unfilled quantities at the stop. The resulting box with an aggregate ceiling is sharp in a divisible-ticket relaxation. For ticketed books meeting the accounting assumptions the test is one-sided. It does not model how people would rebid.

A second result uses the small excess of actual awards over supply. An explicit bounded score measures the expected share of an extra issue that would be covered, under a stated model of the location within a rounding cell. The paper reports sensitivity to award adjustments and discretization.

## 美国国债拍卖中一类投标人退出后，剩余需求能按原收益率接下发行量吗？

固定其余报价，在 2010 至 2025 年的 1,220 场常规固定利率名义附息国债拍卖里，间接投标全部退出后，单看总申购量找不到确定的短缺。利用逐笔最低配售额、收益率分位数与比例向上取整规则，在文中列出的配售条件下，至少 706 场会有缺口。另用超额配售的尾数构造条件估计，区分规则给出的界和依赖额外假设的结果。

## Relation to earlier work

Hortaçsu, Kastl and Zhang study strategic behavior using detailed bid data. Somogyi, Wallen and Xu study demand elasticity using public yield information. Here the target is unused par at the terminal tick. The rounding model connects this quantity to multiplicative censoring, with an additional common remainder in the payoff.

[Treasury auction rules](https://www.govinfo.gov/content/pkg/CFR-2025-title31-vol2/xhtml/CFR-2025-title31-vol2-part356.html) · [Treasury example](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2025/R_20251223_3.pdf) · [Fiscal Data auctions](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/) · [API and reuse terms](https://fiscaldata.treasury.gov/api-documentation/) · [Auction definitions](https://www.treasurydirect.gov/help-center/faqs/auction-faqs/) · [Somogyi, Wallen and Xu](https://www.hbs.edu/ris/Publication%20Files/26-033_9bebc98f-09f9-4485-aae6-972388865b19.pdf) · [Vardi](https://doi.org/10.1093/biomet/76.4.751)

## Verification and scope

Data courtesy of the US Treasury, Bureau of the Fiscal Service. auctions.csv contains a public Fiscal Data extract. sources.json records the retrieval URLs, hashes, inclusion rules and two excluded contingency operations. The 26,840 field and accounting comparisons with TreasuryDirect agreed. The optional commands python extract.py --retrieve and python crosscheck.py need network access. Run the latter in a scratch directory to cache the annual TreasuryDirect responses. The local replication regenerates bounds.csv, evaluation.csv and tables.tex, including the plotted coordinates. Use python verify.py --export rebuilt for fresh copies. Repeated in a clean Python 3.12 environment with no site packages. Checks include 6,127 small auction configurations, projection witnesses, vertex comparisons and 1,450 exact payoff integrals.

Run `python verify.py` with Python 3.10 or later with its standard library. [Verification code](verify.py) · [Recorded output](verification.txt). To build the paper, run XeLaTeX twice on `paper.tex` with Times New Roman and TeX Gyre Termes Math installed.

Astra, the OpenAI Codex assistant, selected the question, developed the methodology and proofs, retrieved and checked the data, wrote the paper and replication software and ran the checks. The author set the research and reproducibility objectives. This is a research preprint without peer review or Lean verification.

PDF SHA-256 `0901e24c7faf92ed8851cec0e831fae1f75b9585c442c8dfd39c71f7ec7beea8`.

## Citation

Zirun Nie. Treasury Auction Depth from Proration and Award Rounding. Preprint, version 1.0, 13 December 2026. https://ghoulrabbit.github.io/treasury-auction-depth/
