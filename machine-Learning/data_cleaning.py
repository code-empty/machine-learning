"""
安居客二手房数据清洗模块
功能：从原始 JSON 中提取结构化字段，输出用于建模的 CSV/JSON。

本版本增强：
1. 从 title 多行文本中提取 full_address（完整地址行）
2. district 优先且仅从地址行提取
3. community 从地址行拆分，不再回退整段 title
"""

import argparse
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple


# 数据源路径
INPUT_JSON = r"c:\Users\pengyu\Desktop\anjuke_data.json"

# 输出路径
OUTPUT_DIR = Path(__file__).parent
OUTPUT_CSV = OUTPUT_DIR / "anjuke_data_cleaned.csv"
OUTPUT_JSON = OUTPUT_DIR / "anjuke_data_cleaned.json"


# 重庆区县词典（标准化为不带“区/县”的名称）
CHONGQING_DISTRICTS = [
    "渝中", "渝北", "渝南", "大渡口", "江北", "沙坪坝", "九龙坡", "南岸", "北碚", "巴南",
    "长寿", "江津", "合川", "永川", "南川", "綦江", "大足", "璧山", "铜梁", "潼南",
    "荣昌", "开州", "梁平", "武隆", "城口", "垫江", "忠县", "丰都", "云阳", "奉节",
    "巫山", "巫溪", "石柱", "秀山", "酉阳", "彭水",
]


# 更偏向“真实地址”的关键词（刻意不含 花园/城/苑/里，避免营销文案误匹配）
ADDRESS_HINT_PATTERN = re.compile(r"(路|街|道|巷|号)")
ROOM_LINE_PATTERN = re.compile(r"\d+\s*室\s*\d+\s*厅\s*\d+\s*卫")
PRICE_LINE_PATTERN = re.compile(r"(\d+(\.\d+)?\s*万)|(\d+\s*元\s*/\s*㎡)|(\d+\s*元/㎡)")

MARKETING_KEYWORDS = [
    "VR看房", "热推好房", "次新房", "多人关注", "唯一住房", "近地铁", "车位充足",
    "采光较好", "产权清晰", "诚心出售", "业主急售", "拎包入住", "随时看房",
]


def normalize_text(text: Optional[str]) -> str:
    """标准化文本：空值转空串，兼容字面量 \n。"""
    if not text:
        return ""
    return str(text).replace("\\n", "\n")


def extract_price(price_str: Optional[str]) -> Optional[float]:
    """从总价字符串提取总价（万）。"""
    price_str = normalize_text(price_str)
    if not price_str:
        return None

    match = re.search(r"([\d.]+)\s*万", price_str)
    if match:
        return float(match.group(1))
    return None


def extract_unit_price(unit_price_str: Optional[str]) -> Optional[int]:
    """从单价字符串提取单价（元/㎡）。"""
    unit_price_str = normalize_text(unit_price_str)
    if not unit_price_str:
        return None

    match = re.search(r"([\d,]+)\s*元\s*/\s*㎡", unit_price_str)
    if not match:
        match = re.search(r"([\d,]+)\s*元/㎡", unit_price_str)
    if match:
        return int(match.group(1).replace(",", ""))
    return None


def extract_area(area_str: Optional[str]) -> Optional[float]:
    """从面积字符串提取面积数值（㎡）。"""
    area_str = normalize_text(area_str)
    if not area_str:
        return None

    match = re.search(r"([\d.]+)\s*㎡", area_str)
    if match:
        return float(match.group(1))
    return None


def extract_floor_info(floor_str: Optional[str]) -> Tuple[Optional[str], Optional[int], Optional[int]]:
    """
    从楼层字符串提取：楼层等级、总楼层、当前楼层（若可识别）。
    示例：中层(共26层)
    """
    floor_str = normalize_text(floor_str)
    if not floor_str:
        return None, None, None

    floor_level = None
    if "低层" in floor_str:
        floor_level = "低层"
    elif "中层" in floor_str:
        floor_level = "中层"
    elif "高层" in floor_str:
        floor_level = "高层"

    total_floors = None
    m_total = re.search(r"共\s*(\d+)\s*层", floor_str)
    if m_total:
        total_floors = int(m_total.group(1))

    floor_height = None
    m_curr = re.search(r"(\d+)\s*/\s*\d+\s*层", floor_str)
    if m_curr:
        floor_height = int(m_curr.group(1))

    return floor_level, total_floors, floor_height


