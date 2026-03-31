import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

def get_prediction_json_file():
    today_str = datetime.now().strftime('%Y%m%d')
    return f"预测数据-截止至{today_str}.json"

def export_predictions():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # 从数据库中获取所有预测记录
    c.execute("""
        SELECT id, match_num, match_date, match_time, home_team, away_team, league, prediction, confidence, analysis_data, status
        FROM predictions
        ORDER BY match_date DESC, match_num ASC
    """)
    rows = c.fetchall()
    conn.close()
    
    # 转换为 JSON 格式
    predictions = []
    for row in rows:
        prediction = {
            'id': row[0],
            'match_num': row[1],
            'date': row[2],
            'time': row[3],
            'home_team': row[4],
            'away_team': row[5],
            'league': row[6],
            'prediction': row[7],
            'confidence': row[8],
            'analysis': json.loads(row[9]) if row[9] else None,
            'status': row[10]
        }
        predictions.append(prediction)
    
    # 保存到 JSON 文件
    json_file = get_prediction_json_file()
    data = {
        'predictions': predictions,
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"成功导出 {len(predictions)} 条预测记录到 {json_file}")
    return predictions

if __name__ == "__main__":
    export_predictions()