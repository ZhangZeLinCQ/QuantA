# QuantA 量化软件整合分析与实现规格

生成时间：2026-05-27

本文档用于后续实现 QuantA 量化软件。目标不是直接复用所有旧代码，而是把现有项目中已经验证过的候选池、低吸评分、综合选股、回测/信号/调仓能力拆解成清晰模块，形成可由后续代码模型实施的架构方案。

## 1. 用户需求复述

用户希望构建一个 A 股量化软件，核心交易风格如下：

- 每只股票计划持有 1 到 2 周，按交易日可理解为 5 到 10 个交易日，允许扩展到 12 个交易日。
- 总体操作频率低，典型为一两次操作，不应高频调仓。
- 每次输出买入建议时，必须输出清晰的买入原因。
- 必须支持回测。
- 必须能对每只股票分别回测，找到不同股票自己的最佳参数，而不是全市场共用一套固定参数。
- 用户已有若干选股、量化、回测代码，希望整合，而不是完全重写思路。
- 本轮只做代码位置确认与分析文档，不写业务代码。

## 2. 已确认代码来源

### 2.1 D:\GitProject\dd\tset

已找到。目录内容：

- `zhihu_quant_screener.py`
- `low_absorb_screener.py`
- `README_zhihu_quant_screener.md`
- `screen_result.csv`
- `screen_result.xlsx`
- `data/candidate_table.csv`
- `data/run_state.json`

定位：

- `zhihu_quant_screener.py` 是综合型 A 股量化筛选脚本。
- 核心思路是基础面硬过滤、技术形态识别、可选财务面加严、多维打分输出候选股票。
- 支持输出 `reasons` 字段，已经具备“为什么入选”的解释基础。

### 2.2 D:\GitProject\dd\low_absorb_screener4_0

已找到。目录内容：

- `low_absorb_screener.py`
- `README.md`
- `README_4_0_胜率优化版.md`
- `requirements.txt`
- `config/hot_theme_codes.csv`
- `data/candidate_table.csv`
- `data/kline/*.csv`
- `output/latest_low_absorb.csv`
- `output/latest_low_absorb.md`

定位：

- 这是“卖盘枯竭低吸筛选器”的 4.0 版本。
- 已有较完整的低吸评分体系，包含主题评分、市场过滤、低量下跌、地量低点保护、均线确认、确认信号、盈亏比。
- 输出字段非常适合转化为买入理由和回测特征。

### 2.3 D:\GitProject\GPgetter

已找到。目录内容：

- `src/gpgetter/stock_screener.py`
- `README.md`
- `requirements.txt`
- `scripts/run_daily.sh`
- `scripts/install_*`
- `output/`
- `logs/`

定位：

- 这是候选股池生成器。
- 主要筛选条件是沪深主板、非 ST、机构持仓家数、近一年涨停次数。
- 可生成每日快照和变化分析网页。
- 适合作为 QuantA 的“候选池入口”之一，而不是最终交易信号。

### 2.4 https://github.com/ZhangZeLinCQ/QMoney.git

已确认远程仓库存在，默认分支 `master`，当前 HEAD：

```text
b8ce29e3084528785860e6b7d3cb478adb4e410b
```

已临时克隆到：

```text
E:\tmp\QMoney_analysis
```

定位：

- QMoney 是完整量化研究、信号、回测、执行和 Dashboard 仓库。
- 已具备数据更新、标准化入库、特征/标签、ranker/gate/risk 训练、预测、调仓预览、信号、回测、paper execution、Dashboard、ops 调度等能力。
- 对 QuantA 最有价值的不是直接照搬训练链，而是复用其“回测引擎思想、调仓原因码、信号/回测口径统一、成本/滑点/交易约束建模、输出契约”。

## 3. 四个来源的能力分工建议

建议不要把四个项目简单拼在一起。应明确分层：

| 来源 | 最适合复用的能力 | 不建议直接复用的部分 |
|---|---|---|
| `low_absorb_screener4_0` | 低吸信号、地量下跌、缩量、确认、盈亏比、买入解释 | 单脚本式流程、命令行参数直接作为最终软件配置 |
| `tset/zhihu_quant_screener.py` | 综合评分、趋势突破、回踩低吸、基础面/估值/技术面 reasons | 与 4.0 低吸逻辑重复的数据获取和缓存 |
| `GPgetter` | 机构+涨停候选池、候选变化、热点/资金偏好代理 | 作为直接买入信号，因它更像候选池而非入场模型 |
| `QMoney` | 回测框架、调仓计划、原因码、订单/信号输出、成本/滑点/T+1/持仓约束、Dashboard 思路 | 复杂 ML 训练链作为第一版主线，成本较高且会偏离短周期低吸需求 |

