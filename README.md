# 占星本命盘渲染器

Astro-Seek 风格本命盘星图生成 + 专业占星计算引擎。

## 功能

- **本命盘计算**：基于 kerykeion + 瑞士星历表，普拉西度宫制
- **Astro-Seek 风格 PNG 星图**：六层同心环，相位线，四轴标注，星座色块
- **完整文字报告**：行星位置、相位（紧密/宽松）、格局检测（T三角/Yod/大十字/大风筝）、琼斯格局

## 依赖

```bash
pip install kerykeion matplotlib numpy pyswisseph pytz
```

瑞士星历表文件需放在 `/usr/share/ephe/`。

## 用法

```bash
# 排盘 + 出图
python3.11 generate_chart.py "名字" 年 月 日 时 分 纬度 经度 城市

# 例
python3.11 generate_chart.py "测试" 1990 5 20 14 30 31.2 121.5 上海
```

输出：文字星盘报告 + `/tmp/名字_chart.png`

## 文件

| 文件 | 说明 |
|------|------|
| `natal_core.py` | 本命盘计算引擎（kerykeion + 相位/格局/琼斯） |
| `astroseek_renderer.py` | Astro-Seek 风格 PNG 星图渲染器 |
| `generate_chart.py` | 一键入口：文字报告 + 星图 |
