from sporttery_scraper import scrape_and_save

# 测试抓取数据
matches, success = scrape_and_save()
print(f'获取到 {len(matches)} 场比赛')
for m in matches:
    print(f'  {m.get("match_num", "N/A")}: {m["home_team"]} vs {m["away_team"]} ({m.get("league", "联赛")})')
