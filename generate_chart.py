#!/usr/bin/env python3.11
"""
星盘一体机 v2 — 文字报告 + Astro-Seek风格PNG星图，一个命令全出。
用法:
  python3.11 generate_chart.py "名字"                              # 查库排盘+出图
  python3.11 generate_chart.py "名字" Y M D H MIN LAT LNG [城市]   # 新盘计算+出图
例:
  python3.11 generate_chart.py "盈盈"
  python3.11 generate_chart.py "新人物" 1990 5 20 14 30 31.2 121.5 上海
输出: /tmp/名字_chart.png + 文字星盘报告
"""
import sys
import os
import json

sys.path.insert(0, '/root')
sys.path.insert(0, '/root/experiment')

from natal_core import compute_natal_chart, format_report_from_cache
from astroseek_renderer import from_natal_core, render_chart

DB_DIR = '/root/本命星盘库'


def lookup_birth(name):
    """查库获取出生信息。返回 dict 或 None。"""
    idx = json.load(open(f'{DB_DIR}/index.json'))
    for c in idx.get('cases', []):
        if c['name'] == name:
            return json.load(open(f'{DB_DIR}/{c["file"]}'))
    key_path = f'{DB_DIR}/key.json'
    if os.path.exists(key_path):
        key_map = json.load(open(key_path))
        if name in key_map:
            entry = key_map[name]
            real = entry.get('name', name) if isinstance(entry, dict) else entry
            for c in idx.get('cases', []):
                if c['name'] == real:
                    return json.load(open(f'{DB_DIR}/{c["file"]}'))
    return None


def generate(name, year=None, month=None, day=None, hour=None, minute=None,
             lat=None, lng=None, city='', tz_str='Asia/Shanghai'):
    """文字报告 + PNG 星图"""
    if year is None:
        birth = lookup_birth(name)
        if not birth:
            print(f'库中无此人: {name}，请提供出生信息')
            return None
        year = birth['year']; month = birth['month']; day = birth['day']
        hour = birth['hour']; minute = birth['minute']
        lat = birth['lat']; lng = birth['lng']
        city = birth.get('city', '')
        tz_str = birth.get('tz_str', 'Asia/Shanghai')

    # 1. 文字报告
    print(f'\n{"=" * 60}')
    print(f'  {name} 星盘报告')
    print(f'{"=" * 60}')
    result = compute_natal_chart(name, year, month, day, hour, minute,
                                 lat, lng, tz_str, city)
    report_text, calc_data = result
    print(report_text)

    # 2. PNG 星图
    print(f'\n--- 星图生成 ---')
    chart = from_natal_core(calc_data)
    png_path = f'/tmp/{name}_chart.png'
    render_chart(chart, png_path)
    print(f'PNG: {png_path}')
    print(f'\n✓ {name} 完成')
    return png_path


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    name = sys.argv[1]
    if len(sys.argv) >= 9:
        y, m, d, h, mi = map(int, sys.argv[2:7])
        lat, lng = map(float, sys.argv[7:9])
        city = sys.argv[9] if len(sys.argv) > 9 else ''
        tz = sys.argv[10] if len(sys.argv) > 10 else 'Asia/Shanghai'
        generate(name, y, m, d, h, mi, lat, lng, city, tz)
    else:
        generate(name)