建议 QuantA 第一版采用“规则可解释 + 回测寻优”的架构，暂不以 QMoney 的 ML 主链作为默认入口。

## 4. 目标系统建议名称和定位

项目可命名为 `QuantA`。

定位：

- A 股短周期 swing trading 辅助系统。
- 交易周期：5 到 10 个交易日。
- 交易频率：低频，每轮最多 1 到 2 次买入/换仓。
- 入场偏好：低吸修复、趋势回踩、突破确认三类。
- 核心输出：候选列表、每只股票买入原因、参考买入价、止损、目标价、建议持有天数、回测胜率、参数来源。
- 研究方式：对每只股票独立回测和参数寻优，避免全市场一套参数。

## 5. 推荐总体架构

建议目录结构：

```text
QuantA/
  README.md
  pyproject.toml
  requirements.txt
  config/
    default.yaml
    strategies/
      low_absorb.yaml
      zhihu_composite.yaml
      hybrid.yaml
    search_spaces/
      per_stock_low_absorb.yaml
  data/
    raw/
    cache/
    processed/
    results/
  quanta/
    __init__.py
    data/
      providers.py
      cache.py
      schema.py
      calendar.py
    candidates/
      gpgetter_adapter.py
      low_absorb_candidate_adapter.py
      zhihu_candidate_adapter.py
      universe.py
    features/
      technical.py
      low_absorb_features.py
      zhihu_features.py
      fundamentals.py
    signals/
      rules.py
      explain.py
      scoring.py
    backtest/
      engine.py
      execution.py
      metrics.py
      per_stock_optimizer.py
      walk_forward.py
    portfolio/
      rebalance.py
      risk.py
      sizing.py
    reports/
      csv_report.py
      markdown_report.py
      html_report.py
    cli/
      screen.py
      backtest.py
      optimize.py
      daily.py
  scripts/
    run_daily.py
    run_backtest.py
    run_optimize.py
  tests/
```

第一版可以不做完整 Dashboard，先保证 CLI + CSV/Markdown/HTML 输出。

## 6. 数据层设计

### 6.1 标准股票代码

旧项目代码格式不完全一致：

- `low_absorb_screener4_0` 和 `zhihu_quant_screener.py` 多使用 6 位代码，例如 `600000`。
- QMoney 多使用带交易所后缀代码，例如 `600000.SH`。
- GPgetter 使用 6 位代码，但内部会转换为腾讯、东方财富 secid。

QuantA 内部建议统一使用两列：

```text
code       6 位代码，如 600000
ts_code    带市场后缀，如 600000.SH / 000001.SZ
```

所有输出都同时保留 `code` 和 `ts_code`，避免后续对接 Tushare、DuckDB、QMoney、券商接口时重复转换。

### 6.2 标准日线数据 schema

建议统一日线字段：

```text
trade_date
code
ts_code
open
high
low
close
pre_close
pct_chg
volume
amount
turnover_rate
adj_factor
source
updated_at
```

要求：

- `volume` 统一成“股”或“手”必须明确，建议内部统一成“股”，输出可再转“手”。
- `amount` 统一为元。
- 复权方式第一版建议使用前复权 `qfq`。
- 任何数据源失败时要标记 `source` 和异常，不应静默用空数据通过。

### 6.3 数据源优先级

可继承现有脚本经验：

- 候选股票池：AkShare、东方财富、腾讯行情、GPgetter 快照。
- 日线数据：东方财富 direct、腾讯、新浪、AkShare。
- 财务数据：可选 Tushare，不作为第一版硬依赖。

建议第一版先支持：

1. 读取已有 `low_absorb_screener4_0/data/kline/*.csv`。
2. 读取已有 `tset/data/kline/*.csv`，如果存在。
3. 读取 GPgetter 输出候选 CSV。
4. 必要时通过 AkShare/东方财富增量更新。

这样能减少网络不稳定对开发的影响。

## 7. 候选池整合方案

