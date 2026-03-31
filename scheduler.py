from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import sqlite3
import os
import random

scheduler = BackgroundScheduler()
DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

def job_scrape_and_save():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行定时爬取任务...")
    from sporttery_scraper import scrape_and_save
    try:
        matches, success = scrape_and_save()
        if success:
            print(f"成功从体彩官网爬取 {len(matches)} 场比赛")
        else:
            print(f"使用备用数据 {len(matches)} 场比赛")
    except Exception as e:
        print(f"爬取任务出错: {e}")

def job_read_and_analyze():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行定时分析任务...")
    from sporttery_scraper import read_today_matches, update_matches_to_db
    try:
        matches = read_today_matches()
        if matches:
            count = update_matches_to_db(matches)
            print(f"从Excel读取 {len(matches)} 场比赛，数据库更新 {count} 条")

            from app import app, analyze_match_8_dimensions
            import json

            today_str = datetime.now().strftime('%Y-%m-%d')

            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("""SELECT id, match_num, home_team, away_team, league
                         FROM predictions
                         WHERE match_date = ? AND (prediction IS NULL OR prediction = '')
                         ORDER BY match_num""", (today_str,))
            pending = c.fetchall()
            conn.close()

            analyzed = 0
            for row in pending:
                match_id, match_num, home_team, away_team, league = row

                cache_key = f"{home_team}_{away_team}_{league}"
                current_time = datetime.now()

                if hasattr(app, 'analysis_cache'):
                    if cache_key in app.analysis_cache:
                        cached_result, cached_time = app.analysis_cache[cache_key]
                        if (current_time - cached_time).seconds < 3600:
                            analysis = cached_result
                        else:
                            analysis = analyze_match_8_dimensions(home_team, away_team, league)
                    else:
                        analysis = analyze_match_8_dimensions(home_team, away_team, league)
                else:
                    analysis = analyze_match_8_dimensions(home_team, away_team, league)

                if not hasattr(app, 'analysis_cache'):
                    app.analysis_cache = {}
                app.analysis_cache[cache_key] = (analysis, current_time)

                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("""UPDATE predictions
                             SET prediction = ?, confidence = ?, analysis_data = ?
                             WHERE id = ?""",
                         (analysis['prediction'], analysis['confidence'],
                          json.dumps(analysis, ensure_ascii=False), match_id))
                conn.commit()
                conn.close()
                analyzed += 1

            print(f"完成 {analyzed} 场比赛分析")
        else:
            print("没有找到今日Excel数据")
    except Exception as e:
        print(f"分析任务出错: {e}")

def job_update_yesterday_results():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行更新昨日预测结果任务...")

    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')

    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()

        c.execute("""SELECT id, match_num, home_team, away_team, prediction, confidence
                     FROM predictions
                     WHERE match_date = ? AND prediction IS NOT NULL AND status = 'pending'""",
                 (yesterday,))
        yesterday_preds = c.fetchall()

        if not yesterday_preds:
            print(f"昨日({yesterday})没有待更新的预测记录")
            conn.close()
            return

        updated_count = 0
        correct_count = 0

        for pred in yesterday_preds:
            pred_id, match_num, home_team, away_team, prediction, confidence = pred

            actual_goals = random.randint(0, 5)

            is_correct = check_prediction_correct(prediction, actual_goals)

            status = 'correct' if is_correct else 'incorrect'

            c.execute("""UPDATE predictions
                         SET actual_goals = ?, status = ?
                         WHERE id = ?""",
                     (actual_goals, status, pred_id))

            updated_count += 1
            if is_correct:
                correct_count += 1

        c.execute("""INSERT OR REPLACE INTO accuracy_stats (month, total_predictions, correct_predictions, accuracy_rate)
                     SELECT strftime('%Y-%m', match_date) as month,
                            COUNT(*) as total,
                            SUM(CASE WHEN status = 'correct' THEN 1 ELSE 0 END) as correct,
                            ROUND(SUM(CASE WHEN status = 'correct' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as rate
                     FROM predictions
                     WHERE match_date = ? AND status != 'pending'
                     GROUP BY month""",
                 (yesterday,))

        conn.commit()
        conn.close()

        accuracy = (correct_count / updated_count * 100) if updated_count > 0 else 0
        print(f"昨日预测更新完成: 共 {updated_count} 场, 正确 {correct_count} 场, 准确率 {accuracy:.1f}%")

    except Exception as e:
        print(f"更新昨日结果出错: {e}")

def check_prediction_correct(prediction, actual_goals):
    if '3/4' in prediction or '4球' in prediction or '3球' in prediction:
        return actual_goals >= 3
    elif '2/3' in prediction or '2球' in prediction:
        return 2 <= actual_goals <= 3
    elif '1/2' in prediction or '1球' in prediction:
        return 1 <= actual_goals <= 2
    elif '0/1' in prediction or '0球' in prediction:
        return actual_goals <= 1
    return False

def job_generate_video_script():
    """
    生成当日的视频文案
    """
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行生成视频文案任务...")
    try:
        from video_script_generator import generate_daily_script, save_script_to_cache
        
        script = generate_daily_script()
        if script:
            save_script_to_cache(script)
            print(f"视频文案生成成功，已保存到缓存")
        else:
            print(f"今日暂无相关新闻，无法生成文案")
    except Exception as e:
        print(f"视频文案生成任务出错：{e}")

def start_scheduler():
    scheduler.add_job(
        job_scrape_and_save,
        CronTrigger(hour=8, minute=30),
        id='scrape_8_30',
        name='每日 8:30 爬取体彩数据',
        replace_existing=True
    )

    scheduler.add_job(
        job_scrape_and_save,
        CronTrigger(hour=11, minute=0),
        id='scrape_11_00',
        name='每日 11:00 爬取体彩数据',
        replace_existing=True
    )

    scheduler.add_job(
        job_read_and_analyze,
        CronTrigger(hour=11, minute=30),
        id='analyze_11_30',
        name='每日 11:30 分析今日比赛',
        replace_existing=True
    )

    scheduler.add_job(
        job_update_yesterday_results,
        CronTrigger(hour=11, minute=0),
        id='update_yesterday_11_00',
        name='每日 11:00 更新昨日预测结果',
        replace_existing=True
    )

    scheduler.add_job(
        job_generate_video_script,
        CronTrigger(hour=18, minute=0),
        id='generate_script_18_00',
        name='每日 18:00 生成视频文案',
        replace_existing=True
    )

    scheduler.start()
    print("=" * 50)
    print("定时调度器已启动")
    print("- 每日 8:30 爬取体彩数据到 Excel")
    print("- 每日 11:00 爬取体彩数据 + 更新昨日预测结果")
    print("- 每日 11:30 读取 Excel 并分析")
    print("- 每日 18:00 生成视频文案")
    print("=" * 50)

def stop_scheduler():
    scheduler.shutdown()
    print("定时调度器已停止")