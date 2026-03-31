import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

print("=== 数据库预测记录 ===")
c.execute("SELECT match_num, match_date, home_team, away_team FROM predictions ORDER BY match_date DESC, match_num ASC LIMIT 20")
rows = c.fetchall()

if rows:
    for row in rows:
        print(f"场次: {row[0]}, 日期: {row[1]}, 主队: {row[2]}, 客队: {row[3]}")
else:
    print("没有预测记录")

print("\n=== 数据库赛果记录 ===")
c.execute("SELECT match_num, match_date, home_team, away_team, final_score FROM results ORDER BY match_date DESC, match_num ASC LIMIT 20")
rows = c.fetchall()

if rows:
    for row in rows:
        print(f"场次: {row[0]}, 日期: {row[1]}, 主队: {row[2]}, 客队: {row[3]}, 比分: {row[4]}")
else:
    print("没有赛果记录")

conn.close()