#!/usr/bin/env python3
"""
本命盘计算核心 - 基于kerykeion开源库
kerykeion底层调用swisseph，提供准确的行星位置、四轴、宫位等原始数据
我们只负责：相位计算、格局检测、格式化输出
"""
import json, math
from kerykeion import AstrologicalSubject

# ==================== 常量 ====================
CLUSTER_THRESHOLD = 10.0   # 琼斯格局：10°聚类桶检测的最小间隙阈值
MIN_ISOLATION = 60.0       # 琼斯格局：提手隔离度阈值
SIGN_ZH = ['白羊座','金牛座','双子座','巨蟹座','狮子座','处女座',
           '天秤座','天蝎座','射手座','摩羯座','水瓶座','双鱼座']

ASPECT_NAMES = {
    0: '合相', 30: '半六分相', 45: '八分相', 60: '六分相',
    90: '四分相', 120: '三分相', 135: '补八分相', 150: '梅花相位', 180: '对分相'
}

ASPECT_ORBS = {
    0: 10, 30: 3, 45: 2, 60: 5, 90: 7, 120: 6, 135: 2, 150: 3, 180: 7
}

# 主要相位角度（只显示这些）
MAJOR_ASPECTS = [0, 60, 90, 120, 150, 180]

# 宫位英文→中文
HOUSE_ZH = ['第1宫','第2宫','第3宫','第4宫','第5宫','第6宫',
            '第7宫','第8宫','第9宫','第10宫','第11宫','第12宫']
HOUSE_MAP = {
    'First_House': 1, 'Second_House': 2, 'Third_House': 3,
    'Fourth_House': 4, 'Fifth_House': 5, 'Sixth_House': 6,
    'Seventh_House': 7, 'Eighth_House': 8, 'Ninth_House': 9,
    'Tenth_House': 10, 'Eleventh_House': 11, 'Twelfth_House': 12,
}

MOON_PHASE_ZH = {
    1: '新月', 2: '蛾眉月', 3: '上弦月', 4: '盈凸月',
    5: '满月', 6: '亏凸月', 7: '下弦月', 8: '残月',
}
JONES_NAMES = ['Splash','Bundle','Bowl','Bucket','See-Saw','Locomotive','Splay']
JONES_ZH = ['Splash(散落型)','Bundle(提桶型)','Bowl(碗型)','Bucket(簸箕型)','See-Saw(跷跷板型)','Locomotive(火车头型)','Splay(扩张型)']

