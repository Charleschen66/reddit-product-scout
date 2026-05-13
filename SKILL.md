---
name: reddit-product-scout
description: >
  Reddit 跨境电商选品情报监控系统。通过抓取 Reddit 社区讨论，
  提取用户原声信号，经 AI 业务转译后输出可执行的产品决策建议。
  适用于：发现配件机会、验证新品方向、竞品口碑观察、Listing 素材积累、差评风险前置识别。
  触发词：Reddit选品、Reddit监控、红迪选品、社区信号、产品机会发现。
agent_created: true
---

# reddit-product-scout

系统化将 Reddit 社区讨论转化为跨境电商选品决策情报。

## 核心公式

```
Reddit市场情报 = subreddit来源 × 关键词桶 × 用户原声 × 业务转译 × 长期记忆
```

## 文件结构

```
reddit-product-scout/
├── SKILL.md               # 本文件
├── configs/               # 监控任务配置（一个产品线一个配置）
│   └── template.json      # 配置模板
├── scripts/
│   ├── reddit_scraper.py  # Reddit 数据抓取脚本
│   └── analyze_signals.py # AI 信号分析脚本
├── references/
│   ├── subreddit_list.md  # 常用 subreddit 参考清单
│   └── keyword_buckets.md # 关键词桶构建方法
├── reports/               # 生成的报告存放目录
└── memory/                # 长期记忆（信号归档）
```

## 使用流程

### 第一步：创建监控配置

为每个监控目标（SKU/产品线）创建独立配置文件，放在 `configs/` 目录下。
配置格式参见 `references/config_template.json`，或直接复制 `configs/template.json` 修改。

**配置核心字段：**

| 字段 | 说明 |
|------|------|
| `task_name` | 任务名称（如：diesel_sensor_monitor） |
| `objective` | 监控目标描述 |
| `target_users` | 目标用户画像 |
| `subreddits` | 监控的 subreddit 列表 |
| `keyword_buckets` | 关键词桶（中英文对照） |
| `business_focus` | 业务落点：`product_dev` / `operations` / `competitor` / `content` / `review_risk` |

### 第二步：执行监控

运行抓取脚本，传入配置文件路径：

```bash
# 自动模式（默认）：优先 requests，失败自动切换 Playwright
python scripts/reddit_scraper.py --config configs/your_config.json

# 仅用 Playwright（沙箱/反爬严格环境）
python scripts/reddit_scraper.py --config configs/your_config.json --method playwright

# 仅用 requests（速度快，适合本地环境）
python scripts/reddit_scraper.py --config configs/your_config.json --method requests
```

**抓取模式说明：**

| 模式 | 说明 | 适用场景 |
|------|------|---------|
| `auto`（默认） | 优先 requests，失败时自动切 Playwright | 通用 |
| `requests` | 仅用 requests + old.reddit.com JSON API | 本地环境、速度快 |
| `playwright` | 仅用 Playwright 浏览器爬取 HTML | 沙箱、反爬严格、requests 被封 |

脚本将：
1. 遍历配置的 subreddit 列表
2. 用关键词桶搜索帖子和评论
3. 保留用户原话（exact_quote）用于后续分析
4. 输出原始数据到 `reports/raw_<task_name>_<date>.json`

### 第三步：AI 信号分析（由 WorkBuddy 执行）

读取原始数据，由 WorkBuddy（当前 AI 实例）对每个信号进行业务转译。
**不要**运行 `analyze_signals.py`（该脚本为本地备用方案）。

执行方式：读取 `reports/raw_<task_name>_<date>.json`，对每个信号调用 AI 分析，

**分析 Prompt 模板（每个信号单独分析）：**

```
你是跨境电商选品分析师，主营亚马逊FBM汽配。
监控目标：<config.objective>
Reddit 讨论：
  标题：<signal.title>
  正文：<signal.selftext>
  评论：<signal.comments[0:3].body>
请输出 JSON：
{
  "focus": "product_dev|operations|competitor|content|review_risk",
  "risk": "高|中|低",
  "judgement": "业务判断（80字以内）",
  "action": "建议执行动作（具体、可操作）",
  "quote": "最有价值的用户原话（50字内）"
}
```

**五大业务落点：**

