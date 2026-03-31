from app import load_predictions_from_json

# 加载预测数据
predictions = load_predictions_from_json()

print(f"预测记录数量: {len(predictions)}")
for i, p in enumerate(predictions):
    print(f"预测 {i+1}:")
    print(f"  比赛编号: {p.get('match_num')}")
    print(f"  主队: {p.get('home_team')}")
    print(f"  客队: {p.get('away_team')}")
    print(f"  日期: {p.get('date')}")
    print(f"  时间: {p.get('time')}")
    print(f"  联赛: {p.get('league')}")
    print(f"  预测: {p.get('prediction')}")
    print()
