import sys
import os

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import load_predictions_from_json, save_predictions_to_json, cleanup_today_matches, generate_daily_matches, get_prediction_results

print("=== 测试预测数据 JSON 读写功能 ===")

# 测试加载预测数据
print("\n1. 测试加载预测数据:")
predictions = load_predictions_from_json()
print(f"加载到 {len(predictions)} 条预测记录")
for pred in predictions:
    print(f"  - {pred.get('match_num')}: {pred.get('home_team')} vs {pred.get('away_team')} (日期: {pred.get('date')})")

# 测试清理功能
print("\n2. 测试清理功能:")
cleanup_today_matches()

# 重新加载数据
predictions = load_predictions_from_json()
print(f"清理后剩余 {len(predictions)} 条预测记录")
for pred in predictions:
    print(f"  - {pred.get('match_num')}: {pred.get('home_team')} vs {pred.get('away_team')} (日期: {pred.get('date')})")

# 测试生成每日比赛
print("\n3. 测试生成每日比赛:")
matches, source = generate_daily_matches()
print(f"生成了 {len(matches)} 场比赛，数据源: {source}")
for match in matches:
    print(f"  - {match.get('match_num')}: {match.get('home_team')} vs {match.get('away_team')} (预测: {match.get('prediction')}, 把握度: {match.get('confidence')}%)")

# 测试获取预测结果
print("\n4. 测试获取预测结果:")
results = get_prediction_results()
print(f"今日预测: {len(results.get('today_predictions', []))} 场")
print(f"昨日赛果: {len(results.get('yesterday_results', []))} 场")
print(f"所有预测: {len(results.get('all_predictions', []))} 场")

print("\n=== 测试完成 ===")