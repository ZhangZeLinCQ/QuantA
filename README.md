# QuantA

A 股短周期量化交易系统（Swing Trading），持有周期 5-10 个交易日，低频操作。

整合 low_absorb_screener4_0、zhihu_quant_screener、GPgetter、QMoney 四个项目的核心能力。

## 核心功能

- **多源候选池** — GPgetter（机构+涨停）、low_absorb（卖盘枯竭）、zhihu（综合评分）三源合并排名
- **低吸信号** — 下跌地量、缩量确认、均线修复、盈亏比过滤，结构化买入原因
- **Hybrid 混合评分** — `low_absorb*0.50 + zhihu*0.25 + gpgetter*0.15 + per_stock*0.10`
- **每股参数寻优** — 对每只股票独立网格搜索最佳参数，walk-forward 验证防过拟合
- **组合回测** — 多股组合模拟，T+1/涨跌停/停牌/手续费/滑点约束
- **多格式报告** — CSV、Markdown、HTML 输出

## 快速开始

```bash
# 安装
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 日筛选（hybrid 策略）
python -m quanta.cli.daily --kline-dir /path/to/kline --top-n 20

# 低吸信号筛选
python -m quanta.cli.screen --kline-dir /path/to/kline --top-n 20

# 单股回测
python -m quanta.cli.backtest --code 600000 --kline-dir /path/to/kline

# 组合回测
python -m quanta.cli.portfolio_bt --kline-dir /path/to/kline --limit 20

# 每股参数寻优
python -m quanta.cli.optimize --kline-dir /path/to/kline --limit 50

# 运行测试
python -m pytest tests/ -v
```

## 项目结构

```
quanta/
  data/          # 数据层：CSV读取、多源行情获取、交易日历
  candidates/    # 候选池：GPgetter/low_absorb/zhihu适配器、合并排名
  features/      # 特征：技术指标、知乎式综合特征
  signals/       # 信号：低吸规则、原因解释、Hybrid混合评分
  backtest/      # 回测：单股引擎、执行约束、每股寻优、walk-forward
  portfolio/     # 组合：调仓计划、风险管理、仓位分配
  reports/       # 报告：CSV/Markdown/HTML输出
  cli/           # CLI：screen/backtest/optimize/daily/portfolio_bt
config/
  default.yaml                       # 默认配置
  search_spaces/per_stock_low_absorb.yaml  # 参数搜索空间
tests/                              # 40个测试
```

## 策略说明

### low_absorb（低吸确认）
- 统计回看期内下跌日成交量低分位
- 近期至少 N 次命中地量
- 最新成交量处于历史低分位
- 未跌破最近地量日低点
- 可选：站上 MA5、确认信号（放量阳线突破地量日高点）

### zhihu（综合评分）
- 基本面：市值、流动性、PE/PB、ROE、营收增长
- 趋势：均线多头、MACD 强势
- 形态：突破60日高点放量、趋势内缩量回踩
- 风险扣分：涨幅过大、回撤过深、异常爆量、接近涨停

### hybrid（混合策略）
- 以 low_absorb 为入场门控
- 叠加 zhihu 综合评分和 gpgetter 机构质量分
- 支持每股独立参数加成

## 输出示例

每日信号输出到 `data/results/`：
- `latest_signals.csv` — 排名、代码、分数、入场价、止损、目标、盈亏比、买入原因
- `latest_signals.md` — Markdown 格式详细报告
- `latest_signals.html` — HTML 可视化报告

## 风险提示

- 参数寻优必须关注样本数和验证区间表现，警惕过拟合
- 历史回测不代表未来表现
- 每日信号是研究辅助，不构成投资建议
