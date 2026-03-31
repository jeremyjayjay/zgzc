import openpyxl
from openpyxl import Workbook
from datetime import datetime

def create_template():
    wb = Workbook()
    ws = wb.active
    ws.title = '今日赛事'

    headers = ['比赛编号', '主队', '客队', '联赛', '比赛时间']
    ws.append(headers)

    example_data = [
        ['周三001', '拜仁', '多特', '德甲', '19:30'],
        ['周三002', '巴萨', '皇马', '西甲', '21:00'],
        ['周三003', '曼联', '曼城', '英超', '22:00'],
    ]

    for row in example_data:
        ws.append(row)

    ws.append([])
    ws.append(['填写说明：'])
    ws.append(['1. 比赛编号格式：周X + 数字序号，如：周三001'])
    ws.append(['2. 主队/客队：请填写球队全称或常用简称'])
    ws.append(['3. 联赛：请填写联赛名称，如：英超、德甲、西甲等'])
    ws.append(['4. 比赛时间：格式为 HH:MM，24小时制'])
    ws.append([])
    ws.append(['保存文件名为：sporttery_matches_YYYYMMDD.xlsx 格式'])
    ws.append(['然后上传到系统进行自动分析'])

    filename = 'sporttery_matches_template.xlsx'
    wb.save(filename)
    print(f'已创建模板文件: {filename}')
    return filename

if __name__ == '__main__':
    create_template()