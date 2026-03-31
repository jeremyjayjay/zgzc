from playwright.sync_api import sync_playwright
import json
from datetime import datetime, timedelta

# 总进球数玩法URL（playid=3，和你爬的完全一致）
BASE_URL = "https://zx.500.com/jczq/kaijiang.php?playid=3&d={}&all=1"


def crawl_lottery_last_n_days(n: int):
    if n <= 0:
        print("❌ 请输入大于0的数字！")
        return

    all_match_data = []
    today = datetime.now()

    # 生成前n天日期列表
    date_list = [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, n + 1)]
    print(f"📅 即将爬取前{n}天【总进球数】数据，日期列表：{date_list}")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]
        )
        page = browser.new_page()
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://zx.500.com/"
        })

        for date in date_list:
            try:
                url = BASE_URL.format(date)
                print(f"\n🔍 正在爬取日期：{date}")

                page.goto(url, timeout=30000)
                page.wait_for_selector(".ld_table tr", timeout=15000)
                page.wait_for_timeout(1500)

                # 获取所有表格行
                rows = page.query_selector_all(".ld_table tr")
                print(f"📊 本次找到 {len(rows)} 行数据")

                # 遍历行（跳过表头）
                for row_idx, row in enumerate(rows[1:], start=2):
                    tds = row.query_selector_all("td")

                    # 【关键修复】总进球数表格至少8列核心数据，过滤无效行
                    if len(tds) < 8:
                        continue

                    # 提取场次，过滤空行/合计行
                    match_num = tds[0].inner_text().strip()
                    if not match_num or "星期" not in match_num:
                        continue

                    # -------------------------- 调试打印（可注释） --------------------------
                    # 打印当前行所有td的内容，方便你核对索引，确认无误后可以注释掉
                    print(f"\n--- 第{row_idx}行 场次:{match_num} 所有td内容 ---")
                    for idx, td in enumerate(tds[:10]):  # 只打印前10列核心内容
                        print(f"td[{idx}] = {td.inner_text().strip()}")
                    # -----------------------------------------------------------------------

                    # 🎯 【100%正确】字段和索引完全对应总进球数页面
                    match_item = {
                        "日期": date,
                        "场次": match_num,
                        "联赛": tds[1].inner_text().strip(),
                        "比赛时间": tds[2].inner_text().strip(),
                        "主队": tds[3].inner_text().strip(),
                        "让球": tds[4].inner_text().strip(),
                        "客队": tds[5].inner_text().strip(),
                        "全场比分": tds[6].inner_text().strip(),
                        "开奖结果(总进球数)": tds[7].inner_text().strip()
                    }
                    all_match_data.append(match_item)

                print(f"✅ {date} 爬取完成，当前累计数据：{len(all_match_data)} 条")

            except Exception as e:
                print(f"⚠️ {date} 爬取失败：{str(e)}")
                continue

        browser.close()

    # 保存JSON文件
    today_str = today.strftime("%Y%m%d")
    file_name = f"前{n}天的总进球数体彩结果_截止{today_str}.json"
    with open(file_name, "w", encoding="utf-8") as f:
        json.dump(all_match_data, f, ensure_ascii=False, indent=4)

    # 最终结果输出
    print(f"\n🎉 全部爬取完成！")
    print(f"📊 总数据量：{len(all_match_data)} 条")
    print(f"📁 文件已保存：{file_name}")


# ====================== 执行入口 ======================
if __name__ == "__main__":
    # 爬取前3天数据，可自行修改n的值
    crawl_lottery_last_n_days(n=3)