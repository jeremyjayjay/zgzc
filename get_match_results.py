import requests
from bs4 import BeautifulSoup
import json
from datetime import datetime, timedelta
import os

# 基础URL（日期d会自动替换）
BASE_URL = "https://zx.500.com/jczq/kaijiang.php?playid=3&d={}&all=1"

USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

def crawl_lottery_last_n_days(n: int):
    """
    爬取前n天的竞彩比赛结果（汇总JSON）
    :param n: 前n天（数字，如3代表近3天）
    """
    if n <= 0:
        print("❌ 请输入大于0的数字！")
        return []

    all_match_data = []  # 汇总所有日期的比赛数据
    today = datetime.now()  # 今天日期

    # -------------------------- 1. 生成前n天的日期列表 --------------------------
    date_list = []
    for i in range(1, n + 1):
        # 计算前i天的日期，格式：2026-03-29（网站参数格式）
        target_date = today - timedelta(days=i)
        date_str = target_date.strftime("%Y-%m-%d")
        date_list.append(date_str)

    print(f"📅 即将爬取前{n}天数据，日期列表：{date_list}")

    # -------------------------- 2. 循环爬取每一天的数据 --------------------------
    for date in date_list:
        try:
            url = BASE_URL.format(date)
            print(f"\n🔍 正在爬取日期：{date}")

            # 访问页面
            headers = {
                'User-Agent': USER_AGENT,
                'Referer': 'https://zx.500.com/',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            }
            response = requests.get(url, headers=headers, timeout=15, verify=False)
            response.encoding = 'utf-8'

            if response.status_code == 200:
                # 解析页面，使用正确的编码
                response.encoding = 'gb2312'  # 500彩票网使用gb2312编码
                soup = BeautifulSoup(response.content, 'html.parser', from_encoding='gb2312')
                
                # 提取表格数据
                table = soup.find('table', class_='ld_table')
                if table:
                    rows = table.find_all('tr')
                    
                    # 遍历行（跳过表头）
                    for row in rows[1:]:
                        tds = row.find_all('td')
                        if len(tds) < 7:
                            continue

                        # 组装数据（增加日期字段，区分每一天）
                        match_item = {
                            "日期": date,
                            "场次": tds[0].get_text(strip=True),
                            "联赛": tds[1].get_text(strip=True),
                            "时间": tds[2].get_text(strip=True),
                            "主队": tds[3].get_text(strip=True),
                            "客队": tds[5].get_text(strip=True),
                            "全场比分": tds[6].get_text(strip=True),
                            "赔率": tds[4].get_text(strip=True)
                        }
                        all_match_data.append(match_item)

                    print(f"✅ {date} 爬取完成，当前累计数据：{len(all_match_data)} 条")
                else:
                    print(f"⚠️ {date} 未找到表格数据")
            else:
                print(f"⚠️ {date} 访问失败，状态码：{response.status_code}")

        except Exception as e:
            print(f"⚠️ {date} 爬取失败：{str(e)}")
            continue

    # -------------------------- 3. 生成JSON文件 --------------------------
    # 今天日期格式化（文件名用）
    today_str = today.strftime("%Y%m%d")
    file_name = f"前{n}天的体彩结果-截止至{today_str}.json"

    # 保存汇总数据
    with open(file_name, "w", encoding="utf-8") as f:
        json.dump(all_match_data, f, ensure_ascii=False, indent=4)

    # -------------------------- 4. 输出结果 --------------------------
    print(f"\n🎉 全部爬取完成！")
    print(f"📊 总数据量：{len(all_match_data)} 条")
    print(f"📁 文件已保存：{file_name}")

    return all_match_data

# ====================== 调用方法（只需改这里的数字n） ======================
if __name__ == "__main__":
    # 示例：n=7 → 爬取前7天所有比赛结果
    crawl_lottery_last_n_days(n=7)
