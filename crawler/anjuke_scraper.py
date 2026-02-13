"""
安居客重庆南岸区二手房数据爬虫
使用Selenium模拟浏览器爬取，避免反爬虫限制
"""

import json
import time
import os
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options as ChromeOptions

# 当前文件夹路径
CRAWLER_DIR = Path(__file__).parent
output_json = CRAWLER_DIR / "anjuke_data.json"


def setup_driver():
    """设置Chrome浏览器"""
    options = ChromeOptions()
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
    options.add_argument('--start-maximized')
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(30)
    return driver


def parse_property(item, page_num, idx):
    """解析单个房源信息"""
    house = {
        'index': idx + 1,
        'page': page_num
    }

    try:
        # 标题和链接
        title_el = item.find_element(By.CSS_SELECTOR, '.property-content-title a, h3 a, a')
        house['title'] = title_el.text.strip()
        house['link'] = title_el.get_attribute('href')
    except:
        pass

    try:
        # 详细信息
        details_el = item.find_element(By.CSS_SELECTOR, '.property-content-detail')
        details_text = details_el.text

        # 户型
        import re
        room_match = re.search(r'(\d+)室(\d+)厅(\d+)卫', details_text)
        if room_match:
            house['roomType'] = room_match.group(0)

        # 面积
        area_match = re.search(r'([\d.]+)㎡', details_text)
        if area_match:
            house['area'] = area_match.group(1) + '㎡'

        # 楼层
        floor_match = re.search(r'(高层|中层|低层|\d+层).*?共(\d+)层', details_text)
        if floor_match:
            house['floor'] = floor_match.group(0)

        # 朝向
        dir_match = re.search(r'(东南|西南|东北|西北|东|南|西|北|南北通透)', details_text)
        if dir_match:
            house['direction'] = dir_match.group(1)
    except:
        pass

    try:
        # 总价
        price_el = item.find_element(By.CSS_SELECTOR, '.property-price-total, .property-price')
        house['price'] = price_el.text.strip()
    except:
        pass

    try:
        # 单价
        unit_el = item.find_element(By.CSS_SELECTOR, '.property-price-average, .unit-price')
        house['unitPrice'] = unit_el.text.strip()
    except:
        pass

    return house


def scrape_anjuke():
    """主爬取函数"""
    driver = setup_driver()
    all_houses = []
    base_url = "https://chongqing.anjuke.com/sale/nanana/"

    print("开始爬取安居客二手房数据...")

    for page in range(1, 11): 
        print(f"\n正在爬取第 {page} 页...")

        url = base_url if page == 1 else f"{base_url}p{page}/"

        try:
            driver.get(url)
            time.sleep(3)

            # 等待房源加载
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.CLASS_NAME, "property"))
            )

            # 滚动页面
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # 查找房源
            items = driver.find_elements(By.CLASS_NAME, "property")
            print(f"找到 {len(items)} 个房源")

            for idx, item in enumerate(items):
                house_info = parse_property(item, page, idx)
                if house_info.get('title'):
                    all_houses.append(house_info)
                    print(f"  [{len(all_houses)}] {house_info.get('title', '')[:30]}... - {house_info.get('price', '')}")

        except Exception as e:
            print(f"爬取第 {page} 页失败: {e}")
            continue

    driver.quit()

    # 保存数据
    if all_houses:
        # 保存JSON到当前文件夹
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(all_houses, f, ensure_ascii=False, indent=2)
        print(f"\n✓ JSON已保存: {output_json}")
        print(f"\n爬取完成！共获取 {len(all_houses)} 条房源数据")
    else:
        print("\n未获取到数据")


if __name__ == "__main__":
    scrape_anjuke()
