# 跨境电商选品相关 Subreddit 清单

按类别整理，供配置 `subreddits` 字段时参考。

---

## 汽配/机械维修类（适用于 junta 的汽配业务）

| Subreddit | 月活估算 | 适用场景 | 备注 |
|-----------|----------|---------|------|
| r/MechanicAdvice | ~300万 | 通用维修问题、零件替换需求 | 最常用，覆盖各类车型 |
| r/AskMechanics | ~50万 | 专业技师视角、零件质量讨论 | 差评预防信号多 |
| r/Diesel | ~20万 | 柴油发动机专题 | 柴油传感器核心用户群 |
| r/Truckers | ~40万 | 卡车司机群体 | 商用车零件需求 |
| r/CarRepair | ~10万 | DIY 维修、零件选购 | 适合发现安装痛点 |
| r/Cummins | ~5万 | 康明斯发动机用户 | 氧传感器、柴油 Sensor 精准用户 |
| r/FordDiesels | ~3万 | 福特柴油车主 | 品牌定向监控 |
| r/duramax | ~5万 | 杜拉马克斯柴油车主 | GM 柴油车用户 |

---

## 通用选品类（适用于拓展业务）

| Subreddit | 适用场景 |
|-----------|---------|
| r/BuyItForLife | 耐用品推荐，发现高口碑产品机会 |
| r/ManyBaggers | 包袋配件，适合发现配件机会 |
| r/HomeImprovement | 家装工具需求 |
| r/electronics | 电子产品痛点 |
| r/OutdoorGear | 户外装备，适合配件挖掘 |
| r/Coffee | 咖啡用具，niche 产品机会 |
| r/Aquarium | 宠物/爱好类，长尾配件机会 |

---

## 消费电子/配件类

| Subreddit | 适用场景 |
|-----------|---------|
| r/apple | AirPods/配件机会 |
| r/Android | 安卓生态配件 |
| r/oculus | VR 配件 |
| r/razer / r/MechanicalKeyboards | 外设配件 |

---

## 使用建议

1. **优先选高月活 subreddit**：信号密度高，样本量大
2. **组合使用**：通用类（MechanicAdvice）+ 垂直类（Cummins）搭配
3. **避免过于小众的 subreddit**：信号太少，不足以支撑决策
4. **新增 subreddit 的标准**：订阅数 > 1万，且近期有活跃讨论

---

## 快速验证 Subreddit 是否活跃

在浏览器访问：`https://old.reddit.com/r/<subreddit>/new.json?limit=10`

若返回 JSON 且有近期帖子，说明该 subreddit 活跃且可抓取。
