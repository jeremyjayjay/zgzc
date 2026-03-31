import sqlite3

DB_PATH = 'd:/A2UI-0302/worldcup-news-blog/predictions.db'
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# 修正状态判断
# 埃门 vs 坎布尔：预测2/3球，实际6球 - 错误
c.execute("""UPDATE predictions 
SET status = 'incorrect'
WHERE home_team = '埃门' AND away_team = '坎布尔' AND actual_goals = 6""")

# 唐卡斯特 vs 维尔港：预测2/3球，实际1球 - 错误
c.execute("""UPDATE predictions 
SET status = 'incorrect'
WHERE home_team = '唐卡斯特' AND away_team = '维尔港' AND actual_goals = 1""")

conn.commit()

# 显示最终数据
c.execute('SELECT id, match_num, match_date, home_team, away_team, prediction, confidence, status, actual_goals FROM predictions')
print('最终数据:')
for row in c.fetchall():
    pred = row[5]
    actual = row[8]
    status = row[7]
    result = '红' if status == 'correct' else '黑'
    print(f'{row[1]}: {row[3]} vs {row[4]} | 预测:{pred} | 实际:{actual}球 | {result}')

conn.close()
