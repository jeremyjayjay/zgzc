import json
import sqlite3
from datetime import datetime
import os

# 数据库路径
DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

def convert_data_to_system_format(scraped_data):
    """
    将爬取的数据转换为系统需要的格式
    """
    system_format_data = []
    
    for item in scraped_data:
        # 提取必要的字段
        match_date = item.get('日期', '')
        match_num = item.get('场次', '')
        league = item.get('联赛', '')
        time = item.get('时间', '')
        home_team = item.get('主队', '')
        away_team = item.get('客队', '')
        final_score = item.get('全场比分', '')
        
        # 计算总进球数
        total_goals = 0
        if ':' in final_score:
            score_parts = final_score.split(':')
            if len(score_parts) == 2:
                try:
                    home_goals = int(score_parts[0])
                    away_goals = int(score_parts[1])
                    total_goals = home_goals + away_goals
                except ValueError:
                    pass
        
        # 构建系统格式的数据
        system_item = {
            'match_num': match_num,
            'match_date': match_date,
            'match_time': time,
            'home_team': home_team,
            'away_team': away_team,
            'league': league,
            'final_score': final_score,
            'total_goals': total_goals,
            'source': '500彩票网爬取'
        }
        
        system_format_data.append(system_item)
    
    return system_format_data

def save_results_to_db(results):
    """
    保存赛果到数据库
    """
    if not results:
        return 0
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    count = 0
    
    for result in results:
        # 检查是否已存在
        c.execute("""SELECT id FROM results 
                     WHERE match_num = ? AND match_date = ?""",
                 (result['match_num'], result['match_date']))
        existing = c.fetchone()
        
        if existing:
            # 更新现有记录
            c.execute("""UPDATE results
                         SET home_team = ?, away_team = ?, league = ?, final_score = ?, total_goals = ?, published_at = ?
                         WHERE match_num = ? AND match_date = ?""",
                     (result['home_team'], result['away_team'], result['league'], result['final_score'],
                      result['total_goals'], datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                      result['match_num'], result['match_date']))
        else:
            # 插入新记录
            c.execute("""INSERT INTO results
                         (match_num, match_date, home_team, away_team, league,
                          final_score, total_goals, result_1, result_2, published_at)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     (result['match_num'], result['match_date'], result['home_team'],
                      result['away_team'], result['league'], result['final_score'],
                      result['total_goals'], '', '',
                      datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        
        # 检查是否有对应的预测记录
        c.execute("""SELECT id FROM predictions 
                     WHERE match_num = ? AND match_date = ?""",
                 (result['match_num'], result['match_date']))
        prediction = c.fetchone()
        
        if prediction:
            # 尝试通过球队名称匹配
            c.execute("""SELECT id, prediction FROM predictions 
                         WHERE match_date = ? 
                         AND (home_team LIKE ? OR away_team LIKE ? OR home_team LIKE ? OR away_team LIKE ?)""",
                     (result['match_date'], 
                      f'%{result["home_team"]}%', f'%{result["home_team"]}%',
                      f'%{result["away_team"]}%', f'%{result["away_team"]}%'))
            predictions = c.fetchall()
            
            for pred_id, prediction_text in predictions:
                # 计算红黑
                from sporttery_scraper import judge_prediction_result
                result_correct = judge_prediction_result(prediction_text, result['total_goals'])
                
                # 更新 predictions 表的 status 字段
                c.execute("""UPDATE predictions
                             SET status = ?
                             WHERE id = ?""",
                         ('correct' if result_correct == '正确' else 'incorrect', pred_id))
                
                # 更新 results 表的 result_1 和 result_2 字段
                c.execute("""UPDATE results
                             SET result_1 = ?, result_2 = ?
                             WHERE match_num = ? AND match_date = ?""",
                         (result_correct, result_correct, result['match_num'], result['match_date']))
        
        count += 1
    
    conn.commit()
    conn.close()
    return count

def update_prediction_status():
    """
    更新预测状态
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 导入判断函数
    from sporttery_scraper import judge_prediction_result
    
    # 获取所有预测记录
    c.execute("SELECT match_num, match_date, prediction FROM predictions")
    predictions = c.fetchall()
    
    updated_count = 0
    for match_num, match_date, prediction in predictions:
        # 查找对应的赛果记录
        c.execute("SELECT final_score, total_goals FROM results WHERE match_num = ? AND match_date = ?",
                 (match_num, match_date))
        result = c.fetchone()
        
        if result:
            final_score, total_goals = result
            # 判断红黑
            result_correct = judge_prediction_result(prediction, total_goals)
            
            # 更新 results 表
            c.execute("UPDATE results SET result_1 = ?, result_2 = ? WHERE match_num = ? AND match_date = ?",
                     (result_correct, result_correct, match_num, match_date))
            
            # 更新 predictions 表的 status 字段
            c.execute("UPDATE predictions SET status = ? WHERE match_num = ? AND match_date = ?",
                     ('correct' if result_correct == '正确' else 'incorrect',
                      match_num, match_date))
            
            updated_count += 1
    
    conn.commit()
    conn.close()
    return updated_count

# 主函数
def main():
    # 读取爬取的数据
    json_file = "前7天的体彩结果-截止至20260330.json"
    if not os.path.exists(json_file):
        print(f"❌ 文件 {json_file} 不存在！")
        return
    
    with open(json_file, 'r', encoding='utf-8') as f:
        scraped_data = json.load(f)
    
    print(f"📊 读取到 {len(scraped_data)} 条爬取数据")
    
    # 转换为系统格式
    system_data = convert_data_to_system_format(scraped_data)
    print(f"🔄 转换为 {len(system_data)} 条系统格式数据")
    
    # 保存到数据库
    saved_count = save_results_to_db(system_data)
    print(f"💾 保存到数据库 {saved_count} 条记录")
    
    # 更新预测状态
    updated_count = update_prediction_status()
    print(f"📈 更新预测状态 {updated_count} 条记录")
    
    print("\n🎉 所有操作完成！")

if __name__ == "__main__":
    main()
