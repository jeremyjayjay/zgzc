from sporttery_scraper import fetch_match_results
from datetime import datetime, timedelta

# 测试获取赛果
yesterday = datetime.now() - timedelta(days=1)
results = fetch_match_results(yesterday)
print(f'获取到 {len(results)} 场赛果')
for r in results:
    print(f'  {r.get("match_num", "N/A")}: {r.get("home_team", "")} {r.get("final_score", "")} {r.get("away_team", "")}')
