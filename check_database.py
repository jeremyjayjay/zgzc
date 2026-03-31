import sqlite3
import os
from datetime import datetime

# 数据库路径
DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

# 连接到数据库
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# 查询所有预测记录及其对应的赛果
print("=== 预测记录及其赛果 ===")
c.execute("""
    SELECT p.match_date, p.match_time, p.match_num, p.home_team, p.away_team, p.league, p.prediction, p.confidence, p.status,
           r.final_score, r.total_goals, r.result_1, r.result_2
    FROM predictions p
    LEFT JOIN results r ON p.match_num = r.match_num AND p.match_date = r.match_date
    WHERE p.match_date != ?
    ORDER BY p.match_date DESC, p.match_num ASC
    LIMIT 10
""", (datetime.now().strftime('%Y-%m-%d'),))

rows = c.fetchall()
for row in rows:
    match_date, match_time, match_num, home_team, away_team, league, prediction, confidence, status, final_score, total_goals, result_1, result_2 = row
    
    print(f"\n比赛: {match_date} {match_time} {match_num} {home_team} vs {away_team}")
    print(f"联赛: {league}")
    print(f"预测: {prediction} (把握度: {confidence}%)")
    print(f"状态: {status}")
    print(f"赛果: {final_score} (总进球: {total_goals})")
    print(f"红黑: {result_1} / {result_2}")

# 关闭连接
conn.close()
