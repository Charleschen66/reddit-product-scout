# 关键词桶构建方法

关键词桶（Keyword Buckets）是 Reddit 监控的核心，决定了能捕获哪些信号。

---

## 什么是关键词桶

关键词桶是将监控目标分解为多组相关搜索词，覆盖用户的不同表达方式。

**示例：柴油传感器关键词桶**

```json
{
  "core_product": ["diesel sensor", "fuel rail sensor", "rail pressure sensor"],
  "symptoms": ["P0088", "P0193", "hard start", "no start", "loss of power"],
  "replacements": ["replace", "replacement", "swap", "change"],
  "pain_points": ["not working", "failed", "bad", "cheap", "oem vs aftermarket"],
  "brands": ["Bosch", "Delphi", "NTK", "generic"]
}
```

---

## 构建步骤

### 第一步：核心产品词（必须）

用户如何称呼你的产品？收集 3-10 个同义词。

| 产品 | 英文关键词 |
|------|----------|
| 柴油传感器 | diesel sensor, fuel rail sensor, rail pressure sensor |
| 氧传感器 | oxygen sensor, O2 sensor, lambda sensor |
| 连接器 | connector, pigtail, wiring harness |

### 第二步：症状/故障码词（高价值）

用户在遇到问题时最会发帖，故障码是强信号。

```
P0088, P0193, P0135, P0141, ...
hard start, no start, loss of power, poor fuel economy
```

### 第三步：替换/维修词

用户想自己换零件时会搜索的关键词。

```
replace, replacement, how to replace, DIY, install, fitment, compatible
```

### 第四步：痛点/情绪词

用户抱怨时会用的词，这是差评预防和产品改进的核心信号。

```
not working, failed, junk, cheap, waste of money, doesn't fit, returned
```

### 第五步：品牌/竞品词

监控竞品口碑，发现用户迁移原因。

```
Bosch, Delphi, NTK, ACDelco, Motorcraft, "OEM", "aftermarket"
```

---

## 中英文关键词桶注意事项

Reddit 以英文讨论为主，但部分 niche 产品可能有中文讨论（如 r/China_Deal、r/AsianBeauty）。

**建议策略：**
- 英文关键词桶：覆盖所有配置
- 中文关键词桶：仅当目标产品有中文社区讨论时添加

---

## 关键词桶质量检验

完成后的关键词桶应满足：

1. **覆盖率**：用 5 个历史帖子测试，能命中至少 3 个
2. **精准度**：不会命中无关讨论（如"sensor"会命中摄像头传感器，需加"diesel"或"fuel"限定）
3. **无重复**：各桶之间关键词不重复

**测试方法：**
在浏览器访问：
```
https://old.reddit.com/r/<subreddit>/search.json?q=<keyword>&sort=new&t=month&limit=10
```
检查返回结果是否与监控目标相关。

---

## 针对汽配卖家的关键词桶模板

### 柴油传感器（当前主营）

```json
{
  "core": ["diesel sensor", "fuel rail sensor", "rail pressure sensor", "oil pressure sensor"],
  "symptoms": ["P0088", "P0193", "P2294", "limp mode", "hard start diesel"],
  "replace": ["replace", "replacement", "install", "fitment", "compatible with"],
  "pain": ["not working", "failed", "code won't clear", "cheap replacement", "returned"],
  "brands": ["Bosch", "Delphi", "NTK", "Standard Motor", "generic", "OEM"]
}
```

### 氧传感器（16个SKU）

```json
{
  "core": ["oxygen sensor", "O2 sensor", "lambda sensor", "AFR sensor"],
  "symptoms": ["P0135", "P0141", "P0171", "P0174", "check engine light"],
  "applications": ["Cummins oxygen sensor", "Yamaha O2 sensor", "Honda oxygen sensor"],
  "pain": ["doesn't fit", "wrong connector", "cheap", "failed after 3 months"]
}
```

### 连接器/线束（105个SKU，优先级最高）

```json
{
  "core": ["connector", "pigtail", "wiring harness", "sender connector", "plug"],
  "pain": ["melted", "broken pins", "wrong pins", "doesn't mate", "crimp failed"],
  "applications": ["fuel sender connector", "transmission connector", "ABS connector"]
}
```
