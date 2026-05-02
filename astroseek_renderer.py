#!/usr/bin/env python3.11
"""
Astro-Seek 风格本命盘渲染器 v1.0
依据 natal_chart_visual_spec.md v1.0 实现。
依赖: matplotlib, numpy

坐标约定
--------
- 屏幕角度: 0°=正东(右), 90°=正北(上), 逆时针为正
- ASC 锚定在屏幕 180° (9点钟方向, 圆盘正左)
- screen_angle = (180 + (longitude - asc_longitude)) % 360
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import math
import matplotlib
matplotlib.use('Agg')  # 无头模式
import matplotlib.pyplot as plt
from matplotlib.patches import Wedge, Circle

# ============================================================
# 1. 常量配置区
# ============================================================

# 环层半径 (R_OUTER = 1.0)
R_OUTER     = 1.000   # 外刻度环外缘
R_TICK_INNER = 0.920  # 外刻度环内缘 = 黄道带外缘
R_ZODIAC_IN = 0.780   # 黄道带内缘
R_PLANET    = 0.700   # 行星标注层中心
R_HOUSE_OUT = 0.620   # 宫位编号环外缘
R_HOUSE_IN  = 0.550   # 宫位编号环内缘 = 相位盘外缘
R_ASPECT_END = 0.540  # 相位线连接点

# 颜色
COLOR_BG = "#FFFFFF"
COLOR_LINE_MAIN = "#000000"
COLOR_LINE_THIN = "#000000"
COLOR_WATERMARK = "#999999"

ELEMENT_COLORS = {
    "fire":  "#B23B2A",
    "earth": "#5C7A3C",
    "air":   "#C19A1C",
    "water": "#1F4788",
}

ELEMENT_BG = {
    "fire":  "#FAEAE0",
    "earth": "#F2EFD9",
    "air":   "#F5EFD8",
    "water": "#F4E8DC",
}
USE_ELEMENT_BG = True

ASPECT_STYLE = {
    "conjunction":   (None, 0, "-", 8),
    "opposition":    ("#D62828", 2.0, "-", 8),
    "trine":         ("#1F5FBF", 2.0, "-", 7),
    "square":        ("#D62828", 1.5, "-", 7),
    "sextile":       ("#1F5FBF", 1.0, "-", 5),
    "quincunx":      ("#3D7A3D", 1.0, "-", 3),
    "semisquare":    ("#D62828", 0.6, (0, (4, 2)), 2),
    "semisextile":   ("#1F5FBF", 0.6, (0, (4, 2)), 2),
    "sesquiquad":    ("#D62828", 0.6, (0, (1, 2)), 2),
    "quintile":      ("#3D7A3D", 0.6, (0, (4, 2)), 2),
}

# 星座 / 元素
SIGNS = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo",
         "Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"]

SIGN_GLYPH = {
    "Aries":"♈","Taurus":"♉","Gemini":"♊","Cancer":"♋",
    "Leo":"♌","Virgo":"♍","Libra":"♎","Scorpio":"♏",
    "Sagittarius":"♐","Capricorn":"♑","Aquarius":"♒","Pisces":"♓",
}

SIGN_ELEMENT = {
    "Aries":"fire","Leo":"fire","Sagittarius":"fire",
    "Taurus":"earth","Virgo":"earth","Capricorn":"earth",
    "Gemini":"air","Libra":"air","Aquarius":"air",
    "Cancer":"water","Scorpio":"water","Pisces":"water",
}

PLANET_GLYPH = {
    "Sun":"☉","Moon":"☽","Mercury":"☿","Venus":"♀","Mars":"♂",
    "Jupiter":"♃","Saturn":"♄","Uranus":"♅","Neptune":"♆","Pluto":"♇",
    "NorthNode":"☊","Chiron":"⚷","SouthNode":"☋","Lilith":"⚸","Fortune":"⊗","Vertex":"Vx",
}


# ============================================================
# 2. 数据结构
# ============================================================

@dataclass
class Planet:
    name: str
    longitude: float       # 黄经 0-360
    retrograde: bool = False

    @property
    def glyph(self) -> str:
        return PLANET_GLYPH.get(self.name, "?")

    @property
    def sign(self) -> str:
        return SIGNS[int(self.longitude // 30) % 12]

    @property
    def degree_in_sign(self) -> Tuple[int, int]:
        deg = self.longitude % 30
        d = int(deg)
        m = int(round((deg - d) * 60))
        if m == 60:
            d += 1; m = 0
        return d, m

    @property
    def element_color(self) -> str:
        return ELEMENT_COLORS[SIGN_ELEMENT[self.sign]]


@dataclass
class Aspect:
    p1: str
    p2: str
    type: str   # 'trine','square','conjunction'...


@dataclass
class ChartData:
    asc: float
    mc: float
    house_cusps: List[float]     # 12宫始度数
    planets: List[Planet]
    aspects: List[Aspect] = field(default_factory=list)
    axis_nodes: List[Planet] = field(default_factory=list)  # 四轴点位(仅相位线用)
    title: Optional[str] = None


# ============================================================
# 3. 坐标转换
# ============================================================

def lon_to_screen_deg(longitude: float, asc: float) -> float:
    """黄经 → 屏幕角度(度)"""
    return (180.0 + (longitude - asc)) % 360.0


def polar_to_xy(angle_deg: float, r: float) -> Tuple[float, float]:
    a = math.radians(angle_deg)
    return r * math.cos(a), r * math.sin(a)


# ============================================================
# 4. 各图层绘制函数
# ============================================================

def draw_zodiac_band(ax, asc: float):
    """L2 黄道十二宫: 12个30°扇形 + 星座符号"""
    for i, sign in enumerate(SIGNS):
        sign_start_lon = i * 30.0
        a_start = lon_to_screen_deg(sign_start_lon, asc)
        a_end = lon_to_screen_deg(sign_start_lon + 30, asc)
        theta1 = a_start
        theta2 = (a_start + 30) % 360
        if theta2 < theta1:
            theta2 += 360

        facecolor = ELEMENT_BG[SIGN_ELEMENT[sign]] if USE_ELEMENT_BG else "white"
        wedge = Wedge(
            (0, 0), R_TICK_INNER,
            theta1, theta2,
            width=R_TICK_INNER - R_ZODIAC_IN,
            facecolor=facecolor,
            edgecolor=COLOR_LINE_THIN,
            linewidth=0.4,
            zorder=2,
        )
        ax.add_patch(wedge)

        # 星座符号
        mid_lon = sign_start_lon + 15
        mid_screen = lon_to_screen_deg(mid_lon, asc)
        r_glyph = (R_TICK_INNER + R_ZODIAC_IN) / 2
        x, y = polar_to_xy(mid_screen, r_glyph)
        ax.text(x, y, SIGN_GLYPH[sign],
                ha="center", va="center",
                fontsize=22, color=ELEMENT_COLORS[SIGN_ELEMENT[sign]],
                zorder=6, fontfamily="DejaVu Sans")


def draw_ticks(ax, asc: float):
    """L1 外圈刻度: 每1°短线, 每5°中线, 每10°长线"""
    for deg in range(360):
        lon = float(deg)
        screen = lon_to_screen_deg(lon, asc)
        if deg % 30 == 0:
            tick_len = (R_OUTER - R_TICK_INNER) * 1.0
            lw = 1.0
        elif deg % 10 == 0:
            tick_len = (R_OUTER - R_TICK_INNER) * 0.75
            lw = 0.6
        elif deg % 5 == 0:
            tick_len = (R_OUTER - R_TICK_INNER) * 0.50
            lw = 0.4
        else:
            tick_len = (R_OUTER - R_TICK_INNER) * 0.25
            lw = 0.3
        r_inner = R_OUTER - tick_len
        x1, y1 = polar_to_xy(screen, r_inner)
        x2, y2 = polar_to_xy(screen, R_OUTER)
        ax.plot([x1, x2], [y1, y2],
                color=COLOR_LINE_MAIN, lw=lw, zorder=4, solid_capstyle="butt")


def draw_circles(ax):
    """四道主圆环边界"""
    for r in [R_OUTER, R_TICK_INNER, R_ZODIAC_IN, R_HOUSE_OUT, R_HOUSE_IN]:
        c = Circle((0, 0), r, fill=False,
                   edgecolor=COLOR_LINE_MAIN, linewidth=0.7, zorder=3)
        ax.add_patch(c)


def draw_houses(ax, cusps: List[float], asc: float):
    """L4 宫位环: 宫始线 + 宫位编号 1-12"""
    # 宫始线（跳过四轴位置，由draw_axes画）
    for i, cusp in enumerate(cusps):
        screen = lon_to_screen_deg(cusp, asc)
        x_in, y_in = polar_to_xy(screen, R_HOUSE_IN)
        x_out, y_out = polar_to_xy(screen, R_ZODIAC_IN)
        if i in (0, 3, 6, 9):   # 四轴
            continue
        ax.plot([x_in, x_out], [y_in, y_out],
                color=COLOR_LINE_THIN, lw=0.5, zorder=4)

    # 宫位编号
    for i in range(12):
        start = cusps[i]
        end = cusps[(i + 1) % 12]
        span = (end - start) % 360
        mid_lon = (start + span / 2) % 360
        mid_screen = lon_to_screen_deg(mid_lon, asc)
        r_num = (R_HOUSE_OUT + R_HOUSE_IN) / 2
        x, y = polar_to_xy(mid_screen, r_num)
        ax.text(x, y, str(i + 1),
                ha="center", va="center",
                fontsize=11, color=COLOR_LINE_MAIN,
                fontfamily="serif", zorder=6)


def draw_axes(ax, asc: float, mc: float, dsc: float, ic: float):
    """ASC/MC/DSC/IC 四轴粗线 + 标签 + 度数"""
    axes_data = [
        (asc, "ASC"), (dsc, "DSC"),
        (mc, "MC"), (ic, "IC"),
    ]
    for lon, label in axes_data:
        screen = lon_to_screen_deg(lon, asc)
        # 粗轴线（贯穿到外缘）
        x1, y1 = polar_to_xy(screen, 0)
        x2, y2 = polar_to_xy(screen, R_OUTER + 0.015)
        ax.plot([x1, x2], [y1, y2],
                color=COLOR_LINE_MAIN, lw=2.0, zorder=8,
                solid_capstyle="round")

        # 标签
        x_lbl, y_lbl = polar_to_xy(screen, R_HOUSE_OUT + 0.015)
        ax.text(x_lbl, y_lbl, label,
                ha="center", va="center",
                fontsize=10, fontweight="bold",
                color=COLOR_LINE_MAIN, zorder=10,
                fontfamily="sans-serif",
                bbox=dict(facecolor="white", edgecolor="none",
                          pad=1.5, alpha=0.9))

        # 外圈轴位度数
        sign = SIGNS[int(lon // 30) % 12]
        deg = lon % 30
        d = int(deg); m = int(round((deg - d) * 60))
        if m == 60: d += 1; m = 0
        deg_str = f"{SIGN_GLYPH[sign]} {d}°{m:02d}'"
        x_d, y_d = polar_to_xy(screen, R_OUTER + 0.06)
        ax.text(x_d, y_d, deg_str,
                ha="center", va="center",
                fontsize=9, color=COLOR_LINE_MAIN,
                fontfamily="DejaVu Sans", zorder=10)


def _resolve_collisions(planets: List[Planet], threshold: float = 8.0
                        ) -> List[Tuple[Planet, float]]:
    """聚星错位：先聚类再对称分配径向偏移，多星均匀散开"""
    sorted_p = sorted(planets, key=lambda p: p.longitude)
    n = len(sorted_p)
    base_r = R_PLANET
    step = 0.04

    # Step 1: 找所有聚星簇（连续行星间距 < threshold）
    clusters = []          # [(start_idx, end_idx), ...]
    i = 0
    while i < n:
        j = i
        while j + 1 < n:
            gap = (sorted_p[j + 1].longitude - sorted_p[j].longitude) % 360
            if gap < threshold:
                j += 1
            else:
                break
        if j > i:  # 至少2颗星聚在一起
            clusters.append((i, j))
        i = j + 1

    # Step 2: 为每颗星分配半径（默认 base_r，聚星簇内对称错开）
    radii = {p.name: base_r for p in sorted_p}
    for start, end in clusters:
        size = end - start + 1
        # 对称偏移：3颗 → [-1, 0, 1], 4颗 → [-1.5, -0.5, 0.5, 1.5]
        half = (size - 1) / 2.0
        for k in range(size):
            offset = (k - half) * step
            radii[sorted_p[start + k].name] = base_r + offset

    return [(p, radii[p.name]) for p in sorted_p]


def _draw_pluto_glyph(ax, x, y, size, color, zorder=12):
    """手绘标准冥王星符号：圆 + 十字底 + 新月顶 (不依赖字体)"""
    from matplotlib.patches import Arc, Circle as MplCircle
    r = size * 0.45        # 圆半径（数据坐标）
    lw = 1.5               # 线宽（点数！不能用数据坐标）
    # 圆
    ax.add_patch(MplCircle((x, y), r, fill=False, edgecolor=color, lw=lw, zorder=zorder))
    # 十字底
    y1 = y - r
    y2 = y - r - size * 0.5
    y_bar = y - r - size * 0.25
    ax.plot([x, x], [y1, y2], color=color, lw=lw, solid_capstyle='round', zorder=zorder)
    x_bar = size * 0.18
    ax.plot([x - x_bar, x + x_bar], [y_bar, y_bar], color=color, lw=lw, solid_capstyle='round', zorder=zorder)
    # 新月顶
    a_size = r * 2.8
    ax.add_patch(Arc((x, y), a_size, a_size, angle=0, theta1=200, theta2=340,
                     color=color, lw=lw, zorder=zorder))


def draw_planets(ax, planets: List[Planet], asc: float):
    """L3 行星标注 + 退行标记 + 引导线"""
    placements = _resolve_collisions(planets)

    for p, r in placements:
        screen = lon_to_screen_deg(p.longitude, asc)
        x, y = polar_to_xy(screen, r)

        # 行星符号
        if p.name == 'Pluto':
            _draw_pluto_glyph(ax, x, y, 0.04, p.element_color)
        else:
            ax.text(x, y, p.glyph,
                    ha="center", va="center",
                    fontsize=16, color=p.element_color,
                    fontfamily="DejaVu Sans", zorder=12)

        # 退行 R
        if p.retrograde:
            x_r, y_r = polar_to_xy(screen, r - 0.025)
            ax.text(x_r + 0.018, y_r, "R",
                    ha="left", va="center",
                    fontsize=7, color=p.element_color,
                    fontfamily="serif", zorder=12)

        # 引导线
        x_tick, y_tick = polar_to_xy(screen, R_ZODIAC_IN - 0.005)
        x_top, y_top = polar_to_xy(screen, r + 0.025)
        ax.plot([x_top, x_tick], [y_top, y_tick],
                color="#888", lw=0.3, zorder=5)


def draw_aspects(ax, planets: List[Planet], aspects: List[Aspect],
                 axis_nodes: List[Planet], asc: float):
    """L5 中央相位连线（含行星-四轴）"""
    pdict = {p.name: p for p in planets}
    for a in axis_nodes:
        pdict[a.name] = a
    order = ["semisextile","semisquare","sesquiquad","quintile",
             "quincunx","sextile","square","trine","opposition"]
    aspects_sorted = sorted(
        [a for a in aspects if a.type in ASPECT_STYLE and a.type != "conjunction"],
        key=lambda a: order.index(a.type) if a.type in order else 0
    )

    for asp in aspects_sorted:
        p1 = pdict.get(asp.p1); p2 = pdict.get(asp.p2)
        if p1 is None or p2 is None:
            continue
        color, lw, ls, _orb = ASPECT_STYLE[asp.type]
        if color is None:
            continue
        a1 = lon_to_screen_deg(p1.longitude, asc)
        a2 = lon_to_screen_deg(p2.longitude, asc)
        x1, y1 = polar_to_xy(a1, R_ASPECT_END)
        x2, y2 = polar_to_xy(a2, R_ASPECT_END)
        ax.plot([x1, x2], [y1, y2],
                color=color, lw=lw, linestyle=ls, zorder=7,
                solid_capstyle="round")


def draw_watermark(ax):
    ax.text(0.99, -1.04, "Online horoscopes",
            ha="right", va="bottom", fontsize=8,
            color=COLOR_WATERMARK, transform=ax.transData)
    ax.text(0.99, -1.075, "Astro-Seek.com",
            ha="right", va="bottom", fontsize=7,
            color=COLOR_WATERMARK, transform=ax.transData)


def draw_planet_degrees_outer(ax, planets: List[Planet], asc: float, mc: float):
    """在最外圈标注行星度数，簇内纯径向上下排列（不横排），避开四轴"""
    sorted_p = sorted(planets, key=lambda p: p.longitude)
    n = len(sorted_p)
    base_r = R_OUTER + 0.12
    step_r = 0.08         # 径向步长（簇内行星度数统一间距）

    # 找簇（连续间距 < 5°）
    clusters = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n:
            if (sorted_p[j+1].longitude - sorted_p[j].longitude) % 360 < 5.0:
                j += 1
            else:
                break
        if j > i:
            clusters.append((i, j))
        i = j + 1

    # 四轴
    axes_lon = {asc % 360, (asc+180) % 360, mc % 360, (mc+180) % 360}

    # 纯径向分配（不调角度）
    radii = {p.name: base_r for p in sorted_p}
    for start, end in clusters:
        size = end - start + 1
        half = (size - 1) / 2.0
        for k in range(size):
            p = sorted_p[start + k]
            radii[p.name] = base_r + (k - half) * step_r

    # 绘制
    for p in sorted_p:
        r_deg = radii[p.name]
        # 近轴额外外推（阈值 8°，因为轴度数标签宽约 6°）
        for ax_lon in axes_lon:
            if abs((p.longitude - ax_lon + 180) % 360 - 180) < 8.0:
                r_deg += 0.06
                break
        screen = lon_to_screen_deg(p.longitude, asc)
        x, y = polar_to_xy(screen, r_deg)
        d, m = p.degree_in_sign
        label = f"{SIGN_GLYPH[p.sign]}{d}\u00b0{m:02d}'"
        ax.text(x, y, label,
                ha="center", va="center",
                fontsize=6.5, color=p.element_color,
                fontfamily="DejaVu Sans", zorder=11)


# ============================================================
# 5. 主渲染函数
# ============================================================

def render_chart(chart: ChartData,
                 output_path: str,
                 size_inches: float = 10.0,
                 dpi: int = 150) -> None:
    fig, ax = plt.subplots(figsize=(size_inches, size_inches), dpi=dpi)
    ax.set_xlim(-1.12, 1.12)
    ax.set_ylim(-1.12, 1.12)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patch.set_facecolor(COLOR_BG)

    dsc = (chart.asc + 180) % 360
    ic = (chart.mc + 180) % 360

    # 按图层顺序绘制
    draw_zodiac_band(ax, chart.asc)
    draw_circles(ax)
    draw_ticks(ax, chart.asc)
    draw_houses(ax, chart.house_cusps, chart.asc)
    draw_aspects(ax, chart.planets, chart.aspects, chart.axis_nodes, chart.asc)
    draw_axes(ax, chart.asc, chart.mc, dsc, ic)
    draw_planets(ax, chart.planets, chart.asc)
    draw_planet_degrees_outer(ax, chart.planets, chart.asc, chart.mc)
    # draw_watermark(ax)   # 水印已移除

    if chart.title:
        ax.text(0, 1.10, chart.title,
                ha="center", va="bottom", fontsize=12,
                color=COLOR_LINE_MAIN, fontfamily="serif")

    plt.savefig(output_path, dpi=dpi, bbox_inches="tight",
                facecolor=COLOR_BG, pad_inches=0.05)
    plt.close(fig)


# ============================================================
# 6. 工具函数
# ============================================================

# ============================================================
# 7. 示例 & 测试
# ============================================================




# ============================================================
# 8. natal_core 桥接函数
# ============================================================

# natal_core 行星名 → 渲染器行星名
_NC_PLANET_MAP = {
    'Sun':'Sun','Moon':'Moon','Mercury':'Mercury','Venus':'Venus',
    'Mars':'Mars','Jupiter':'Jupiter','Saturn':'Saturn',
    'Uranus':'Uranus','Neptune':'Neptune','Pluto':'Pluto',
    'True_Node':'NorthNode','Chiron':'Chiron','True_South_Node':'SouthNode',
}

# 相位里的中文名 → 英文
_NC_ZH_POINT = {
    '太阳':'Sun','月亮':'Moon','水星':'Mercury','金星':'Venus',
    '火星':'Mars','木星':'Jupiter','土星':'Saturn',
     '天王星':'Uranus','海王星':'Neptune','冥王星':'Pluto',
     '南交点':'SouthNode',
     '北交点':'NorthNode','凯龙星':'Chiron',
    '上升点':'Ascendant','下降点':'Descendant',
    '中天':'Medium_Coeli','天底':'Imum_Coeli',
}

# 相位类型中文→英文
_NC_ZH_ASPECT = {
    '合相':'conjunction','对分相':'opposition','四分相':'square',
    '三分相':'trine','六分相':'sextile','梅花相位':'quincunx',
    '八分相':'semisquare','补八分相':'sesquiquad',
}


def from_natal_core(calc_data: dict) -> ChartData:
    """将 natal_core.compute_natal_chart() 的输出转为 ChartData"""

    # 行星
    planets = []
    planet_names = set()
    for p in calc_data['planets']:
        en = _NC_PLANET_MAP.get(p['name'], p['name'])
        planets.append(Planet(en, p['abs_pos'],
                              retrograde=p.get('retrograde', False)))
        planet_names.add(en)

    # 四轴节点（仅用于相位线，不画符号/度数）
    axes = calc_data['axes']
    asc_val = axes['上升点']['abs_pos']
    mc_val = axes['中天']['abs_pos']
    axis_nodes = [
        Planet('Ascendant', asc_val),
        Planet('Descendant', (asc_val + 180) % 360),
        Planet('Medium_Coeli', mc_val),
        Planet('Imum_Coeli', (mc_val + 180) % 360),
    ]

    # 相位：允许行星-行星、行星-四轴，跳过四轴-四轴
    all_point_names = planet_names | {a.name for a in axis_nodes}
    aspects = []
    for a in calc_data['aspects']:
        if not a.get('display', True):
            continue
        p1 = _NC_ZH_POINT.get(a['p1'], a['p1'])
        p2 = _NC_ZH_POINT.get(a['p2'], a['p2'])
        if p1 not in all_point_names or p2 not in all_point_names:
            continue
        if p1 not in planet_names and p2 not in planet_names:
            continue   # 跳过四轴-四轴相位
        atype = _NC_ZH_ASPECT.get(a['aspect_name'], a['aspect_name'])
        aspects.append(Aspect(p1, p2, atype))

    # 宫头——从 kerykeion raw_json 提取（和文字报告同源）
    raw = calc_data.get('raw_json', {})
    KR_SIGNS = {'Ari': 0, 'Tau': 1, 'Gem': 2, 'Can': 3, 'Leo': 4, 'Vir': 5,
                'Lib': 6, 'Sco': 7, 'Sag': 8, 'Cap': 9, 'Aqu': 10, 'Pis': 11}
    house_keys = ['first_house', 'second_house', 'third_house', 'fourth_house',
                  'fifth_house', 'sixth_house', 'seventh_house', 'eighth_house',
                  'ninth_house', 'tenth_house', 'eleventh_house', 'twelfth_house']
    cusps = []
    for k in house_keys:
        h = raw.get(k, {})
        sign_idx = KR_SIGNS.get(h.get('sign', ''), 0)
        cusps.append(sign_idx * 30 + h.get('position', 0))

    return ChartData(
        asc=asc_val,
        mc=mc_val,
        house_cusps=list(cusps),
        planets=planets,
        aspects=aspects,
        axis_nodes=axis_nodes,
    )
