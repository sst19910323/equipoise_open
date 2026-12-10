# Equipoise: Theory & Formulas

[中文版](theory-and-formulas.zh-CN.md) · [Back to the project](../README.md)

**From evidence to a probability distribution, from a distribution to an action—and back to evidence.**

This handbook explains what each layer is for, how its main formulas work, and how to read the result. It follows the main project's December 2, 2026 handbook, with mathematical clarifications and a public reading path added on December 4 and a December 10 update on action cards and opening-distribution drills. The [public code snapshot](source-snapshot.md) is dated November 26; later mechanisms and research proposals are identified below.

## 1. The map: six layers, one decision chain

Imagine a company raises its earnings guidance. The interesting question is not simply whether the news is good. How much was already expected? Which outcomes remain possible? Would acting now improve on holding, after uncertainty and costs?

| Layer | Question | Result |
| --- | --- | --- |
| Evidence & scale | What happened, and what counts as a large move? | Frozen evidence, volatility and cost references |
| Debate & synthesis | Which claims survive scrutiny? | Two revised scenario trees and their mixture |
| Pricing & reference points | What does the distribution add beyond a simple baseline? | A forecast that can be compared with alternatives |
| Utility & action | Is an action worth its risk and friction? | A direction and a standardized participation size |
| Drills & postcheck | Does the mechanism help on unseen outcomes? | Forecast scores, controls and repeatability checks |
| Portfolio boundary | What would this mean for a particular person? | A separate, holdings-aware downstream decision |

LLMs read evidence, connect mechanisms and make judgments. Code enforces probability bookkeeping and calculates scores, utility and sizes. A deterministic calculation makes a judgment traceable; it does not make its inputs correct.

The rules pair an explanation with a quantitative reference. Debaters need to understand the tool, its scope and its output; specialist agents and code can handle the detailed calculation. This is **thin yet sturdy**: broader coverage without requiring every agent to carry the entire machinery in its instructions.

## 2. Evidence & scale: give the argument a ruler

### A common horizon, different stocks

The default valuation horizon is $`T=15`$ trading sessions. The exported implementation uses a horizon-scale proxy:

```math
s_s=\frac{\mathrm{ATR\%}_{14,s}}{100}\sqrt{T}
```

Here $`s_s`$ is the scale for symbol $`s`$. A quoted ATR of 2.5 means 2.5%, so at 15 sessions the proxy is about 9.68%. The reference scale shared by the utility model is $`\sigma_{\mathrm{ref}}=0.08`$.

Square-root-of-time scaling is motivated by approximately additive return variance. **ATR is a range statistic, not a standard deviation.** This formula supplies a consistent proxy; it does not establish that the resulting number is a calibrated forecast volatility. Recent upstream research compares it with realized volatility and option-implied volatility.

### Friction should be visible

The single-side cost estimate is:

```math
c_{\mathrm{bps}}=b_{\mathrm{venue}}+b_{\mathrm{ADR}}+
k\frac{\mathrm{ATR\%}_{14}}{\sqrt{\mathrm{ADV}_{\mathrm{USD,M}}}}
```

The reference settings are 2 bp for US venues, 4 for Europe/Japan and 5 for Korea; ADRs add 3 bp; $`k=10`$. ADV is the 20-session median daily traded value in **millions of US dollars**. The volatility input here is the percentage number, such as 2.5, not 0.025. Convert the result to a decimal return with $`c=c_{\mathrm{bps}}/10{,}000`$.

For a non-ADR US stock with ATR 2.5% and ADV of USD 1 billion, the estimate is $`2+10\times2.5/\sqrt{1000}=2.79`$ bp. At ADV of USD 25 million, it becomes 7 bp. Less liquidity makes acting more expensive.

These coefficients are provisional. The inverse-square-root liquidity term is a project heuristic; it is not a complete market-impact model, since it contains no order-size or participation-rate input. Actual fills are needed to calibrate it.

### Evidence is allowed to change the question

The opening material is a starting point. During debate, a claim can lead to a **Task**, a neutral executor retrieves or computes the answer, and an **Evidence** record brings the result back into the hearing—even when it helps the requesting side's opponent. Debate both resolves disagreements and discovers missing research.