### 7.1 候选池来源

QuantA 应支持多个候选池来源，并打标签：

```text
candidate_source:
  - gpgetter
  - low_absorb
  - zhihu_quant
  - all_main_board
  - manual_watchlist
```

### 7.2 GPgetter 候选池

GPgetter 核心数据结构：

```text
ScreenedStock:
  code
  name
  industry
  sector
  concepts
  market
  turnover_amount_100m
  institution_count
  institution_shares_10k
  institution_ratio_pct
  limit_up_count
  holding_report_date
  price_start_date
  price_end_date
```

筛选逻辑：

- 从东方财富拉机构持仓报告期。
- 只保留机构汇总行。
- `institution_count > min_institutions`。
- 只保留沪深主板、非 ST。
- 再统计指定 lookback 区间内涨停次数。
- `limit_up_count > min_limit_ups`。

在 QuantA 中的建议用途：

- 作为强势资金候选池。
- `institution_count`、`limit_up_count`、`institution_ratio_pct` 可作为加分项。
- 不应单独触发买入，因为机构持仓和涨停次数更偏“池子质量”，不能解决入场时点。

### 7.3 low_absorb 候选池

`low_absorb_screener4_0` 的 `ScreenResult` 关键字段：

```text
code
name
market
industry
concepts
theme_tags
theme_score
total_market_cap_yi
hit_days
hit_dates
hit_green_percentiles
latest_volume_percentile
latest_down_volume_percentile
latest_volume_to_cutoff_ratio
avg_amount_20d_yi
recent_volume_ratio
drop_20d_pct
distance_from_60d_low_pct
confirm_signal
latest_hit_low_price
not_break_low_volume_low
ma5
ma10
ma20
ma60
price_above_ma5
price_above_ma10
price_above_ma20
stop_price
target_price
reward_risk_ratio
low_absorb_score
final_score
exhaustion_score
shrink_score
position_score
trend_score
confirm_score
reward_risk_score
suggested_status
latest_close
latest_pct_change
```

在 QuantA 中的建议用途：

- 作为核心短周期低吸入场信号。
- 可直接拆成特征和解释项。
- 可用于每只股票参数寻优。

### 7.4 zhihu_quant 候选池

`zhihu_quant_screener.py` 的 `ScreenResult` 关键字段：

```text
code
name
close
pct_chg
total_mv_yi
amount_yi
avg_amount20_yi
pe
pb
score
grade
pattern
reasons
ma5
ma10
ma20
ma60
ma120
dif
dea
macd_hist
volume_ratio_5
volume_ratio_20
close_to_60d_high_pct
close_from_120d_low_pct
drawdown_120d_pct
low_absorb_days
breakout_flag
pullback_flag
bull_ma_flag
macd_positive_flag
roe
revenue_yoy
netprofit_yoy
debt_to_assets
```

在 QuantA 中的建议用途：

- 作为综合评分层。
- `reasons` 已经是可解释输出，建议保留。
- `pattern` 可用于区分“趋势突破”“缩量回踩低吸”“突破+低吸共振”“趋势持有”。

## 8. 信号层设计

### 8.1 信号类型

建议定义三类入场信号：

```text
LOW_ABSORB_CONFIRM       低吸确认型
LOW_ABSORB_EARLY         低吸观察/轻仓型
TREND_BREAKOUT           趋势突破型
HYBRID_CONFLUENCE        多信号共振型
```

### 8.2 买入信号必须包含的字段

每个候选信号输出：

```text
signal_date
code
name
signal_type
action
score
rank
entry_price_ref
stop_price
target_price
reward_risk_ratio
suggested_hold_days
max_hold_days
buy_reason_short
buy_reason_detail
risk_notes
params_used
params_source
backtest_win_rate
backtest_avg_return
backtest_max_drawdown
backtest_trade_count
```

`params_source` 可取：

```text
default
global_optimized
per_stock_optimized
manual_override
fallback_due_to_insufficient_samples
```

### 8.3 买入原因输出要求

买入原因不能只是“分数高”。建议输出三层：

1. 简短原因，适合表格展示。
2. 详细原因，适合 Markdown/HTML 展示。
3. 结构化原因，适合后续 UI 和审计。

示例：