def calc_planets(subject):
    """从kerykeion提取行星位置"""
    d = json.loads(subject.json())
    planets = []
    names = ['sun','moon','mercury','venus','mars','jupiter','saturn','uranus','neptune','pluto']
    for key in names:
        p = d[key]
        h = p['house']
        house_str = HOUSE_ZH[HOUSE_MAP[h] - 1] if isinstance(h, str) and h in HOUSE_MAP else str(h)
        planets.append({
            'name': p.get('name', key),
            'zh_name': {'Sun':'太阳','Moon':'月亮','Mercury':'水星','Venus':'金星',
                       'Mars':'火星','Jupiter':'木星','Saturn':'土星','Uranus':'天王星',
                       'Neptune':'海王星','Pluto':'冥王星'}.get(p.get('name', ''), p.get('name', '')),
            'abs_pos': p['abs_pos'],
            'sign': p['sign'],
            'sign_zh': SIGN_ZH[p['sign_num']],
            'pos_in_sign': p['position'],
            'house': house_str,
            'retrograde': p.get('retrograde', False),
            'sign_num': p['sign_num'],
        })

    # 北交点
    tn = d['true_north_lunar_node']
    tn_house = HOUSE_ZH[HOUSE_MAP[tn['house']] - 1] if isinstance(tn['house'], str) and tn['house'] in HOUSE_MAP else str(tn['house'])
    planets.append({
        'name': 'True_Node', 'zh_name': '北交点',
        'abs_pos': tn['abs_pos'], 'sign': tn['sign'],
        'sign_zh': SIGN_ZH[tn['sign_num']], 'pos_in_sign': tn['position'],
        'house': tn_house,
        'retrograde': tn.get('retrograde', False),
        'sign_num': tn['sign_num'],
    })

    # 南交点（从北交点+180°推导，宫位=北交宫位+6）
    sn_abs = (tn['abs_pos'] + 180) % 360
    sn_sign_num = int(sn_abs // 30)
    sn_pos = sn_abs % 30
    sn_house_num = (HOUSE_MAP[tn['house']] + 5) % 12 + 1 if isinstance(tn['house'], str) and tn['house'] in HOUSE_MAP else 1
    planets.append({
        'name': 'True_South_Node', 'zh_name': '南交点',
        'abs_pos': sn_abs, 'sign': SIGN_ZH[sn_sign_num][:3].upper(),
        'sign_zh': SIGN_ZH[sn_sign_num], 'pos_in_sign': sn_pos,
        'house': HOUSE_ZH[sn_house_num - 1],
        'retrograde': False, 'sign_num': sn_sign_num,
    })

    # 凯龙星
    ch = d['chiron']
    ch_house = HOUSE_ZH[HOUSE_MAP[ch['house']] - 1] if isinstance(ch['house'], str) and ch['house'] in HOUSE_MAP else str(ch['house'])
    planets.append({
        'name': 'Chiron', 'zh_name': '凯龙星',
        'abs_pos': ch['abs_pos'], 'sign': ch['sign'],
        'sign_zh': SIGN_ZH[ch['sign_num']], 'pos_in_sign': ch['position'],
        'house': ch_house, 'retrograde': ch.get('retrograde', False),
        'sign_num': ch['sign_num'],
    })
    return planets

def calc_axes(subject):
    """从kerykeion提取四轴"""
    d = json.loads(subject.json())
    axes = {}
    for key, zh in [('ascendant','上升点'), ('descendant','下降点'), 
                     ('medium_coeli','中天'), ('imum_coeli','天底')]:
        a = d[key]
        axes[zh] = {
            'abs_pos': a['abs_pos'],
            'sign_zh': SIGN_ZH[a['sign_num']],
            'pos_in_sign': a['position'],
        }
    return axes

def calc_moon_phase(subject):
    """提取月相"""
    d = json.loads(subject.json())
    lp = d['lunar_phase']
    deg = lp['degrees_between_s_m']
    phase_num = int(deg // 45) + 1
    phase_name = lp['moon_phase_name']
    return deg, phase_num, phase_name

def calc_aspects(planets, axes):
    """计算所有相位（包括四轴与行星之间）"""
    all_points = []
    for p in planets:
        all_points.append(('planet', p))
    for zh, a in axes.items():
        all_points.append(('axis', {'zh_name': zh, 'abs_pos': a['abs_pos']}))

    aspects = []
    for i in range(len(all_points)):
        for j in range(i+1, len(all_points)):
            t1, p1 = all_points[i]
            t2, p2 = all_points[j]

            # 四轴之间不计算相位
            if t1 == 'axis' and t2 == 'axis':
                continue

            a1, a2 = p1['abs_pos'], p2['abs_pos']
            diff = abs(a1 - a2) % 360
            orb = min(diff, 360 - diff)

            for angle, max_orb in ASPECT_ORBS.items():
                if abs(orb - angle) <= max_orb:
                    n1 = p1['zh_name']
                    n2 = p2['zh_name']

                    # 南北交之间的180°不显示
                    display = True
                    if ((n1 == '北交点' and n2 == '南交点') or (n1 == '南交点' and n2 == '北交点')) and angle == 180:
                        display = False

                    aspects.append({
                        'p1': n1, 'p2': n2,
                        'aspect': angle, 'aspect_name': ASPECT_NAMES[angle],
                        'orb': round(orb - angle, 2) if orb > angle else round(angle - orb, 2),
                        'display': display,
                        't1': t1, 't2': t2,
                    })
                    break

    aspects.sort(key=lambda x: x['orb'])
    return aspects

def _pos_diff(p1, p2, pos):
    """计算两点之间的最小角度差"""
    d = abs(pos[p1] - pos[p2]) % 360
    return min(d, 360 - d)

def _is_axis(name):
    """判断是否为四轴点"""
    return name in ('上升点', '下降点', '中天', '天底')

def _is_pure_axis_group(group):
    """判断一组点是否全部是四轴"""
    return all(_is_axis(n) for n in group)

def _dedup_groups(groups):
    """去重：用frozenset判断集合是否相同"""
    seen = []
    result = []
    for g in groups:
        fs = frozenset(g)
        if fs not in seen:
            seen.append(fs)
            result.append(g)
    return result


def _cluster_planets(positions, gap_threshold=60):
    """
    将绝对位置列表按间距分组。
    相邻位置间距 >= gap_threshold 视为分界线。
    返回: list of list of float（每个cluster是一个位置列表，按角度顺序）
    """
    if not positions:
        return []
    sorted_pos = sorted(positions)
    n = len(sorted_pos)
    clusters = []
    current = [sorted_pos[0]]

    for i in range(1, n):
        gap = sorted_pos[i] - sorted_pos[i-1]
        if gap >= gap_threshold:
            clusters.append(current)
            current = [sorted_pos[i]]
        else:
            current.append(sorted_pos[i])

    # 最后一个cluster，考虑循环
    wrap_gap = (sorted_pos[0] + 360) - sorted_pos[-1]
    if wrap_gap >= gap_threshold and clusters:
        clusters.append(current)
    elif clusters:
        clusters[-1].extend(current)
    else:
        clusters.append(current)

    return clusters


def detect_patterns(planets, aspects, axes):
    """检测相位格局——所有点参与，但每组至少要有1颗实际行星（10大行星+凯龙）"""
    patterns = {'grand_trine': [], 't_square': [], 'yod': [], 'grand_cross': [], 'kite': []}

    # 实际行星名单
    real_planet_names = [
        '太阳','月亮','水星','金星','火星','木星','土星','天王星','海王星','冥王星','凯龙星'
    ]

    # 所有参与点：10大行星+凯龙+南北交+四轴
    all_names = set()
    for p in planets:
        all_names.add(p['zh_name'])
    for zh in axes:
        all_names.add(zh)

    # 获取位置
    pos = {}
    for p in planets:
        pos[p['zh_name']] = p['abs_pos']
    for zh, a in axes.items():
        pos[zh] = a['abs_pos']

    names_list = sorted(all_names)
    n = len(names_list)

    def has_real_planet(group):
        """检查一组中至少有一颗实际行星"""
        return any(n in real_planet_names for n in group)

    # 构建相位关系矩阵（所有相位都存，不按display过滤，供格局检测用）
    aspect_map = {}
    for a in aspects:
        if a['aspect'] not in MAJOR_ASPECTS:
            continue
        key = (a['p1'], a['p2'])
        aspect_map[key] = a['aspect']
        aspect_map[(a['p2'], a['p1'])] = a['aspect']

    def has_aspect(n1, n2, angle):
        key = (n1, n2)
        if key in aspect_map:
            return aspect_map[key] == angle
        return False

    # 大三角：3个点两两之间有120°相位
    for i in range(n):
        for j in range(i+1, n):
            for k in range(j+1, n):
                n1, n2, n3 = names_list[i], names_list[j], names_list[k]
                if _is_pure_axis_group([n1, n2, n3]):
                    continue
                if not has_real_planet([n1, n2, n3]):
                    continue
                if has_aspect(n1, n2, 120) and has_aspect(n2, n3, 120) and has_aspect(n3, n1, 120):
                    patterns['grand_trine'].append([n1, n2, n3])

    # T三角：共享顶点 + 两组90°（到顶点）+ 一组180°（底边）
    ts_groups = []
    for apex in names_list:
        for p1 in names_list:
            if p1 == apex: continue
            for p2 in names_list:
                if p2 == apex or p2 == p1: continue
                if _is_pure_axis_group([apex, p1, p2]):
                    continue
                if not has_real_planet([apex, p1, p2]):
                    continue
                if has_aspect(apex, p1, 90) and has_aspect(apex, p2, 90) and has_aspect(p1, p2, 180):
                    ts_groups.append([apex, p1, p2])
    patterns['t_square'] = _dedup_groups(ts_groups)

    # Yod：两组150° + 一组60°
    yod_groups = []
    for apex in names_list:
        for p1 in names_list:
            if p1 == apex: continue
            for p2 in names_list:
                if p2 == apex or p2 == p1: continue
                if _is_pure_axis_group([apex, p1, p2]):
                    continue
                if not has_real_planet([apex, p1, p2]):
                    continue
                if has_aspect(apex, p1, 150) and has_aspect(apex, p2, 150) and has_aspect(p1, p2, 60):
                    yod_groups.append([apex, p1, p2])
    patterns['yod'] = _dedup_groups(yod_groups)

    # 大十字：4个点，两组180°对分，4组90°四分
    gc_groups = []
    for i in range(n):
        for j in range(i+1, n):
            for k in range(j+1, n):
                for l in range(k+1, n):
                    n1, n2, n3, n4 = names_list[i], names_list[j], names_list[k], names_list[l]
                    if _is_pure_axis_group([n1, n2, n3, n4]):
                        continue
                    if not has_real_planet([n1, n2, n3, n4]):
                        continue
                    if (has_aspect(n1, n2, 180) and has_aspect(n3, n4, 180) and
                        has_aspect(n1, n3, 90) and has_aspect(n2, n4, 90)):
                        gc_groups.append([n1, n2, n3, n4])
                    elif (has_aspect(n1, n3, 180) and has_aspect(n2, n4, 180) and
                          has_aspect(n1, n2, 90) and has_aspect(n3, n4, 90)):
                        gc_groups.append([n1, n2, n3, n4])
                    elif (has_aspect(n1, n4, 180) and has_aspect(n2, n3, 180) and
                          has_aspect(n1, n2, 90) and has_aspect(n3, n4, 90)):
                        gc_groups.append([n1, n2, n3, n4])
    patterns['grand_cross'] = _dedup_groups(gc_groups)

    # 大风筝(Kite)：大三角 + 其中一颗与其对分的点
    kite_groups = []
    if patterns['grand_trine']:
        for gt in _dedup_groups(patterns['grand_trine']):
            for node in gt:
                for other in all_names:
                    if other in gt:
                        continue
                    if has_aspect(node, other, 180):
                        others = [n for n in gt if n != node]
                        kite = others + [node, other]
                        if has_real_planet(kite):
                            kite_groups.append(kite)
    patterns['kite'] = _dedup_groups(kite_groups)

    return patterns

def detect_empty_aspect_planets(planets, aspects):
    """检测空相行星：没有主要相位（5°范围内）的星体"""
    # 只用有名字的行星（排除四轴）
    planet_names = {p['zh_name'] for p in planets}

    # 收集所有有相位的行星
    has_phase = set()
    for a in aspects:
        if a['aspect'] not in MAJOR_ASPECTS:
            continue
        # 只考虑紧密相位 (orb <= 5)
        if a['orb'] > 5:
            continue
        if a['p1'] in planet_names:
            has_phase.add(a['p1'])
        if a['p2'] in planet_names:
            has_phase.add(a['p2'])

    empty = [p for p in planet_names if p not in has_phase]
    return sorted(empty)

def cluster_planets(planets_with_pos, orb=55):
    """动态聚类：相邻星间距 ≤ orb 时归为同一Cluster
    
    带容差的聚类：使用55°（5°容许度）代替硬60°阈值，
    模拟人类占星师肉眼看盘时的模糊容错能力。
    
    Args:
        planets_with_pos: [(name, abs_pos), ...] 已按abs_pos排序
        orb: 聚类阈值，默认55°
    
    Returns:
        clusters: 列表的列表，每个子列表是[(name, pos), ...]
        high_focus: 游离在主要形态外的孤星名称列表
        max_gap: 最大间隙
        gaps: 所有相邻间隙
    """
    n = len(planets_with_pos)
    # 计算所有相邻间隙
    gaps = []
    for i in range(n):
        nxt = planets_with_pos[(i + 1) % n]
        gap = (nxt[1] - planets_with_pos[i][1]) % 360
        gaps.append(gap)
    
    max_gap = max(gaps)
    
    # 按间隙 >= orb 切分Cluster
    clusters = []
    current = [planets_with_pos[0]]
    
    for i in range(1, n):
        prev_pos = planets_with_pos[i - 1][1]
        cur_pos = planets_with_pos[i][1]
        gap = (cur_pos - prev_pos) % 360
        
        if gap >= orb:
            # 当前gap足够大，开始新Cluster
            clusters.append(current)
            current = [planets_with_pos[i]]
        else:
            current.append(planets_with_pos[i])
    
    clusters.append(current)
    
    # 处理循环边界：如果最后一颗和第一颗之间gap < orb，合并首尾Cluster
    if len(clusters) > 1:
        wrap_gap = (planets_with_pos[0][1] - planets_with_pos[-1][1]) % 360
        if wrap_gap < orb:
            clusters[0] = clusters[-1] + clusters[0]
            clusters.pop()
    
    # 提取高焦点行星：单颗星独立成Cluster
    high_focus = [c[0][0] for c in clusters if len(c) == 1]
    
    return clusters, high_focus, max_gap, gaps


def cluster_span(cluster):
    """计算一个Cluster的跨度（最大经度差），正确处理跨360°边界的情况"""
    if len(cluster) <= 1:
        return 0
    positions = [p[1] for p in cluster]
    raw_span = max(positions) - min(positions)
    # 如果跨度 > 180°，说明跨越了360°边界，取环形对侧的真实跨度
    if raw_span > 180:
        return 360 - max(positions) + min(positions)
    return raw_span


def cluster_planets_no_wrap(planets_with_pos, orb=55):
    """不环形合并的聚类：只按相邻间隙切割，不合并首尾"""
    clusters = []
    current = [planets_with_pos[0]]
    for i in range(1, len(planets_with_pos)):
        gap = (planets_with_pos[i][1] - planets_with_pos[i-1][1]) % 360
        if gap >= orb:
            clusters.append(current)
            current = [planets_with_pos[i]]
        else:
            current.append(planets_with_pos[i])
    clusters.append(current)
    return clusters


def calculate_gaps(positions: list[float]) -> list[float]:
    """计算环形相邻gap列表。

    Args:
        positions: 已排序的10个行星绝对度数列表（0-360°）。

    Returns:
        相邻gap列表（环形，最后一个gap跨0°绕回第一个）。
    """
    if not positions:
        return []
    n = len(positions)
    gaps = []
    for i in range(n):
        nxt = (i + 1) % n
        gap = (positions[nxt] - positions[i]) % 360
        gaps.append(gap)
    return gaps


def find_major_gaps(gaps: list[float], threshold: float = 60.0) -> list[dict]:
    """找出所有 >= threshold 的大gap，按size降序排列。

    Args:
        gaps: 环形gap列表。
        threshold: 大gap阈值，默认60.0度。

    Returns:
        列表，每个元素为 {'index': int, 'size': float}，按size降序排列。
        只返回 >= threshold 的gap。
    """
    result = []
    for i, g in enumerate(gaps):
        if g >= threshold:
            result.append({'index': i, 'size': g})
    result.sort(key=lambda x: x['size'], reverse=True)
    return result


def split_into_two_groups(
    positions: list[float], major_gaps: list[dict]
) -> tuple[list[float], list[float]]:
    """按两个major_gap位置切割成两个组。

    Args:
        positions: 已排序的10个行星绝对度数列表（0-360°）。
        major_gaps: 两个major_gap的列表，每个含'index'键。

    Returns:
        (group_A, group_B)，每个组是positions的连续子集。
        gap在index i 表示在 positions[i] 和 positions[i+1] 之间切。
    """
    if len(major_gaps) < 2:
        return list(positions), []

    gap1_idx = major_gaps[0]['index']
    gap2_idx = major_gaps[1]['index']

    # 保证gap1_idx < gap2_idx
    if gap1_idx > gap2_idx:
        gap1_idx, gap2_idx = gap2_idx, gap1_idx

    n = len(positions)

    # Group A: positions[gap1_idx+1 .. gap2_idx]
    group_a = positions[gap1_idx + 1: gap2_idx + 1]

    # Group B: positions[gap2_idx+1 .. ] + positions[0 .. gap1_idx+1)
    # 注意：positions[gap2_idx+1:] 即 gap2_idx+1 到末尾
    # positions[:gap1_idx+1] 即开头到 gap1_idx（含）
    group_b = positions[gap2_idx + 1:] + positions[:gap1_idx + 1]

    return group_a, group_b


def calculate_body_span(gaps: list[float]) -> float:
    """计算行星弧（body span），即360 - 最大gap。

    Args:
        gaps: 环形gap列表。

    Returns:
        行星弧的度数。
    """
    if not gaps:
        return 0.0
    return 360.0 - max(gaps)


def check_handle(group_positions: list[float]) -> bool:
    """检查一个组是否为提手（handle）。

    提手条件：组内行星数 <= 2 且 组内跨度 <= 10°。
    组内跨度 = 组内最大度数 - 组内最小度数。

    Args:
        group_positions: 已排序的组内行星绝对度数列表。

    Returns:
        如果是提手返回True，否则返回False。
    """
    if len(group_positions) <= 2:
        if not group_positions:
            return False
        span = group_positions[-1] - group_positions[0]
        return span <= 10.0
    return False


def detect_jones(planets):
    """琼斯格局检测：只算10大行星，返回(类型, 描述, 高焦点行星列表, 变体信息)

    基于最终判定树，使用已有辅助函数：
    - calculate_gaps(), find_major_gaps(), split_into_two_groups()
    - calculate_body_span(), check_handle()
    """
    MAJOR_GAP_THRESHOLD = 60.0
    HANDLE_MAX_PLANETS = 2
    HANDLE_MAX_SPAN = 10.0
    SLING_MAX_SPAN = 130.0
    BOWL_MAX_SPAN = 190.0
    LOCOMOTIVE_MAX_SPAN = 250.0

    names_10 = ['太阳', '月亮', '水星', '金星', '火星', '木星', '土星', '天王星', '海王星', '冥王星']

    # 取10大行星并排序
    sorted_p = [(p['zh_name'], p['abs_pos']) for p in planets if p['zh_name'] in names_10]
    sorted_p.sort(key=lambda x: x[1])

    if len(sorted_p) != 10:
        return ('无法检测', '', [], '')

    positions = [p[1] for p in sorted_p]
    names = [p[0] for p in sorted_p]

    # 使用辅助函数计算
    gaps = calculate_gaps(positions)
    major_gaps = find_major_gaps(gaps, MAJOR_GAP_THRESHOLD)
    num_major = len(major_gaps)
    max_gap = max(gaps)
    body_span = calculate_body_span(gaps)

    high_focus = []
    variant_info = ''

    # ============ 判定树 ============

    # 3: num_major_gaps >= 3
    if num_major >= 3:
        # 双提手检测：按index排序的major_gap，检查相邻对
        major_by_index = sorted(major_gaps, key=lambda x: x['index'])
        double_handle = False
        handle_stars = []

        for i in range(len(major_by_index)):
            gap_curr = major_by_index[i]
            gap_next = major_by_index[(i + 1) % len(major_by_index)]

            # 相邻判断：gap_next的index = gap_curr的index + 1（环形）
            is_adjacent = (gap_next['index'] - gap_curr['index']) % len(gaps) == 1

            if is_adjacent:
                # 这两个相邻gap之间的行星组
                # gap_curr在positions[gap_curr['index']]和positions[gap_curr['index']+1]之间
                # gap_next在positions[gap_next['index']]和positions[gap_next['index']+1]之间
                # 由于相邻，gap_next['index'] == gap_curr['index'] + 1
                # 中间组 = positions[gap_curr['index']+1 .. gap_next['index']]
                # 即只有positions[gap_curr['index']+1]这一颗星
                mid_idx = gap_curr['index'] + 1
                if mid_idx < len(positions):
                    mid_group = [positions[mid_idx]]
                    mid_names = [names[mid_idx]]
                else:
                    mid_group = []
                    mid_names = []

                # 另一组 = 其余所有行星
                other_indices = list(range(gap_next['index'] + 1, len(positions))) + list(range(0, gap_curr['index'] + 1))
                other_group = [positions[idx] for idx in other_indices]
                other_names = [names[idx] for idx in other_indices]

                if check_handle(mid_group):
                    double_handle = True
                    handle_stars.extend(mid_names)
                if check_handle(other_group):
                    double_handle = True
                    handle_stars.extend(other_names)

        if double_handle:
            jones_type = 'Bucket(提桶型)'
            desc = f'双提手格局，最大空隙{max_gap:.1f}度'
            high_focus = list(set(handle_stars))
            variant_info = '双提手'
        else:
            jones_type = 'Splay(张开型)'
            desc = f'{num_major}个≥{MAJOR_GAP_THRESHOLD:.0f}度空隙，分散分布'
            for i in range(len(positions)):
                left = gaps[(i - 1) % len(gaps)]
                right = gaps[i]
                if left >= MAJOR_GAP_THRESHOLD and right >= MAJOR_GAP_THRESHOLD:
                    high_focus.append(names[i])
            if high_focus:
                variant_info = f'高焦点行星: {", ".join(high_focus)}'

    # 4: num_major_gaps == 2
    elif num_major == 2:
        group_a, group_b = split_into_two_groups(positions, major_gaps)
        len_a, len_b = len(group_a), len(group_b)
        handle_len = len_a if len_a < len_b else len_b
        bowl_group = group_b if len_a < len_b else group_a
        handle_group = group_a if len_a < len_b else group_b

        # 桶身跨度计算（处理跨0°）
        if len(bowl_group) >= 2:
            body_span_computed = bowl_group[-1] - bowl_group[0]
            if body_span_computed < 0:
                body_span_computed += 360.0
        else:
            body_span_computed = 0.0

        # 找出疑似把手星名字
        handle_names = []
        for pos in handle_group:
            if pos in positions:
                idx = positions.index(pos)
                handle_names.append(names[idx])

        # 【关键修正】先按分布比例决定方向
        # 1:9 或 2:8 → 极度不对称 → 优先判Bucket
        if handle_len <= 2:
            if body_span_computed <= BOWL_MAX_SPAN:
                # 桶身完好，判Bucket
                handle_span = 0.0
                if len(handle_group) >= 2:
                    handle_span = handle_group[-1] - handle_group[0]
                    if handle_span < 0:
                        handle_span += 360.0
                if handle_len == 1:
                    if body_span_computed <= SLING_MAX_SPAN:
                        jones_type = 'Bucket(弹弓型/Sling)'
                        variant_info = '弹弓型(Sling)'
                    else:
                        jones_type = 'Bucket(提桶型)'
                    high_focus = handle_names
                elif handle_span <= HANDLE_MAX_SPAN:
                    jones_type = 'Bucket(提桶型)'
                    variant_info = '紧密合相把手'
                    high_focus = handle_names
                else:
                    jones_type = 'Bucket(提桶型)'
                    variant_info = '宽泛复合把手'
                    high_focus = handle_names
                desc = f'{handle_len}对{10-handle_len}分布，桶身跨度{body_span_computed:.1f}度'
            else:
                # 桶身漏水
                jones_type = 'Splash(喷洒型)'
                desc = f'桶身跨度{body_span_computed:.1f}度，带提手，最大空隙{max_gap:.1f}度'
                high_focus = handle_names
                variant_info = '带提手变体'
        else:
            # 3:7 及以上 → 有对称性 → 严格Handle检查
            handle_a = check_handle(group_a)
            handle_b = check_handle(group_b)
            if handle_a or handle_b:
                body_group = group_b if handle_a else group_a
                handle_group = group_a if handle_a else group_b
                if len(body_group) >= 2:
                    body_span_computed = body_group[-1] - body_group[0]
                    if body_span_computed < 0:
                        body_span_computed += 360.0
                else:
                    body_span_computed = 0.0
                handle_names = []
                for pos in handle_group:
                    if pos in positions:
                        idx = positions.index(pos)
                        handle_names.append(names[idx])
                if body_span_computed <= SLING_MAX_SPAN:
                    jones_type = 'Sling(弹弓型)'
                    high_focus = handle_names
                elif body_span_computed <= BOWL_MAX_SPAN:
                    jones_type = 'Bucket(提桶型)'
                    high_focus = handle_names
                else:
                    jones_type = 'Splash(喷洒型)'
                    high_focus = handle_names
                    variant_info = '带提手变体'
                desc = f'桶身跨度{body_span_computed:.1f}度，把手星{",".join(handle_names)}'
            else:
                jones_type = 'See-Saw(跷跷板型)'
                desc = f'两个大空隙（{major_gaps[0]["size"]:.1f}°和{major_gaps[1]["size"]:.1f}°），{len_a}对{len_b}分布'

    # 5: num_major_gaps == 1
    elif num_major == 1:
        if body_span <= SLING_MAX_SPAN:
            jones_type = 'Bundle(集束型)'
            desc = f'最大空隙{max_gap:.1f}度，行星弧{body_span:.1f}度，高度集中'
        elif body_span <= BOWL_MAX_SPAN:
            jones_type = 'Bowl(碗型)'
            desc = f'最大空隙{max_gap:.1f}度，行星弧{body_span:.1f}度，半圆分布'
        elif body_span <= LOCOMOTIVE_MAX_SPAN:
            jones_type = 'Locomotive(火车头型)'
            desc = f'最大空隙{max_gap:.1f}度，行星弧{body_span:.1f}度，弧线排列'
        else:
            jones_type = 'Splash(喷洒型)'
            desc = f'最大空隙{max_gap:.1f}度，行星弧{body_span:.1f}度，散布较广'

    # 6: num_major_gaps == 0
    else:
        jones_type = 'Bundle(集束型)'
        desc = f'无≥{MAJOR_GAP_THRESHOLD:.0f}度的空隙，最大空隙{max_gap:.1f}度，行星弧{body_span:.1f}度，高度集中'

    return jones_type, desc, high_focus, variant_info


def jones_interpretation(jones_type):
    """返回琼斯格局的简短象征解读（纯文本，无格式）"""
    mapping = {
        'Splash': '多元与普世的探索者，兴趣广泛、适应力强',
        'Bundle': '极度专注的专家，深耕专业、高度自立',
        'Bowl': '自我包容的观察者，能量先收后放、内省深沉',
        'Bucket': '目标驱动的实干家，能量聚焦于一个出口',
        'See-Saw': '张力平衡的整合者，在两个极向间寻求调和',
        'Locomotive': '主动进取的领航者，能量单向推进、目标明确',
        'Splay': '独立自主的创新者，多线程运作、拒绝归类',
    }
    # 提取基础类型名（去掉中文和括号）
    base = jones_type.split('(')[0] if '(' in jones_type else jones_type
    return mapping.get(base, '')

def variant_interpretation(variant):
    """返回变体的简短解读"""
    mapping = {
        'Fanhandle (扇柄型)': 'Bundle的极端变体，密集能量通过一颗孤星高压释放',
        'Sling (投石索型)': 'Bucket的紧凑变体，单颗把手星弹性牵动整体',
        'Conjunction Handle (合相把手型)': 'Bucket的变体，两颗合相星体构成威力倍增的联合出口',
        'Bucket-TH(Two Handles 双把手型)': 'Bucket的变体，8星桶身+双把手星，两条独立能量通道交替主导',
        'Hourglass (沙漏型)': 'See-Saw的紧凑变体，两极性更剧烈、阵营对抗更极致',
        'Butterfly (蝴蝶型)': 'See-Saw的变异，两翼对称展开，由一颗游离孤星进行高压斡旋',
        'Tripod (三脚架型)': 'Splay的特例，三股力量形成稳定支点，由一颗缰绳星（孤星）主导',
    }
    return mapping.get(variant, '')


def detect_variants(jones_type, planets):
    """
    旺达·塞拉变体检测（琼斯格局第二层）

    参数：
        jones_type: detect_jones() 返回的琼斯基础类型字符串
        planets: calc_planets() 返回的行星列表（包含abs_pos和zh_name）

    返回：
        (str, list): (变体名称, 缰绳星/高焦点行星列表)，无变体返回('', [])
    """
    # 只取10大行星
    names_10 = ['太阳', '月亮', '水星', '金星', '火星', '木星', '土星', '天王星', '海王星', '冥王星']
    positions = []
    for p in planets:
        if p['zh_name'] in names_10:
            positions.append(p['abs_pos'])
    if len(positions) != 10:
        return ''
    positions.sort()

    # 计算所有相邻间距（含循环）
    gaps = []
    for i in range(len(positions)):
        nxt = positions[(i + 1) % len(positions)]
        gap = (nxt - positions[i]) % 360
        gaps.append(gap)

    # ====== Bucket 分支 ======
    if jones_type.startswith('Bucket'):
        # 先确定两组的大小
        gap_indices = [i for i, g in enumerate(gaps) if g >= 60]
        if len(gap_indices) > 2:
            gap_indices = sorted(gap_indices, key=lambda i: gaps[i], reverse=True)[:2]
        if len(gap_indices) == 1:
            # 单个大gap：直接推9对1
            i1 = gap_indices[0]
            i2 = i1
            g1_size = 1  # 大gap后面的那个单星
            g2_size = 9
        else:
            i1, i2 = gap_indices
            if i1 > i2:
                i1, i2 = i2, i1
            g1_size = i2 - i1
            g2_size = 10 - g1_size

        if 1 in (g1_size, g2_size):
            # 9对1：单星把手
            # 找出孤星（1颗星的那组）的索引
            if g1_size == 1:
                # 孤星在 gap[i1] 和 gap[i2] 之间 = positions[i1+1]
                lone_idx = i1 + 1
            else:
                # 孤星在 gap[i2] 和 gap[i1] 之间 = positions[i2+1]（环形）
                lone_idx = (i2 + 1) % 10
            # 桶身 = 除了孤星外的9颗星
            if lone_idx > 0:
                body = positions[:lone_idx] + positions[lone_idx+1:]
            else:
                body = positions[1:]
            body_span = (body[-1] - body[0]) % 360

            if body_span <= 90:
                return ("Fanhandle (扇柄型)", [names_10[lone_idx]])
            if body_span <= 120:
                return ("Sling (投石索型)", [names_10[lone_idx]])
            # 无变体
        else:
            # 8对2：双星把手
            # 找到最大间隙，从最大间隙终点重排
            max_gap_idx = gaps.index(max(gaps))
            reordered = positions[max_gap_idx + 1:] + positions[:max_gap_idx + 1]
            body_8_span = (reordered[-3] - reordered[0]) % 360
            if body_8_span <= 190:
                handle_gap = (reordered[-1] - reordered[-2]) % 360
                if handle_gap <= 10:
                    return ("Conjunction Handle (合相把手型)", [names_10[positions.index(reordered[-2])], names_10[positions.index(reordered[-1])]])
                else:
                    return ("Two Handles (双把手型)", [names_10[positions.index(reordered[-2])], names_10[positions.index(reordered[-1])]])

    # ====== See-Saw 分支 ======
    if jones_type.startswith('See-Saw'):
        # 找到最大的两个间隙，按值排序
        sorted_gaps = sorted(gaps, reverse=True)
        gap1_val, gap2_val = sorted_gaps[0], sorted_gaps[1]

        # Butterfly 检查（在Hourglass之前）
        gap1_idx = gaps.index(gap1_val)
        # 如果两个gap值相同，找第二个出现的位置
        if gap1_val == gap2_val:
            gap2_idx = gaps.index(gap2_val, gap1_idx + 1)
        else:
            gap2_idx = gaps.index(gap2_val)
        if gap1_val >= 90 and gap2_val >= 90 and abs(gap1_val - gap2_val) <= 15:
            # 检查是否有孤星（1个星）在两大间隙之间
            # 获取两个间隙的终点位置
            gap1_end = (gap1_idx + 1) % 10
            gap2_end = (gap2_idx + 1) % 10
            # 孤星检测：任何间隙中的一方只有1颗星
            # 计算间隙1和间隙2之间的行星数
            # 从gap1_end到gap2_end（正向绕）的行星数
            if gap2_end > gap1_end:
                count1 = gap2_end - gap1_end
            else:
                count1 = (10 - gap1_end) + gap2_end
            # 从gap2_end到gap1_end（正向绕）的行星数
            if gap1_end > gap2_end:
                count2 = gap1_end - gap2_end
            else:
                count2 = (10 - gap2_end) + gap1_end
            if count1 == 1 or count2 == 1:
                return ("Butterfly (蝴蝶型)", [])

        # Hourglass 检查
        if gap1_val >= 90 and gap2_val >= 90:
            return ("Hourglass (沙漏型)", [])

    # ====== Splay 分支 ======
    if jones_type.startswith('Splay'):
        # 用55°动态聚类（与detect_jones一致）
        sorted_p = [(p['zh_name'], p['abs_pos']) for p in planets if p['zh_name'] in names_10]
        sorted_p.sort(key=lambda x: x[1])
        
        # Splay变体检测使用不合并环形的聚类（环形边界可能掩盖Tripod结构）
        clusters_no_wrap = []
        current = [sorted_p[0]]
        for i in range(1, len(sorted_p)):
            gap = (sorted_p[i][1] - sorted_p[i-1][1]) % 360
            if gap >= 55:
                clusters_no_wrap.append(current)
                current = [sorted_p[i]]
            else:
                current.append(sorted_p[i])
        clusters_no_wrap.append(current)
        
        # 用不环形合并的结果检测Tripod
        # 检查首尾gap，如果<55°说明环形边界"吃掉了"一个切割点
        wrap_gap = (sorted_p[0][1] - sorted_p[-1][1]) % 360
        
        # 优先用不环形合并的结果检测
        clusters_for_tripod = clusters_no_wrap
        
        # 但也要考虑标准环形合并的版本
        clusters, high_focus, _, _ = cluster_planets(sorted_p, orb=55)
        
        # 找出所有单星集群（游离孤星）
        single_star_clusters = [c for c in clusters if len(c) == 1]
        
        # ==== 双把手拦截：8颗星桶身+2孤星 → Bucket Two Handles ====
        # 检查环形合并版本
        largest = max(clusters, key=len) if clusters else []
        if len(largest) >= 8:
            span = cluster_span(largest)
            if span <= 190 and len(single_star_clusters) >= 2:
                # 8星桶身+2把手星 → Two Handles
                handle_names = [c[0][0] for c in single_star_clusters]
                return ("Bucket-TH(Two Handles 双把手型)", handle_names)
        # 检查不环形合并版本
        largest_nw = max(clusters_no_wrap, key=len) if clusters_no_wrap else []
        if len(largest_nw) >= 8:
            nw_span = cluster_span(largest_nw)
            single_nw = [c for c in clusters_no_wrap if len(c) == 1]
            if nw_span <= 190 and len(single_nw) >= 2:
                handle_names = [c[0][0] for c in single_nw]
                return ("Bucket-TH(Two Handles 双把手型)", handle_names)
        
        # 标准Tripod：3个集群（2大集群+1孤星），且至少有一个孤星
        if len(clusters) == 3 and len(single_star_clusters) > 0:
            reins_name = single_star_clusters[0][0][0]
            return ("Tripod (三脚架型)", [reins_name])
        
        # 用不环形合并的版本再检测一次（处理环形边界掩盖孤星的情况）
        single_no_wrap = [c for c in clusters_no_wrap if len(c) == 1]
        if len(clusters_no_wrap) == 3 and len(single_no_wrap) > 0:
            reins_name = single_no_wrap[0][0][0]
            return ("Tripod (三脚架型)", [reins_name])
        
        # 扩展兼容：4+集群但有唯一孤星
        elif len(clusters) >= 4 and len(single_star_clusters) == 1:
            reins_name = single_star_clusters[0][0][0]
            return ("Tripod Variant (多星群缰绳星变体)", [reins_name])
        elif len(clusters_no_wrap) >= 4 and len(single_no_wrap) == 1:
            reins_name = single_no_wrap[0][0][0]
            return ("Tripod Variant (多星群缰绳星变体)", [reins_name])

    # 无匹配
    return ('', [])


def format_report(subject, planets, axes, moon_deg, moon_phase_num, moon_phase_name, aspects, patterns):
    """按标准格式输出"""
    d = json.loads(subject.json())
    lines = []
    lines.append(f"【{subject.name}】{d['year']}-{d['month']:02d}-{d['day']:02d} {d['hour']:02d}:{d['minute']:02d} {d.get('city','')}")
    lines.append("")

    # 行星位置
    lines.append("=== 行星位置 ===")
    for p in planets:
        retro = " (R)" if p['retrograde'] else ""
        lines.append(f"{p['zh_name']}: {p['sign_zh']} {p['pos_in_sign']:.2f}° {p['house']}{retro}")
    lines.append("")

    # 四轴
    lines.append("=== 四轴 ===")
    for zh, a in axes.items():
        lines.append(f"{zh}: {a['sign_zh']} {a['pos_in_sign']:.2f}°")
    lines.append("")

    # 月相
    lines.append("=== 月相 ===")
    lines.append(f"角度差: {moon_deg:.2f}°")
    lines.append(f"阶段: {moon_phase_num}")
    lines.append(f"名称: {MOON_PHASE_ZH.get(moon_phase_num, moon_phase_name)}")
    lines.append("")

    # 主要相位
    lines.append("=== 主要相位 ===")
    # 只显示主要相位角度
    major_aspects = [a for a in aspects if a['display'] and a['aspect'] in MAJOR_ASPECTS]
    tight = [a for a in major_aspects if a['orb'] <= 5]
    loose = [a for a in major_aspects if a['orb'] > 5]

    # 轴与行星相位过滤：只显示合相(0°)、三分相(120°)、梅花(150°)
    def axis_filter(aspects_list):
        filtered = []
        for a in aspects_list:
            if (a['t1'] == 'axis' or a['t2'] == 'axis') and a['aspect'] not in [0, 120, 150]:
                continue
            filtered.append(a)
        return filtered

    tight = axis_filter(tight)
    loose = axis_filter(loose)

    if tight:
        lines.append("[紧密相位]")
        for a in tight:
            lines.append(f"{a['p1']} {a['aspect_name']} {a['p2']} ({a['orb']:.2f}°)")
    if loose:
        lines.append("[宽松相位]")
        for a in loose:
            lines.append(f"{a['p1']} {a['aspect_name']} {a['p2']} ({a['orb']:.2f}°)")
    lines.append("")

    # 空相行星
    lines.append("=== 空相行星 ===")
    empty_list = detect_empty_aspect_planets(planets, aspects)
    if empty_list:
        lines.append("、".join(empty_list))
        lines.append("")
    else:
        # 不存在空相时不输出该段落，移除刚加的空相标题
        lines.pop()
        lines.pop()  # 移除上面加的换行和标题

    # 相位格局
    lines.append("=== 相位格局 ===")
    pt_names = {
        'grand_trine': ('大三角', 3), 't_square': ('T三角', 3),
        'yod': ('Yod', 3), 'grand_cross': ('大十字', 4),
        'kite': ('大风筝', 4),
    }
    for key, (zh_name, _) in pt_names.items():
        pts = patterns[key]
        if pts:
            # 去重（集合相同视为同一个）
            unique_groups = []
            seen_sets = []
            for group in pts:
                gset = frozenset(group)
                if gset not in seen_sets:
                    seen_sets.append(gset)
                    unique_groups.append(group)
            lines.append(f"{zh_name}: 有")
            for i, group in enumerate(unique_groups):
                lines.append(f"  第{i+1}个: {', '.join(group)}")
        else:
            lines.append(f"{zh_name}: 无")
    lines.append("")

    # 琼斯格局
    lines.append("=== 琼斯格局 ===")
    jones_type, jones_desc, high_focus, variant_info = detect_jones(planets)
    lines.append(f"类型: {jones_type} ({jones_desc})")

    # Locomotive车头车尾
    if 'Locomotive' in jones_type:
        names_10 = ['太阳','月亮','水星','金星','火星','木星','土星','天王星','海王星','冥王星']
        sorted_p = [(p['zh_name'], p['abs_pos']) for p in planets if p['zh_name'] in names_10]
        sorted_p.sort(key=lambda x: x[1])
        gaps_10 = []
        for i in range(10):
            nxt = sorted_p[(i + 1) % 10]
            gaps_10.append((nxt[1] - sorted_p[i][1]) % 360)
        max_g = max(gaps_10)
        max_idx = gaps_10.index(max_g)
        lead_name = sorted_p[(max_idx + 1) % 10][0]
        trail_name = sorted_p[max_idx][0]
        # 检查车尾星和大空隙前一颗星是否合相（可视为一体）
        trail_prev = sorted_p[(max_idx - 1) % 10]
        trail_pos = sorted_p[max_idx][1]
        trail_prev_pos = trail_prev[1]
        gap_to_prev = (trail_pos - trail_prev_pos) % 360
        if gap_to_prev <= 8:  # 合相容许度
            trail_display = f"{trail_prev[0]}/{trail_name}"
        else:
            trail_display = trail_name
        lines.append(f"车头: {lead_name}")
        lines.append(f"车尾: {trail_display}")
    variant, reins_planets = detect_variants(jones_type, planets)
    if variant:
        lines.append(f"变体: {variant}")
    # 合并高焦点行星：从detect_jones的high_focus + 变体检测的reins_planets
    all_high_focus = list(high_focus)
    if reins_planets:
        for rp in reins_planets:
            if rp not in all_high_focus:
                all_high_focus.append(rp)
    if all_high_focus:
        lines.append(f"高焦点行星: {', '.join(all_high_focus)}")
    interp = jones_interpretation(jones_type)
    if interp:
        lines.append(f"解读: {interp}")
    if variant:
        vinterp = variant_interpretation(variant)
        if vinterp:
            lines.append(f"变体解读: {vinterp}")
    lines.append("")

    return "\n".join(lines)


def format_report_from_cache(data, name):
    """从缓存的完整结果直接生成输出，零计算"""
    import datetime
    dt = datetime.datetime(data['year'], data['month'], data['day'],
                           data['hour'], data['minute'])
    lines = []
    lines.append(f"【{name}】{data['year']}-{data['month']:02d}-{data['day']:02d} {data['hour']:02d}:{data['minute']:02d} {data.get('city','')}  [缓存]")
    lines.append("")

    # 行星位置
    lines.append("=== 行星位置 ===")
    for p in data['planets']:
        retro = " (R)" if p.get('retrograde', False) else ""
        lines.append(f"{p['zh_name']}: {p['sign_zh']} {p['pos_in_sign']:.2f}° {p['house']}{retro}")
    lines.append("")

    # 四轴
    lines.append("=== 四轴 ===")
    for zh, a in data['axes'].items():
        lines.append(f"{zh}: {a['sign_zh']} {a['pos_in_sign']:.2f}°")
    lines.append("")

    # 月相
    lines.append("=== 月相 ===")
    lines.append(f"角度差: {data['moon_deg']:.2f}°")
    lines.append(f"阶段: {data['moon_phase_num']}")
    lines.append(f"名称: {MOON_PHASE_ZH.get(data['moon_phase_num'], data['moon_phase_name'])}")
    lines.append("")

    # 主要相位
    lines.append("=== 主要相位 ===")
    aspects = data['aspects']
    major_aspects = [a for a in aspects if a['display'] and a['aspect'] in MAJOR_ASPECTS]
    tight = [a for a in major_aspects if a['orb'] <= 5]
    loose = [a for a in major_aspects if a['orb'] > 5]

    def axis_filter2(aspects_list):
        filtered = []
        for a in aspects_list:
            if (a.get('t1', '') == 'axis' or a.get('t2', '') == 'axis') and a['aspect'] not in [0, 120, 150]:
                continue
            filtered.append(a)
        return filtered

    tight = axis_filter2(tight)
    loose = axis_filter2(loose)

    if tight:
        lines.append("[紧密相位]")
        for a in tight:
            lines.append(f"{a['p1']} {a['aspect_name']} {a['p2']} ({a['orb']:.2f}°)")
    if loose:
        lines.append("[宽松相位]")
        for a in loose:
            lines.append(f"{a['p1']} {a['aspect_name']} {a['p2']} ({a['orb']:.2f}°)")
    lines.append("")

    # 空相行星
    lines.append("=== 空相行星 ===")
    empty_list = detect_empty_aspect_planets(data['planets'], aspects)
    if empty_list:
        lines.append("、".join(empty_list))
        lines.append("")
    else:
        lines.pop()
        lines.pop()

    # 相位格局
    lines.append("=== 相位格局 ===")
    pt_names = {
        'grand_trine': ('大三角', 3), 't_square': ('T三角', 3),
        'yod': ('Yod', 3), 'grand_cross': ('大十字', 4),
        'kite': ('大风筝', 4),
    }
    patterns = data['patterns']
    for key, (zh_name, _) in pt_names.items():
        pts = patterns.get(key, [])
        if pts:
            unique_groups = []
            seen_sets = []
            for group in pts:
                gset = frozenset(group)
                if gset not in seen_sets:
                    seen_sets.append(gset)
                    unique_groups.append(group)
            lines.append(f"{zh_name}: 有")
            for i, group in enumerate(unique_groups):
                lines.append(f"  第{i+1}个: {', '.join(group)}")
        else:
            lines.append(f"{zh_name}: 无")
    lines.append("")

    # 琼斯格局（优先从缓存读，兼容老数据）
    lines.append("=== 琼斯格局 ===")
    if 'jones_type' in data:
        jones_type, jones_desc = data['jones_type'], data.get('jones_desc', '')
        lines.append(f"类型: {jones_type} ({jones_desc})")

        # Locomotive车头车尾
        if 'Locomotive' in jones_type:
            names_10 = ['太阳','月亮','水星','金星','火星','木星','土星','天王星','海王星','冥王星']
            sorted_p = [(p['zh_name'], p['abs_pos']) for p in data['planets'] if p['zh_name'] in names_10]
            sorted_p.sort(key=lambda x: x[1])
            gaps_10 = []
            for i in range(10):
                nxt = sorted_p[(i + 1) % 10]
                gaps_10.append((nxt[1] - sorted_p[i][1]) % 360)
            max_g = max(gaps_10)
            max_idx = gaps_10.index(max_g)
            lead_name = sorted_p[(max_idx + 1) % 10][0]
            trail_name = sorted_p[max_idx][0]
            trail_prev = sorted_p[(max_idx - 1) % 10]
            trail_pos = sorted_p[max_idx][1]
            trail_prev_pos = trail_prev[1]
            gap_to_prev = (trail_pos - trail_prev_pos) % 360
            if gap_to_prev <= 8:
                trail_display = f"{trail_prev[0]}/{trail_name}"
            else:
                trail_display = trail_name
            lines.append(f"车头: {lead_name}")
            lines.append(f"车尾: {trail_display}")
        # 重新检测变体（确保缰绳星/高焦点信息最新）
        variant, reins_planets = detect_variants(jones_type, data['planets'])
        _, _, high_focus, _ = detect_jones(data['planets'])
        if variant:
            lines.append(f"变体: {variant}")
        all_hf = list(high_focus)
        if reins_planets:
            for rp in reins_planets:
                if rp not in all_hf:
                    all_hf.append(rp)
        if all_hf:
            lines.append(f"高焦点行星: {', '.join(all_hf)}")
        if data.get('jones_interp'):
            lines.append(f"解读: {data['jones_interp']}")
        if variant:
            vinterp = variant_interpretation(variant)
            if vinterp:
                lines.append(f"变体解读: {vinterp}")
    else:
        # 老数据：重新计算
        jones_type, jones_desc, high_focus, variant_info = detect_jones(data['planets'])
        lines.append(f"类型: {jones_type} ({jones_desc})")
        variant, reins_planets = detect_variants(jones_type, data['planets'])
        if variant:
            lines.append(f"变体: {variant}")
        # 合并高焦点
        all_hf = list(high_focus)
        if reins_planets:
            for rp in reins_planets:
                if rp not in all_hf:
                    all_hf.append(rp)
        if all_hf:
            lines.append(f"高焦点行星: {', '.join(all_hf)}")
        interp = jones_interpretation(jones_type)
        if interp:
            lines.append(f"解读: {interp}")
        if variant:
            vinterp = variant_interpretation(variant)
            if vinterp:
                lines.append(f"变体解读: {vinterp}")
    lines.append("")

    return "\n".join(lines)


# ==================== 数据库操作 ====================
DB_DIR = '/root/本命星盘库'
INDEX_FILE = f'{DB_DIR}/index.json'
KEY_FILE = f'{DB_DIR}/key.json'

def db_load_index():
    """加载索引"""
    try:
        with open(INDEX_FILE) as f:
            return json.load(f)
    except:
        return {'cases': []}

def db_save_index(index):
    """保存索引"""
    with open(INDEX_FILE, 'w') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)

def db_lookup(name):
    """查库：按姓名查找，返回(data, has_complete)元组"""
    # 先查key.json别名映射
    try:
        with open(KEY_FILE) as f:
            keymap = json.load(f)
    except:
        keymap = {}
    alias_entry = keymap.get(name)
    if isinstance(alias_entry, dict):
        real_name = alias_entry.get('name', name)
    elif isinstance(alias_entry, str):
        real_name = alias_entry
    else:
        real_name = name

    # 查索引
    idx = db_load_index()
    for case in idx['cases']:
        if case['name'] == real_name:
            fname = case['file']
            fpath = f'{DB_DIR}/{fname}'
            try:
                with open(fpath) as f:
                    data = json.load(f)
                # 检查是否有完整计算结果
                has_complete = db_has_complete_result(data)
                return data, real_name, has_complete
            except:
                return None, real_name, False
    return None, real_name, False

def db_save_complete(name, year, month, day, hour, minute, lat, lng, tz_str, city, calc_data):
    """保存完整计算结果到库（含行星、相位、格局等）"""
    idx = db_load_index()
    fname = f'{name}_{year}{month:02d}{day:02d}.json'

    data = {
        'name': name,
        'year': year, 'month': month, 'day': day,
        'hour': hour, 'minute': minute,
        'lat': lat, 'lng': lng,
        'tz_str': tz_str,
        'city': city,
        # 完整计算结果
        'planets': calc_data['planets'],
        'axes': calc_data['axes'],
        'moon_deg': calc_data['moon_deg'],
        'moon_phase_num': calc_data['moon_phase_num'],
        'moon_phase_name': calc_data['moon_phase_name'],
        'aspects': calc_data['aspects'],
        'patterns': calc_data['patterns'],
        'jones_type': calc_data['jones_type'],
        'jones_desc': calc_data['jones_desc'],
        'jones_variant': calc_data['jones_variant'],
        'jones_interp': calc_data['jones_interp'],
        'variant_interp': calc_data['variant_interp'],
    }

    with open(f'{DB_DIR}/{fname}', 'w') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # 更新索引
    found = False
    for case in idx['cases']:
        if case['name'] == name:
            case['birth_date'] = f'{year:04d}-{month:02d}-{day:02d}'
            case['birth_time'] = f'{hour:02d}:{minute:02d}'
            case['location'] = city
            case['file'] = fname
            found = True
            break
    if not found:
        idx['cases'].append({
            'name': name,
            'birth_date': f'{year:04d}-{month:02d}-{day:02d}',
            'birth_time': f'{hour:02d}:{minute:02d}',
            'location': city,
            'file': fname,
        })
    db_save_index(idx)

def db_has_complete_result(data):
    """判断库中数据是否有完整计算结果（含琼斯格局）"""
    required = ['planets', 'axes', 'moon_deg', 'moon_phase_num', 'moon_phase_name', 'aspects', 'patterns']
    return all(k in data for k in required)


def compute_natal_chart(name, year, month, day, hour, minute, lat, lng, tz_str, city=""):
    """完整计算流程：kerykeion算原始数据 → 自定义相位/格局/输出"""
    subject = AstrologicalSubject(
        name=name, year=year, month=month, day=day,
        hour=hour, minute=minute, lat=lat, lng=lng,
        tz_str=tz_str, city=city
    )
    planets = calc_planets(subject)
    axes = calc_axes(subject)
    moon_deg, moon_phase_num, moon_phase_name = calc_moon_phase(subject)
    aspects = calc_aspects(planets, axes)
    patterns = detect_patterns(planets, aspects, axes)
    jones_type, jones_desc, high_focus, variant_info = detect_jones(planets)
    jones_variant, jones_reins = detect_variants(jones_type, planets)
    jones_interp = jones_interpretation(jones_type)
    variant_interp = variant_interpretation(jones_variant) if jones_variant else ''
    report = format_report(subject, planets, axes, moon_deg, moon_phase_num, moon_phase_name, aspects, patterns)
    return report, {
        'planets': planets, 'axes': axes,
        'moon_deg': moon_deg, 'moon_phase_num': moon_phase_num,
        'moon_phase_name': moon_phase_name,
        'aspects': aspects, 'patterns': patterns,
        'raw_json': json.loads(subject.json()),
        'jones_type': jones_type, 'jones_desc': jones_desc,
        'jones_variant': jones_variant, 'jones_interp': jones_interp,
        'variant_interp': variant_interp,
        'jones_high_focus': high_focus, 'jones_variant_info': variant_info,
    }

def main(name, year=None, month=None, day=None, hour=None, minute=None,
         lat=None, lng=None, tz_str=None, city=""):
    """完整工作流入口：查库→有完整结果则直接输出→没有则计算并保存完整结果"""

    # 先查库
    data, real_name, has_complete = db_lookup(name)
    if data and has_complete:
        # 库中有完整计算结果，直接拿来生成输出
        report = format_report_from_cache(data, real_name)
        return report
    elif data:
        # 只有出生信息没有计算结果，需要计算并保存完整结果
        report, calc_data = compute_natal_chart(
            name=data['name'],
            year=data['year'], month=data['month'], day=data['day'],
            hour=data['hour'], minute=data['minute'],
            lat=data['lat'], lng=data['lng'],
            tz_str=data['tz_str'],
            city=data.get('city', '')
        )
        # 保存完整计算结果
        db_save_complete(data['name'], data['year'], data['month'], data['day'],
                         data['hour'], data['minute'], data['lat'], data['lng'],
                         data['tz_str'], data.get('city', ''), calc_data)
        return report

    # 如果传入了完整参数，计算并保存
    if all(v is not None for v in [year, month, day, hour, minute, lat, lng, tz_str]):
        # 计算
        report, calc_data = compute_natal_chart(name, year, month, day, hour, minute, lat, lng, tz_str, city)
        # 保存完整计算结果到库
        db_save_complete(name, year, month, day, hour, minute, lat, lng, tz_str, city, calc_data)
        return report
    else:
        return f"库中无{name}的记录，请提供出生信息。"

if __name__ == '__main__':
    import sys
    if len(sys.argv) >= 2:
        name = sys.argv[1]
        print(main(name))
    else:
        print(main('姐姐本人'))
