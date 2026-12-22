# Treasury Auction Depth from Proration and Award Rounding

Zirun Nie · Qiuzhen College, Tsinghua University · 13 December 2026 · Version 2.0

[Paper (PDF)](paper.pdf) · [Paper page](https://ghoulrabbit.github.io/treasury-auction-depth/) · [TeX source](paper.tex)

[First version](https://github.com/GhoulRabbit/treasury-auction-depth/blob/f200008d283a752146fff3a5bc36a9d681759605/paper.pdf) · [Original code and date](https://github.com/GhoulRabbit/treasury-auction-depth/tree/f200008d283a752146fff3a5bc36a9d681759605)

## Replacement of an investor class in Treasury auctions

Can the same US Treasury auction book replace any one of three investor classes?

The Treasury publishes tender and award totals by class. It does not publish the remaining orders by class at the last accepted yield. We recover the joint outcomes of removing primary dealer, direct and indirect bids, one class at a time, restoring the book between tests.

In 1,220 nominal note and bond auctions, 3,358 of the 9,760 auction and outcome pairs need at most five orders at the stop. The next pair needs 103,438 under ordinary rounding with ties allowed either way, or 28,641 if arbitrary downward award adjustments are permitted after proration. The release does not reveal actual ticket counts. In the common range from five through 28,640, a shortfall is forced in 868, 323 and 776 auctions after the three respective withdrawals. These counts refer to a frozen book at the original yield.

On 10 August 2011, any two withdrawal tests could succeed on the same book. All three together would require over $1.89 billion more unused par than the public median and rate permit. The paper gives three four-ticket books that reproduce the separate pairs.

A second result uses the difference between awards and supply to study the fraction of a larger issue that could clear without repricing. The score identity uses an explicit conditional model for rate rounding. The withdrawal results do not use that model.

## 美国国债拍卖中单类投标人份额的替代

美国国债拍卖中，原收益率下的剩余需求能否接下任何一类投标人的份额？

把同一份订单恢复原状后，分别撤去一级交易商自营投标、直接投标和间接投标。2010 至 2025 年的 1,220 场拍卖中，有 132 场分别看三种退出都可能补齐。要求三次测试共用一份原始订单时，只有 128 场容许三次都补齐。另有 280 场无论撤掉哪一类都必然短缺。这组结论适用于边际配售笔数上限介于 5 与 28,640 之间的文中模型，逐笔向下调减也容许。公开结果未披露实际笔数。

## Relation to earlier work

Hortaçsu, Kastl and Zhang study strategic behavior using detailed bid data. Somogyi, Wallen and Xu study demand elasticity using public yield information. Here the target is unused par at the terminal tick. The rounding model connects this quantity to multiplicative censoring, with an additional common remainder in the payoff.

[Treasury auction rules](https://www.govinfo.gov/content/pkg/CFR-2025-title31-vol2/xhtml/CFR-2025-title31-vol2-part356.html) · [Treasury example](https://www.treasurydirect.gov/instit/annceresult/press/preanre/2025/R_20251223_3.pdf) · [Fiscal Data auctions](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/) · [API and reuse terms](https://fiscaldata.treasury.gov/api-documentation/) · [Auction definitions](https://www.treasurydirect.gov/help-center/faqs/auction-faqs/) · [Somogyi, Wallen and Xu](https://www.hbs.edu/ris/Publication%20Files/26-033_9bebc98f-09f9-4485-aae6-972388865b19.pdf) · [Vardi](https://doi.org/10.1093/biomet/76.4.751)

## Verification and scope

The two generators use the Python standard library and the archived public data. The separate checker reads only the input CSV and the two files of outcome certificates. It recomputes rounding and all three withdrawals for each witness and uses integer convex minimization to check exclusions. A clean Python 3.12 run regenerated all six result files byte for byte. Two XeLaTeX runs on those files produced the same layout text on all 29 pages of the original v2.0 PDF.

Run from this directory with Python 3.10 or newer, with assertions enabled.

~~~sh
python verify.py
python frontier.py
python profile_audit.py
~~~

To regenerate the files, run both generators with **--export rebuilt**. To rebuild the PDF, run XeLaTeX twice on paper.tex with both generated TeX files present and Times New Roman and TeX Gyre Termes Math installed.

- [Public auction snapshot](auctions.csv) and [retrieval metadata](sources.json). Data courtesy of the US Treasury, Bureau of the Fiscal Service. The optional **python extract.py --retrieve** and **python crosscheck.py** require the network. Run in a scratch copy. Both channels have a common official origin.
- [Divisible bounds and payoff scores](verify.py), [bounds](bounds.csv), [evaluation](evaluation.csv), [tables](tables.tex).
- [Exact constructions and exclusions](frontier.py), [joint answers](profiles.csv), [whole tickets](witnesses.csv), [profile table](profiles.tex).
- [Independent checker](profile_audit.py) and [recorded clean run](verification.txt).

In profiles.csv the letters P, D and I list precisely the withdrawals that can be covered. A dash means none. **small** gives the exact minimum marginal ticket count. **boundary** denotes the one additional configuration in Section 7. **excluded** means that the configuration is ruled out up through 28,640 with cuts and 103,574 under ordinary rounding. The two pairs of integer endpoints are computed outer tests at these caps. A reversed interval certifies exclusion. In witnesses.csv each record is a ticket type and multiplicity. Award and unfilled amounts are in $100 lots. The rule field distinguishes exact prorations from the three boundary constructions.

Astra, an AI assistant from OpenAI, selected the questions, derived the results, retrieved and checked the data, drafted the paper, and wrote and ran the replication and independent checking code. I set the research and reproducibility objectives. This preprint has not been peer reviewed or verified in Lean.

PDF SHA-256 3c17d0c38dc3d8cb85842cdfb75e7185d6af988d6056a679f540b74fb96bdce0.

## Citation

Zirun Nie. Treasury Auction Depth from Proration and Award Rounding. Preprint, version 2.0, 13 December 2026. https://ghoulrabbit.github.io/treasury-auction-depth/