```text
买入原因简述：
低吸确认型：近10日出现3次下跌地量，最新成交量处于240日最低18%分位，未跌破最近地量日低点，收盘价站上MA5，盈亏比2.4。

结构化原因：
- 卖盘枯竭：命中下跌低量日 3 次，最差分位 4.8%
- 当前缩量：最新成交量全样本分位 18.2%，近5日/60日均量比 0.62
- 结构未破：最新价未跌破最近地量日低点 10.23
- 趋势修复：收盘价站上 MA5，接近 MA10
- 风险收益：参考止损 10.03，参考目标 12.45，盈亏比 2.4
- 候选池加成：机构数 42，近365日涨停 6 次
```

### 8.4 原因码

参考 QMoney 的 `reason_by_code` 设计，建议 QuantA 所有买卖决策都保留原因码。

买入原因码建议：

```text
added_low_absorb_confirm
added_low_absorb_light
added_trend_breakout
added_hybrid_confluence
added_per_stock_param_match
skipped_score_too_low
skipped_reward_risk_too_low
skipped_no_confirmation
skipped_broke_low_volume_low
skipped_liquidity_too_low
skipped_market_filter_failed
skipped_recent_limit_up_chase_risk
```

卖出原因码建议：

```text
sell_take_profit
sell_stop_loss
sell_trailing_stop
sell_max_hold_days
sell_signal_invalidated
sell_replaced_by_better_candidate
sell_market_filter_failed
blocked_t_plus_one
blocked_limit_down
blocked_suspended
```

## 9. 回测设计

### 9.1 回测口径

用户需求是持有 1 到 2 周，总共一两次操作。因此默认回测应避免高频：

```text
rebalance_frequency: weekly 或 signal_driven
min_hold_days: 5
max_hold_days: 10 或 12
max_positions: 1 或 2
max_new_buys_per_rebalance: 1 或 2
max_replacements_per_rebalance: 1
```

建议第一版回测模式：

1. 单股票信号回测：用于每只股票参数寻优。
2. 多股票组合回测：用于验证真实每日选股和持仓效果。
3. walk-forward 回测：用于减少参数过拟合。

### 9.2 单股票回测

单股票回测用于参数寻优。流程：

1. 输入单只股票历史日线。
2. 使用某组参数逐日计算信号。
3. 如果当日收盘后触发买入信号，则下一交易日开盘买入。
4. 买入后至少持有 `min_hold_days`。
5. 达到止盈、止损、信号失效、最大持有天数时卖出。
6. 输出交易明细和指标。

建议交易明细字段：

```text
code
entry_signal_date
entry_trade_date
entry_price
exit_signal_date
exit_trade_date
exit_price
hold_days
return_pct
max_favorable_excursion_pct
max_adverse_excursion_pct
entry_reason
exit_reason
params_hash
params_json
```

### 9.3 组合回测

组合回测用于模拟真实每日运行：

1. 每个交易日盘后生成候选信号。
2. 按信号分数、每股最佳参数结果、风险收益比排序。
3. 若当前持仓少于目标仓位，买入排名靠前者。
4. 若已有持仓，原则上持有到退出条件，不频繁换仓。
5. 只在新候选显著优于持仓时换仓。
6. 加入 T+1、涨跌停、停牌、手续费、滑点。

### 9.4 回测指标

必须输出：

```text
total_return
annual_return
max_drawdown
win_rate
avg_return_per_trade
median_return_per_trade
profit_loss_ratio
sharpe
trade_count
avg_hold_days
turnover
exposure_ratio
max_consecutive_losses
```

短周期策略还应输出：

```text
5d_forward_return_mean
10d_forward_return_mean
signal_to_entry_gap
take_profit_hit_rate
stop_loss_hit_rate
timeout_exit_rate
```

### 9.5 执行假设

建议参考 QMoney：

- 信号日收盘后生成信号。
- 下一交易日开盘买入或卖出。
- 支持 actual 和 theoretical 两种模式。
- actual 模式启用 T+1、涨跌停、停牌、最小买入 100 股、滑点、手续费。
- theoretical 模式只用于研究，不用于最终评估。

## 10. 每只股票独立最佳参数

### 10.1 为什么要每股独立参数

不同股票波动率、流动性、行业属性、主力行为不同。低吸参数如 `recent_days`、`lowest_down_percent`、`min_hit_days`、止盈止损，很可能不能全市场统一。

### 10.2 参数寻优对象

建议第一版对 low_absorb 策略做每股寻优。搜索空间：