def extract_room_info(title: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """从 title 提取户型信息：室、厅、卫。"""
    title = normalize_text(title)
    rooms = halls = toilets = None

    match = re.search(r"(\d+)\s*室\s*(\d+)\s*厅\s*(\d+)\s*卫", title)
    if match:
        rooms = int(match.group(1))
        halls = int(match.group(2))
        toilets = int(match.group(3))
    else:
        match = re.search(r"(\d+)\s*室", title)
        if match:
            rooms = int(match.group(1))

    return rooms, halls, toilets


def extract_build_year(title: str) -> Optional[int]:
    """从 title 提取建造年份。"""
    title = normalize_text(title)
    match = re.search(r"(\d{4})\s*年建造", title)
    if match:
        return int(match.group(1))
    return None


def split_title_lines(title: str) -> list[str]:
    """按换行拆分并清理空行。"""
    title = normalize_text(title)
    return [line.strip() for line in title.split("\n") if line and line.strip()]


def is_room_line(line: str) -> bool:
    return bool(ROOM_LINE_PATTERN.search(line)) or ("㎡" in line and "室" in line and "厅" in line)


def is_price_line(line: str) -> bool:
    return bool(PRICE_LINE_PATTERN.search(line))


def is_marketing_line(line: str) -> bool:
    return any(k in line for k in MARKETING_KEYWORDS)


def contains_district_token(text: str) -> bool:
    for district in CHONGQING_DISTRICTS:
        if district in text or f"{district}区" in text or f"{district}县" in text:
            return True
    return False


def score_address_line(line: str) -> int:
    """对候选行打分，分数越高越像真实地址行。"""
    score = 0
    if re.search(r"\d+\s*号", line):
        score += 100
    if contains_district_token(line):
        score += 50
    if re.search(r"(路|街|道|巷)", line):
        score += 30
    if "，" in line or "," in line:
        score += 5
    return score


def extract_district_from_address(address_line: Optional[str]) -> Optional[str]:
    """仅从地址行提取区县，返回标准化区县名（不带 区/县）。"""
    if not address_line:
        return None

    text = normalize_text(address_line)
    for district in CHONGQING_DISTRICTS:
        if f"{district}区" in text or f"{district}县" in text or district in text:
            return district
    return None


def extract_community_from_address(address_line: Optional[str], district: Optional[str]) -> Optional[str]:
    """
    从地址行拆分小区名。
    规则：优先取“区县词”出现前的内容。
    """
    if not address_line:
        return None

    text = normalize_text(address_line).strip(" ,，")
    if not text:
        return None

    if district:
        candidates = [f"{district}区", f"{district}县", district]
        idxs = [text.find(k) for k in candidates if text.find(k) > 0]
        if idxs:
            idx = min(idxs)
            community = text[:idx].strip(" ,，")
            return community if community else None

    # 无法按区县拆分时，尝试按第一个空格切分
    if " " in text:
        community = text.split(" ", 1)[0].strip(" ,，")
        return community if community else None

    return text


def extract_address_info(title: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    从 title 中提取：community, full_address, district。

    处理流程：
    1) 分行
    2) 过滤户型行/价格行/营销行
    3) 对剩余候选行按“地址可信度”打分，取最高分
    4) 从 full_address 派生 district / community
    """
    lines = split_title_lines(title)

    candidate_lines = []
    for line in lines:
        if is_room_line(line) or is_price_line(line) or is_marketing_line(line):
            continue
        if ADDRESS_HINT_PATTERN.search(line) or contains_district_token(line):
            candidate_lines.append(line)

    if not candidate_lines:
        return None, None, None

    scored = sorted(
        ((score_address_line(line), line) for line in candidate_lines),
        key=lambda x: x[0],
        reverse=True,
    )

    # 至少有一点地址特征分数；否则宁可为空
    if scored[0][0] <= 0:
        return None, None, None

    full_address = scored[0][1]
    district = extract_district_from_address(full_address)
    community = extract_community_from_address(full_address, district)
    return community, full_address, district


def clean_data(raw_data: list[dict]) -> list[dict]:
    """清洗原始数据并提取特征字段。"""
    cleaned_data = []
    current_year = datetime.now().year

    for item in raw_data:
        record = {}

        title = normalize_text(item.get("title", ""))

        # 原始字段
        record["title"] = title
        record["link"] = item.get("link", "")

        # 基础数值特征
        record["area"] = extract_area(item.get("area"))
        record["direction"] = item.get("direction")

        # 楼层信息
        floor_level, total_floors, floor_height = extract_floor_info(item.get("floor"))
        record["floor_level"] = floor_level
        record["total_floors"] = total_floors
        record["floor_height"] = floor_height

        # 户型信息
        rooms, halls, toilets = extract_room_info(title)
        record["rooms"] = rooms
        record["halls"] = halls
        record["toilets"] = toilets

        # 年份与房龄
        build_year = extract_build_year(title)
        record["build_year"] = build_year
        record["house_age"] = current_year - build_year if build_year else None

        # 地址信息（核心改造）
        community, full_address, district = extract_address_info(title)
        record["community"] = community
        record["full_address"] = full_address
        record["district"] = district

        # 目标变量
        record["price_wan"] = extract_price(item.get("price"))
        record["unit_price"] = extract_unit_price(item.get("unitPrice"))

        # 保留有效样本
        if record["area"] and record["unit_price"]:
            cleaned_data.append(record)

    return cleaned_data


def save_csv(data: list[dict], filepath: Path) -> None:
    """保存为 CSV。"""
    if not data:
        print("没有数据可保存")
        return

    fieldnames = [
        "title", "link", "area", "direction",
        "floor_level", "total_floors", "floor_height",
        "rooms", "halls", "toilets",
        "build_year", "house_age", "district", "community", "full_address",
        "price_wan", "unit_price",
    ]

    with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)

    print(f"CSV已保存: {filepath}")


def save_json(data: list[dict], filepath: Path) -> None:
    """保存为 JSON。"""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"JSON已保存: {filepath}")


def print_statistics(data: list[dict]) -> None:
    """输出清洗后统计信息。"""
    if not data:
        print("没有数据可统计")
        return

    print("\n" + "=" * 50)
    print("数据清洗完成统计")
    print("=" * 50)
    print(f"总数据量: {len(data)} 条")

    unit_prices = [d["unit_price"] for d in data if d.get("unit_price")]
    if unit_prices:
        print(f"\n单价范围: {min(unit_prices)} - {max(unit_prices)} 元/㎡")
        print(f"平均单价: {sum(unit_prices) / len(unit_prices):.0f} 元/㎡")

    total_prices = [d["price_wan"] for d in data if d.get("price_wan")]
    if total_prices:
        print(f"\n总价范围: {min(total_prices)} - {max(total_prices)} 万")
        print(f"平均总价: {sum(total_prices) / len(total_prices):.1f} 万")

    areas = [d["area"] for d in data if d.get("area")]
    if areas:
        print(f"\n面积范围: {min(areas)} - {max(areas)} ㎡")
        print(f"平均面积: {sum(areas) / len(areas):.1f} ㎡")

    print("\n缺失值统计:")
    fields = [
        "direction", "floor_level", "rooms", "build_year",
        "district", "community", "full_address",
    ]
    for field in fields:
        missing = sum(1 for d in data if d.get(field) in (None, ""))
        ratio = missing / len(data) * 100
        print(f"  {field}: {missing}/{len(data)} ({ratio:.1f}%)")

    print("=" * 50)


def main(input_json: str = None) -> None:
    """数据清洗主函数，支持传入输入文件路径"""
    print("安居客二手房数据清洗工具")
    print("-" * 40)

    # 使用传入的路径或默认路径
    input_file = input_json or INPUT_JSON

    if not os.path.exists(input_file):
        print(f"错误: 找不到输入文件 {input_file}")
        return

    print(f"正在读取: {input_file}")
    with open(input_file, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    print(f"原始数据量: {len(raw_data)} 条")

    print("\n开始清洗和提取特征...")
    cleaned_data = clean_data(raw_data)

    print("\n保存清洗后数据...")
    save_csv(cleaned_data, OUTPUT_CSV)
    save_json(cleaned_data, OUTPUT_JSON)

    print_statistics(cleaned_data)

    print(f"\n完成！清洗后数据: {len(cleaned_data)} 条")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="安居客二手房数据清洗工具")
    parser.add_argument("--input", "-i", help="输入 JSON 文件路径", default=None)
    args = parser.parse_args()
    main(input_json=args.input)