Historical analogues are supporting evidence, not automatic forecasts. Small conditional samples should be shrunk toward a broader reference and checked for incremental value. Downside risk is separately described as stable, forming, persisting or fading, with insufficient evidence allowed. Carrying an unresolved risk forward prompts another check; it does not predetermine the next verdict.

## 3. Debate & synthesis: preserve disagreement, constrain discretion

### Two cases, executable revisions

Zealot develops the optimistic case; Reaper tests its realism and the case for realizing gains or reducing exposure. Reaper is not required to be bearish. Both sides face the same evidence burden.

Each maintains a scenario tree whose leaves contain probabilities and terminal prices, plus paths where execution depends on them. Registered effects can move probability between nodes (`p_move`) or split a node into new paths (`split`). After adjudication, code replays the accepted effects to produce $`Z'`$ and $`R'`$, preserving total probability:

```math
\sum_i p_i=1
```

This makes revisions auditable. The arbiter cannot simply rewrite a debater's prices to obtain a preferred answer.

### Mix probabilities, not prices

The adopted forecast is a linear opinion pool, one of the distribution-combination methods studied by [Gneiting & Ranjan](https://arxiv.org/abs/1106.1638):

```math
A=wZ'+(1-w)R',\qquad 0\leq w\leq1
```

For any event $`B`$, its probability in the mixture lies between the two source probabilities:

```math
\min\{Z'(B),R'(B)\}\leq A(B)\leq\max\{Z'(B),R'(B)\}
```

Equal weighting, $`w=0.5`$, preserves both distributions. It does not average their prices into a single middle outcome: two peaks or a disputed tail can remain visible. The directional tilt $`t=2w-1`$ ranges from −1 to +1; the rule corpus requires named claim/evidence support when $`|t|>0.5`$.

The envelope constrains the mixture's probability assignments. It neither proves calibration nor bounds every nonlinear statistic, such as variance, between the two source values. Section 6 shows how both action cards now read the adopted distribution.

### What does the 0–100 score mean?

With terminal return $`r_i=P_{T,i}/P_0-1`$, define expected gains and losses:

```math
G=\sum_i p_i\max(r_i,0),\qquad
L=\sum_i p_i\max(-r_i,0)
```

```math
S_{\mathrm{ref}}=100\frac{G}{G+L}
```

This is a bounded transformation of the zero-threshold Omega ratio $`G/L`$. A score of 50 balances expected upside and downside magnitudes. **It is neither a 50% probability of rising nor a 50% portfolio allocation.** If all returns are zero, the implementation assigns 50 by convention.

For example, let $`Z'`$ put probabilities 0.55 / 0.30 / 0.15 on returns +10% / 0% / −10%, and $`R'`$ put 0.35 / 0.35 / 0.30 on +8% / −2% / −12%. Their scores are 78.6 and 39.4. An equal-weight mixture has expected return +1.25% and score 58.9; at $`w=0.65`$, the score becomes 64.7. Mix the distributions first, then derive the score.

## 4. Pricing: make the forecast earn its complexity

### A simple opponent

The December 2 upstream research uses a zero-drift, option-width normal distribution as a demanding machine baseline:

```math
R_T\sim\mathcal N(0,\sigma_T^2),\qquad
\sigma_T=\sigma_{\mathrm{IV,ATM}}\sqrt{T/252}
```

ATM IV is annualized, expressed as a decimal. At 32% IV and 15 sessions, the horizon width is about 7.81%. Where usable options are unavailable, realized-volatility and ATR alternatives need their own evaluation.

This bell is a convenient benchmark constructed from IV, **not the full option-implied distribution**. It omits smile/skew and imposes zero drift. Nor does option pricing automatically supply real-world outcome probabilities: risk premia and the distinction between pricing and physical probabilities still matter.

The November 26 public postcheck configuration uses an earlier **three-point ATR reference**, with probabilities 0.25 / 0.50 / 0.25 at −$`s_s`$ / 0 / +$`s_s`$. Do not confuse that distribution with a normal bell of standard deviation $`s_s`$: its own standard deviation is $`s_s/\sqrt{2}`$. The newer research baseline has not replaced this public configuration.

### Adjustments should earn their weight

An upstream research direction asks AI to report a justified change in center, width or shape relative to the baseline, including “no adjustment.” One possible combination is:

```math
F_{\mathrm{combined}}=(1-\lambda)F_{\mathrm{baseline}}+\lambda F_{\mathrm{adjusted}}
```

Starting with $`\lambda=0`$ leaves the baseline intact. Positive weight must be earned on held-out outcomes. This is an illustrative research formulation, not a claim that this combination pipeline ships in the public snapshot.

For a dated catalyst, such as an earnings release, a candidate representation is a conditional mixture:

```math
F_{\mathrm{event}}(r)=\sum_{m=1}^{M}q_m
\Phi\!\left(\frac{r-\delta_m}{\sigma_m}\right),\qquad
q_m\geq0,\quad\sum_mq_m=1
```

Here $`\Phi`$ is the standard normal CDF. The outcomes are mutually exclusive and collectively exhaustive; $`q_m`$ is an outcome probability, $`\delta_m`$ its conditional mean return and $`\sigma_m`$ its residual uncertainty. This separates an event hypothesis from ordinary price noise. It must also avoid counting event uncertainty twice when IV already reflects the catalyst. Catalyst mixtures and repeated-sample aggregation remain research directions requiring drills.

### An opening distribution under test

Earlier opening material supplied probabilities for five return buckets. Even after finding fresh evidence, debaters tended to shift only a little mass between buckets and leave the center near the current quote. The experimental opening removes those preset masses. Each side first states how much of each claim remains unpriced, then gives expected and counterfactual closes at session five and the terminal horizon before building its tree.

The first openings reflected the filed views in their trees, but fifteen-session centers remained near zero. On repeated runs some cases still changed short-term direction. The next checks compare each tree with its filed view and measure how often the action changes on cases with no new event. As of December 10 this design is in drills.

### A slower reference has a different job

A normalized-earnings valuation can provide longer-horizon context:

```math
V_{\mathrm{normal}}=\mathrm{EPS}_{\mathrm{normal}}\times
\mathrm{PE}_{\mathrm{reference}}
```

For cyclical firms, normalized earnings may use a representative through-cycle margin applied to current business scale. This can help explain a holding thesis, but is sensitive to cycle, capital structure and valuation assumptions. Upstream work keeps it as a descriptive slow reference; a discount to that estimate is not, by itself, a buy signal or a reliable ranking across companies.

## 5. Utility: translate uncertainty into a comparable action

### A neutral coordinate, not a personal portfolio

The dashboard defines a standardized neutral reference $`q=0.5`$:

```math
d=q-0.5\in[-0.5,0.5],\qquad x=2|d|\in[0,1]
```

Positive $`d`$ means adding exposure, negative $`d`$ reducing it, and zero holding. The displayed size $`x`$ measures participation in a standard unit. An $`x`$ of 0.2 does **not** instruct a reader to put 20% of their account into the stock.

For strategy $`\pi`$ and path $`i`$, risk-normalized net payoff is:

```math
W^*_{\pi,i}(d)=\frac{\sigma_{\mathrm{ref}}}{s_s}
\left[d\,r_{\pi,i}-n_{\mathrm{tx},i}|d|c\right]
```

The path return reflects the strategy's entry and exit. A filled action held to the valuation point normally incurs one transaction; a subsequent stop adds another; an unfilled action incurs none. The scale ratio lets different symbols share one utility ruler. Holding has zero incremental payoff in this coordinate, not zero real-world investment risk.

### Discount uncertain directional estimates

Before utility sizing on the tree-driven route, the implementation shifts filled path returns toward zero:

```math
\widetilde r_i=r_i-(1-\kappa)\bar r_{\mathrm{filled}},\qquad\kappa=0.33
```

The conditional mean becomes $`\kappa\bar r_{\mathrm{filled}}`$ while dispersion among filled paths is preserved. Unfilled paths stay at zero. Costs are then charged in the payoff calculation. The value 0.33 is a provisional confidence convention, not a measured universal reliability coefficient.

### Certainty equivalent: what certain payoff would feel equivalent?

The model uses exponential utility, with constant absolute risk aversion (CARA):

```math
\mathrm{CE}_{\pi}(d)=-\frac1\gamma
\log\left(\sum_i p_i\exp[-\gamma W^*_{\pi,i}(d)]\right)
```

Code maximizes CE over admissible sizes and compares candidate actions. Higher CE is better under this declared utility; larger $`\gamma`$ penalizes downside uncertainty more strongly.

The configured $`\gamma=6.25`$ has an interpretable anchor. In a fee-free normal-return example on the reference scale, a mean of 2% and standard deviation of 8% give:

```math
d^*=\frac{\mu}{\gamma\sigma^2}
=\frac{0.02}{6.25\times0.08^2}=0.5,\qquad x^*=1
```

This is a preference anchor before mean shrinkage, costs and later sizing adjustments. It is not a claim that those forecast moments will always produce a full-size live card.

For small risks, the second-order approximation is:

```math
\mathrm{CE}(d)\approx d\mu-\frac\gamma2d^2\sigma^2,
\qquad\mathrm{CE}(d^*)\approx\frac{\mu^2}{2\gamma\sigma^2}
```

It is exact for normally distributed linear payoffs without costs or binding constraints. The inverse-variance sizing resembles mean–variance and small-return Kelly reasoning, but exponential utility is not log utility: $`\gamma=6.25`$ does not generally make this system “one-sixth Kelly.” Also distinguish the signed coordinate $`d`$ from displayed size $`x=2|d|`$.

## 6. One scenario tree, two horizons

Suppose selling pressure lasts three sessions, but an order recovery lifts earnings expectations by session fifteen. The same tree can support a temporary reduction and a higher monthly target. The report keeps the narrative path so readers can see what is expected to change between those dates.

The December 9 `top_link` mechanism takes each path’s closing price at the same session and weights the resulting returns by probability. The **monthly card** uses terminal returns (normally session 15) to set a target in standard units, with 0.5 as neutral. The **short card** uses the horizon set at the end of round one (2–10 sessions, default 5). It can add or trim now and reverse that adjustment at the horizon close. If any positive-probability path lacks an explicitly supplied close for that session, the report can still show an estimated range, but the short card passes. The report also records when costs absorb the expected advantage.

### Why did the five-session card size too large?

The first implementation cancelled the horizon factor when normalizing payoffs. In a fee-free example below the size cap, the same edge measured in the asset’s own volatility produced roughly 1.73 times as much exposure at five sessions as at fifteen. The corrected rule takes the asset’s fifteen-session reference scale `s₁₅` and uses `sₕ = s₁₅ × √(h/15)` at session `h`. Utility scales payoffs by the fixed common reference divided by `sₕ`. Identical standardized return distributions then give equal sizes at zero cost. In practice the short card charges for entry and exit, while the monthly target incurs one transaction. [Calculation](../scripts/top_link.py) · [Worked regression cases](../scripts/test_top_link_ruler.py)

### Reading reports across versions

New sessions carry `odds.top_link` in their frozen settings. Its `ruler: own_sd` key identifies the corrected scale. Earlier top-link sessions retain their original arithmetic. On a new report, `short_horizon` gives the chosen horizon and reason, `short_view` gives direction, score and the 20th–80th percentile range of closes, and `execution_card.expiry_sessions` gives the duration of an active trade. The monthly target is `operation_simple.q_star`. The report expresses `mentality` as a weighted list. Historical reports may instead use the December 2 stance-driven simple card or the December 6 `complex_swing` five-session contract with profit and stop levels.

## 7. Drills & postcheck: make improvement observable

A **drill** freezes what could have been known at a historical date, runs the research process against that material, then examines outcomes kept outside the research agents' view. **Postcheck/BP** supplies scoring and statistics within that wider exercise. One successful report is not enough: compare a proposed change with a baseline on the same cases, repeat runs and test different market periods.

### Score the whole forecast

For predictive CDF $`F`$ and observed return $`y`$, the continuous ranked probability score is:

```math
\mathrm{CRPS}(F,y)=\int_{-\infty}^{\infty}
\left[F(z)-\mathbf1\{z\geq y\}\right]^2\,dz
```

Equivalently, with independent $`X,X'`$ drawn from $`F`$:

```math
\mathrm{CRPS}(F,y)=\mathbb E|X-y|-\tfrac12\mathbb E|X-X'|
```

Lower is better. Scores computed on decimal returns become basis points after multiplying by 10,000. Strict propriety means the true distribution minimizes **expected** score under the usual finite-moment conditions; a single realized score cannot prove a forecast was truthful or correct. See [Gneiting & Raftery (2007)](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf), using the loss orientation here (lower is better), rather than the paper's reward orientation.

Across the same evaluation cases, a relative skill score is:

```math
\mathrm{Skill}=1-
\frac{\overline{\mathrm{CRPS}}(A)}{\overline{\mathrm{CRPS}}(B)}
```

The baseline $`B`$ and sample must be named, and the denominator positive. Positive skill means improvement over that baseline. To isolate the arbiter's weighting contribution, compare the adopted mixture with an equal-weight mixture of the **same revised trees**:

```math
\Delta\mathrm{CRPS}=\mathrm{CRPS}(A_w)
-\mathrm{CRPS}(A_{0.5})
```

Negative values favor the chosen weight. This comparison does not measure the separate value of adjudication or research.

### Ask where the gain came from

| Check | What it reveals |
| --- | --- |
| Re-center the tree, then smooth its shape, then change its width | A sequential attribution of center, shape and scale effects; order matters |
| Check nominal 50% / 80% interval coverage | Whether uncertainty ranges cover outcomes at roughly the claimed rate |
| Repeat a frozen case independently | How much variation comes from the agents themselves |
| Compare within dates and account for market exposure | Whether apparent skill merely reflects a broad market move |
| Hold out calendar periods and remove each period in turn | Whether improvement depends on one regime |

The upstream handbook's central research lesson is that a plausible AI narrative does not yet establish incremental directional skill over a simple volatility baseline. Its dated experiment tables are not reproduced as public benchmark results here: the underlying private run archives are outside this release. The evaluation design is what readers can inspect and reuse.

## 8. The boundary: a public view, a personal decision

The public dashboard follows **data → events → pricing → action plans**. It gives the same research to every reader, with standardized action coordinates and explicit uncertainty. It does not know how much a particular reader owns, their available cash, tax position or tolerance for concentration.

A separate downstream layer can read holdings and reports, assess their reliability and propose a personal rebalancing plan. Parts exist in the main project, but the design is still developing and involves private interfaces; that layer is not published here. The longer-term direction is discussion with AI, then more mechanical execution, and eventually possible automated execution. Those are stages of a plan, not current public features.

Hermes sits alongside this chain as its coordinator: it monitors schedules, report/price deviations and IBKR availability, and calls agents to refresh fundamentals or consider new research runs. It selects among workers by remaining usage; Codex makes the final choice of what to run. Scheduling is separate from investment judgment.

## 9. Keep the symbols and versions straight

| Symbol / setting | Meaning | Public snapshot / newer upstream |
| --- | --- | --- |
| $`T`$ | Valuation horizon | 15 trading sessions by default |
| $`s_s`$ / $`\sigma_{\mathrm{ref}}`$ | Symbol scale / shared utility scale | ATR proxy / 0.08 |
| $`c_{\mathrm{bps}}`$ / $`c`$ | Cost in bp / decimal return | Divide bp by 10,000 before payoff calculation |
| $`w`$ / $`t`$ | Mixture weight / tilt | $`t=2w-1`$ |
| $`S_{\mathrm{ref}}`$ | Gain/loss balance score | 0–100; not a probability or allocation |
| $`d`$ / $`x`$ | Signed deviation / participation size | $`x=2\lvert d\rvert`$; not account weight |
| $`\gamma`$ / $`\kappa`$ | Risk preference / mean confidence | 6.25 / 0.33; declared conventions |
| `short_horizon.h` | Short horizon | 2–10 sessions, default 5 |
| `top_link.ruler` | Sizing scale | `own_sd` scales to the asset and horizon |
| $`B`$ | Forecast evaluation baseline | Public ATR three-point; upstream research IV bell |

Parameters express preferences, provisional mechanisms or choices informed by experiments. They are not universal constants or established out-of-sample calibrations. Each session freezes its own settings, so historical reports must be read against their own snapshots.

For the implementation, start with [odds and utility calculations](../scripts/odds_model.py), [parameters](../config/odds.yaml), [scenario replay](../scripts/scenario_replay.py), [the rule corpus](../prompts/agent/principles.md) and [the source map](ARCHITECTURE.md). For the stories behind the rules, read the short installments in [Design Philosophy](design-philosophy.md).

*Editorial basis: the main project's nine-page Theory & Formulas handbook dated December 2, 2026; formulas checked against the public snapshot and upstream source through December 9. This reader's guide explains the design; the canonical rule corpus and each session's frozen parameters govern execution.*
