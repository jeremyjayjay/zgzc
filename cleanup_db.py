import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

print("=== 清理前的预测记录 ===")
c.execute("SELECT match_num, match_date, home_team, away_team FROM predictions ORDER BY match_date DESC, match_num ASC")
rows = c.fetchall()
for row in rows:
    print(f"场次: {row[0]}, 日期: {row[1]}, 主队: {row[2]}, 客队: {row[3]}")

# 只保留周日001和周一001的记录
c.execute("DELETE FROM predictions WHERE match_num NOT IN ('周日001', '周一001')")
conn.commit()

print("\n=== 清理后的预测记录 ===")
c.execute("SELECT match_num, match_date, home_team, away_team FROM predictions ORDER BY match_date DESC, match_num ASC")
rows = c.fetchall()
if rows:
    for row in rows:
        print(f"场次: {row[0]}, 日期: {row[1]}, 主队: {row[2]}, 客队: {row[3]}")
else:
    print("没有预测记录")

print(f"\n清理完成，删除了 {c.rowcount} 条记录")

conn.close()