```yaml
lookback_days: [120, 180, 240]
recent_days: [5, 8, 10, 12]
min_hit_days: [1, 2, 3]
lowest_down_percent: [5, 10, 15, 20]
max_latest_volume_percentile: [15, 20, 25, 30, 40]
recent_volume_shrink_ratio: [0.55, 0.65, 0.75, 0.85]
max_20d_drop_pct: [12, 15, 20, 25]
min_distance_from_60d_low_pct: [0, 2, 5, 8]
require_not_break_low_volume_low: [true]
require_price_above_ma5: [false, true]
require_confirm_signal: [false, true]
min_reward_risk_ratio: [1.2, 1.5, 2.0]
take_profit_pct: [0.05, 0.08, 0.10, 0.12]
stop_loss_pct: [0.03, 0.05, 0.07]
max_hold_days: [5, 8, 10, 12]
```

为控制计算量，第一版建议：

- 先用粗网格。
- 每只股票最多评估 200 到 500 组参数。
- 对成交样本太少的股票使用默认参数或行业参数。

### 10.3 参数选择目标函数

不能只看收益。建议综合目标：

```text
objective_score =
  annual_return * 0.30
  + avg_return_per_trade * 0.20
  + win_rate * 0.20
  + profit_loss_ratio_score * 0.10
  - max_drawdown_penalty * 0.15
  - low_trade_count_penalty * 0.05
```

实际实现可归一化到 0 到 100。

硬约束建议：

```text
min_trade_count >= 8 或 10
max_drawdown <= 25%
avg_hold_days between 3 and 15
win_rate >= 45%
```

如果历史交易次数不足：

- 不给“独立最佳参数”标签。
- 使用全局默认参数。
- 输出 `params_source=fallback_due_to_insufficient_samples`。

### 10.4 防过拟合要求

每只股票独立寻优非常容易过拟合。必须做以下限制：

1. 时间切分：例如训练区间 70%，验证区间 30%。
2. walk-forward：每次只用过去数据选择参数，再在未来窗口测试。
3. 参数稳定性：相邻参数组合结果差异不应过大。
4. 最小交易次数：样本不足不允许标记为最佳。
5. 输出过拟合警告：如果最佳参数只在训练好、验证差，不能用于实盘信号。

建议参数结果字段：

```text
code
params_hash
params_json
train_start
train_end
valid_start
valid_end
train_trade_count
valid_trade_count
train_return
valid_return
train_win_rate
valid_win_rate
train_max_drawdown
valid_max_drawdown
objective_score
overfit_flag
selected_at
```

## 11. 策略规则建议

### 11.1 low_absorb 策略

来自 `low_absorb_screener4_0`。核心条件：

- 回看 `lookback_days`。
- 统计下跌日成交量。
- 最近 `recent_days` 内至少 `min_hit_days` 个下跌日成交量进入历史低分位。
- 最新成交量处于全样本低分位。
- 近 5 日/60 日均量比低于阈值。
- 最新价未跌破最近地量日低点。
- 可选站上 MA5/MA10/MA20。
- 可选确认信号：地量后 1 到 3 日放量阳线突破地量日高点。
- 盈亏比满足最低要求。

评分继承：

```text
卖盘枯竭评分 25%
整体缩量评分 15%
位置安全评分 20%
趋势质量评分 15%
确认信号评分 15%
风险收益评分 10%
```

### 11.2 zhihu composite 策略

来自 `zhihu_quant_screener.py`。核心条件：

- 主板、非 ST。
- 市值、成交额、价格、PE、PB 过滤。
- MA20、MA60、MA120 趋势判断。
- MACD 判断。
- 突破 60 日高点并放量。
- 回踩 MA20/MA60 附近，缩量低吸。
- 风险扣分：涨幅过大、离高点过远、异常爆量、接近涨停。

适合作为“质量评分”和“趋势确认评分”，不建议完全替代 low_absorb。

### 11.3 hybrid 策略

建议第一版主策略为 hybrid：

```text
hybrid_score =
  low_absorb_final_score * 0.50
  + zhihu_score * 0.25
  + gpgetter_quality_score * 0.15
  + per_stock_param_score * 0.10
```

可按用户偏好改权重。低吸短线优先时，low_absorb 权重应最高。

## 12. 输出报告设计

