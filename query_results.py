import sqlite3

# 连接到数据库
conn = sqlite3.connect('predictions.db')
c = conn.cursor()

# 查询所有预测记录
c.execute('''
SELECT match_num, match_date, home_team, away_team, prediction, status 
FROM predictions 
''')

predictions = c.fetchall()
print("预测记录：")
for row in predictions:
    print(row)

# 查询所有状态为 correct 的预测记录
c.execute('''
SELECT match_num, match_date, home_team, away_team, prediction, status 
FROM predictions 
WHERE status = 'correct'
''')

correct_predictions = c.fetchall()
print("\n状态为 correct 的预测记录：")
for row in correct_predictions:
    print(row)
    # 检查是否有对应的赛果记录
    c.execute('''
    SELECT id FROM results 
    WHERE match_num = ? AND match_date = ?
    ''', (row[0], row[1]))
    result = c.fetchone()
    if result:
        print(f"  ✅ 有对应的赛果记录")
    else:
        print(f"  ❌ 没有对应的赛果记录")

# 关闭连接
conn.close()