| 落点 | 输出内容 |
|------|---------|
| `product_dev` 产品开发 | 是否做新SKU、验证方向、结构设计建议 |
| `operations` 运营动作 | Listing优化点、FAQ补充、说明书改进 |
| `competitor` 竞品观察 | 用户喜欢/讨厌竞品的理由、迁移原因 |
| `content` 内容动作 | 用户原话→广告创意、短视频选题、红人Brief |
| `review_risk` 差评预防 | 用户误解点、预期管理缺口 |

### 第四步：生成报告

分析报告保存为 Markdown，路径：`reports/report_<task_name>_<date>.md`

**报告结构：**

```markdown
# Reddit 选品情报报告：<任务名称>
**生成时间：** YYYY-MM-DD
**监控周期：** YYYY-MM-DD ~ YYYY-MM-DD

## 摘要
- 信号总数：N 条
- 高风险信号：N 条 🔴
- 中风险信号：N 条 🟡
- 低风险信号：N 条 ⚪

## 信号详情

### 🔴 高风险信号

#### 信号 #1：<信号标题>
- **来源：** r/<subreddit> | [原帖链接]()
- **用户原声：** "<exact_quote>"
- **信号类型：** product_dev / operations / competitor / content / review_risk
- **业务判断：** <AI 分析结果>
- **建议动作：** <可执行动作>
- **风险等级：** 🔴高 / 🟡中 / ⚪低

## 主题记忆更新
（新增/更新的主题记忆，将写入 memory/reddit_signals.md）

## 附录：原始数据
（原始信号 JSON 路径）
```

### 第五步：更新长期记忆

每次分析完成后，将重复出现或高价值的信号写入 `memory/reddit_signals.md`：

```markdown
## 主题：<主题名称>
**首次发现：** YYYY-MM-DD
**最近更新：** YYYY-MM-DD
**信号次数：** N
**相关配置：** <task_name>
**主题摘要：** <compressed_summary>
**用户原声存档：**
- "<exact_quote_1>" — r/<subreddit> YYYY-MM-DD
- "<exact_quote_2>" — r/<subreddit> YYYY-MM-DD
```

**记忆升级规则：**
- 同类表达在 2+ 个独立帖子中出现 → 升级为主题记忆
- 同一条原声被多个配置命中 → 归并到同一主题
- 主题记忆超过 30 天无更新 → 归档到 `memory/archive/`

## 适用于亚马逊 FBM 汽配卖家的配置建议

### 推荐监控场景

| 场景 | 推荐 subreddit | 关键词桶示例 |
|------|---------------|-------------|
| 柴油传感器需求验证 | r/MechanicAdvice, r/Diesel, r/Truckers | diesel sensor, oil rail pressure, fuel rail sensor |
| 氧传感器兼容性 | r/MechanicAdvice, r/Cummins, r/Yamaha | oxygen sensor, O2 sensor, fitment |
| 连接器/线束问题 | r/AskMechanics, r/CarRepair | connector, wiring harness, pigtail |
| 竞品口碑（汽配品牌） | r/Cartalk, r/MechanicAdvice | Bosch sensor, Delphi, NTK review |

### 业务落点优先级

1. **差评预防**（最高优先级）：汽配零件安装复杂，用户误解是差评主因
2. **Fitment 验证**：兼容性问题是退货主因，Reddit 用户常讨论"这款能不能装在我的车上"
3. **产品开发**：发现原厂设计缺陷的讨论，转化为产品改进方向
4. **内容素材**：用户真实描述→Listing 文案优化

## 注意事项

- Reddit 公开 API 有速率限制，建议在 `reddit_scraper.py` 中加入请求间隔（每次请求间隔 1-2 秒）
- 若 Reddit 封禁 IP，切换为 old.reddit.com 的 HTML 页面爬取方案
- 用户原话（exact_quote）必须保留原文，不要改写，这是业务转译的核心素材
- 报告中的建议动作必须是**可执行的**，避免"建议进一步调研"这类空洞结论
- 长期记忆文件 `reddit_signals.md` 需要手动维护归档，建议每月整理一次

## 参考资料

- `references/subreddit_list.md` — 跨境电商选品相关 subreddit 清单
- `references/keyword_buckets.md` — 关键词桶构建方法和使用技巧
- `configs/template.json` — 配置文件模板（首次使用请复制此文件）