### 12.1 每日筛选输出

输出文件：

```text
data/results/daily/YYYYMMDD_signals.csv
data/results/daily/YYYYMMDD_signals.md
data/results/latest_signals.csv
data/results/latest_signals.md
```

CSV 字段建议：

```text
signal_date
rank
code
name
action
signal_type
hybrid_score
low_absorb_score
zhihu_score
gpgetter_score
entry_price_ref
stop_price
target_price
reward_risk_ratio
suggested_hold_days
params_source
params_hash
backtest_win_rate
backtest_avg_return
backtest_trade_count
buy_reason_short
risk_notes
```

Markdown 输出应展开详细原因。

### 12.2 回测输出

输出文件：

```text
data/results/backtest/<run_id>/summary.json
data/results/backtest/<run_id>/trades.csv
data/results/backtest/<run_id>/signals.csv
data/results/backtest/<run_id>/nav.csv
data/results/backtest/<run_id>/report.md
```

### 12.3 每股参数寻优输出

输出文件：

```text
data/results/optimization/per_stock_params.csv
data/results/optimization/per_stock_params.jsonl
data/results/optimization/per_stock_summary.md
```

必须能追踪每个参数为何被选中。

## 13. CLI 设计建议

### 13.1 每日筛选

```bash
python -m quanta.cli.screen --date 20260527 --strategy hybrid --top-n 20
```

### 13.2 单股票回测

```bash
python -m quanta.cli.backtest --code 600000 --strategy low_absorb --start-date 20200101 --end-date 20260527
```

### 13.3 组合回测

```bash
python -m quanta.cli.backtest --strategy hybrid --portfolio --start-date 20200101 --end-date 20260527 --max-positions 2
```

### 13.4 每股参数寻优

```bash
python -m quanta.cli.optimize --universe gpgetter --strategy low_absorb --start-date 20200101 --end-date 20260527
```

### 13.5 使用本地缓存

```bash
python -m quanta.cli.screen --skip-update --data-dir data/cache
```

## 14. 与 QMoney 的整合建议

### 14.1 优先借鉴的 QMoney 设计

QMoney 中有价值的设计点：

- `BacktestConfig`：集中管理回测资金、仓位、调仓频率、成本、滑点、T+1、最小持仓、执行约束。
- `Position`：持仓需要保存 `last_buy_date`、`cost_basis_per_share`、`entry_price`、`entry_signal_score`、`high_watermark`、`holding_days` 等字段。
- `StrategyDecision`：信号决策要包含 `target_codes`、`keep_codes`、`buy_codes`、`sell_codes`、`score_by_code`、`reason_by_code`。
- `build_rebalance_plan`：买入、保留、卖出、替换逻辑应集中实现，信号、回测、UI 共用。
- `signal_preview.py`：输出 `orders.csv`、`top_candidates.csv`、`rebalance_preview.parquet`、`signal_summary.json` 的契约思想值得复用。

### 14.2 不建议第一版直接引入的 QMoney 部分

- LightGBM ranker/gate/risk 训练链。
- DuckDB 全量仓库。
- 复杂 ops service。
- paper execution 人工复核闭环。
- Streamlit Dashboard。

这些可以作为第二阶段目标，第一阶段应先把可解释规则策略、回测、逐股参数寻优做好。

### 14.3 可直接复刻的核心抽象

建议 QuantA 实现类似：

```python
class StrategyDecision:
    signal_date: date
    target_codes: list[str]
    keep_codes: list[str]
    buy_codes: list[str]
    sell_codes: list[str]
    score_by_code: dict[str, float]
    reason_by_code: dict[str, str]
```

```python
class BacktestConfig:
    initial_cash: float
    target_exposure: float
    max_positions: int
    max_replacements_per_rebalance: int
    min_hold_trading_days: int
    max_hold_trading_days: int
    commission_rate: float
    stamp_duty_sell_rate: float
    slippage_bps: float
    t_plus_one: bool
```

## 15. 第一阶段实施路线

### Phase 1：最小可用核心

目标：

- 能读取本地 K 线。
- 能运行 low_absorb 策略。
- 能输出买入原因。
- 能对单只股票回测。

建议实现：

1. `quanta/data/schema.py`
2. `quanta/data/cache.py`
3. `quanta/features/technical.py`
4. `quanta/signals/rules.py`
5. `quanta/signals/explain.py`
6. `quanta/backtest/engine.py`
7. `quanta/cli/backtest.py`
8. `quanta/cli/screen.py`

