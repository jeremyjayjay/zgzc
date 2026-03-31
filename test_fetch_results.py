from datetime import datetime, timedelta
from sporttery_scraper import fetch_match_results

# 获取今天的比赛结果
today = datetime.now()
print(f"正在获取 {today.strftime('%Y-%m-%d')} 的比赛结果...")
today_results = fetch_match_results(today)
print(f"今天的比赛结果：{len(today_results)} 场")
for result in today_results:
    print(f"  - {result.get('match_num')}: {result.get('home_team')} vs {result.get('away_team')} - {result.get('final_score')}")

# 获取昨天的比赛结果
yesterday = today - timedelta(days=1)
print(f"\n正在获取 {yesterday.strftime('%Y-%m-%d')} 的比赛结果...")
yesterday_results = fetch_match_results(yesterday)
print(f"昨天的比赛结果：{len(yesterday_results)} 场")
for result in yesterday_results:
    print(f"  - {result.get('match_num')}: {result.get('home_team')} vs {result.get('away_team')} - {result.get('final_score')}")

# 合并结果
all_results = today_results + yesterday_results
print(f"\n总共获取到 {len(all_results)} 场比赛结果")