### Phase 2：整合候选池和综合评分

目标：

- 接入 GPgetter 输出。
- 接入 zhihu_quant 评分逻辑。
- 形成 hybrid_score。

建议实现：

1. `quanta/candidates/gpgetter_adapter.py`
2. `quanta/features/zhihu_features.py`
3. `quanta/signals/scoring.py`
4. `quanta/reports/markdown_report.py`

### Phase 3：每股参数寻优

目标：

- 对每只股票搜索独立参数。
- 保存参数结果。
- 每日信号使用该股票自己的参数。

建议实现：

1. `quanta/backtest/per_stock_optimizer.py`
2. `quanta/backtest/walk_forward.py`
3. `config/search_spaces/per_stock_low_absorb.yaml`
4. `quanta/cli/optimize.py`

### Phase 4：组合回测和调仓

目标：

- 模拟真实最多持有 1 到 2 只。
- 每周或信号驱动买卖。
- 统一买入/卖出原因码。

建议实现：

1. `quanta/portfolio/rebalance.py`
2. `quanta/portfolio/risk.py`
3. `quanta/backtest/metrics.py`
4. `quanta/reports/html_report.py`

## 16. 关键工程风险

### 16.1 参数过拟合

逐股参数寻优最主要风险是过拟合。必须强制 train/valid 或 walk-forward，不允许只看全历史最优。

### 16.2 数据一致性

不同脚本存在成交量单位、复权方式、字段命名差异。必须在数据层统一。

### 16.3 信号和回测口径漂移

每日筛选和回测必须共用同一套 `generate_signal()`，不能回测一套、实盘筛选一套。

### 16.4 买入原因不可审计

如果只输出文本，后续很难分析。必须同时输出结构化原因码和指标值。

### 16.5 样本不足

很多股票触发低吸信号次数少。样本不足时不能给独立最佳参数，必须降级。

## 17. 推荐默认参数

第一版默认低吸参数：

```yaml
lookback_days: 240
recent_days: 10
min_hit_days: 2
lowest_down_percent: 10
max_latest_volume_percentile: 30
recent_volume_shrink_ratio: 0.70
max_20d_drop_pct: 20
min_distance_from_60d_low_pct: 3
require_not_break_low_volume_low: true
require_price_above_ma5: false
require_confirm_signal: false
min_reward_risk_ratio: 1.5
min_low_absorb_score: 70
take_profit_pct: 0.08
stop_loss_pct: 0.05
min_hold_days: 5
max_hold_days: 10
```

组合默认参数：

```yaml
max_positions: 2
max_new_buys_per_day: 1
max_replacements_per_rebalance: 1
rebalance_weekdays: [monday, thursday]
target_exposure: 0.80
cash_buffer_ratio: 0.10
commission_rate: 0.0003
stamp_duty_sell_rate: 0.0005
slippage_bps: 10
t_plus_one: true
```

## 18. 最终建议

推荐 QuantA 的实现路线是：

1. 以 `low_absorb_screener4_0` 为核心信号规则来源。
2. 以 `zhihu_quant_screener.py` 为综合评分和解释补充。
3. 以 `GPgetter` 为候选池质量来源。
4. 以 `QMoney` 为回测、调仓、原因码、信号输出契约的工程参考。
5. 第一版不要引入复杂 ML 训练，先完成可解释、可回测、可逐股寻优的规则系统。
6. 每日输出必须同时包含信号、原因、参数来源、历史回测表现和风险提示。
7. 每股最佳参数必须经过验证区间或 walk-forward 检查，不能直接使用全历史收益最高参数。

## 19. 后续实现模型的注意事项

后续写代码时应遵守：

- 不要直接复制四个旧项目的大脚本到一个文件里。
- 先抽象数据 schema、信号 schema、回测 schema。
- 每个策略函数必须能在“单日截面筛选”和“历史回测循环”中复用。
- 买入原因必须从结构化指标生成，不要只拼接自由文本。
- 所有参数组合和回测结果必须落盘，保证可复现。
- 输出里的“建议买入”必须表述为量化研究信号，不要写成投资承诺。
- 回测报告必须同时展示收益、回撤、交易次数、胜率、平均持有天数、样本不足警告。
