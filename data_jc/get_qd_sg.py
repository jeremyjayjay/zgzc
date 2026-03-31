import random
import time
from datetime import datetime
import requests
from bs4 import BeautifulSoup
import json


def max_distance_or_length(lst, target):
    """
    计算某元素在列表中最长间隔不出现的次数
    :param lst: 列表
    :param target: 目标元素
    :return: 次数
    """
    if not lst:
        return 0  # 如果列表为空，返回0（但题目要求返回列表长度，这里按0处理以符合空列表的实际情况）

    positions = [i for i, x in enumerate(lst) if x == target]  # 找到所有目标元素的位置
    if not positions:
        return len(lst)  # 如果没有目标元素，返回列表长度

    max_interval = 0  # 初始化最大间隔为0
    y1 = positions[0]  # 从列表开始到第一个目标元素的间隔
    y2 = len(lst) - positions[-1] - 1  # 从列表结束到最后一个目标元素的间隔（注意要减去最后一个目标元素本身）

    # 遍历位置列表（除了最后一个），计算相邻位置之间的间隔
    for i in range(len(positions) - 1):
        interval = positions[i + 1] - positions[i] - 1  # 计算间隔（不包括两个位置上的元素本身）
        max_interval = max(max_interval, interval)

        # 返回y1、y2和m中的最大值
    return max(y1, y2, max_interval)


def find_high_frequency_goal_range(goals):
    # print(goals)
    # counter = Counter(goals)
    #
    # # 将Counter对象转换成列表，其中每个元素是一个(key, value)对
    # # 然后根据value（即元素出现的次数）进行降序排序
    # most_common = counter.most_common()
    #
    # # 创建一个空字典来存储结果
    # result = {}
    #
    # # 遍历排序后的列表，将数量最多的两个元素添加到结果字典中
    # for element, count in most_common[:2]:
    #     result[element] = count
    # print(result)
    # 检查列表长度
    if len(goals) != 10:
        return "无高频进球"

    # 定义进球范围及其对应的计数
    ranges = {
        '12球': 0,
        '23球': 0,
        '34球': 0,
        '45球': 0
    }

    # 遍历进球，统计每个范围的出现次数
    for goal in goals:
        if 1 <= int(goal) <= 2:
            ranges['12球'] += 1
        if 2 <= int(goal) <= 3:
            ranges['23球'] += 1
        if 3 <= int(goal) <= 4:
            ranges['34球'] += 1
        if 4 <= int(goal) <= 5:
            ranges['45球'] += 1

    # 找到高频进球范围及其出现次数
    max_count = 0
    high_freq_range = None
    for range_name, count in ranges.items():
        if count > max_count:
            max_count = count
            high_freq_range = range_name

    # 验证权重是否大于50%
    if max_count >= len(goals) // 2:
        return high_freq_range
    else:
        return "无高频进球"


def list_item_zh(item_list, list_type):
    target_list = []
    if list_type == "jqs":
        for goal in item_list:
            if 1 <= int(goal) <= 2:
                target_list.append('12球')
            elif 2 <= int(goal) <= 3:
                target_list.append('23球')
            elif 3 <= int(goal) <= 4:
                target_list.append('34球')
            elif 4 <= int(goal) <= 5:
                target_list.append('45球')
        return target_list
    else:
        target_list = item_list
        return target_list


def js_sbcbp_rate(r):
    """
    计算上半场平的概率
    :return: 返回上半场不平的比例
    """
    p_sl = r.count("平")
    rate = round(p_sl / len(r) * 100, 1)
    targ = str(rate) + "%"
    return targ

def get_jxz_bs_team():
    url = "https://trade.500.com/jczq/"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3'
    }
    response2 = requests.get(url, headers=headers)
    response2.encoding = 'GBK'
    # response2.encoding = response2.apparent_encoding
    soup2 = BeautifulSoup(response2.text, 'html.parser')

    td_tags = soup2.find_all('tr')

    date_html = soup2.find_all('span', class_='bet-date')
    # print(soup2)
    year = date_html[0].text.split("-")[0]

    target_list = []
    for td in td_tags[4: -1]:
        t1 = td.find_all('td')
        print("\n")
        ss_s_pl = t1[5].text[0:4]
        ss_p_pl = t1[5].text[4:8]
        ss_f_pl = t1[5].text[8:12]
        ss_num = t1[0].text
        ss_name = t1[1].text.strip("\n")
        bs_time = year + "-" + t1[2].text
        bs_dz = t1[3].text.replace("\n", "").replace("VS", " VS ")

        for y, x in zip(bs_dz.split(" VS "), str(t1[3]).split('<i class="team-vs">VS</i>')):
            hy = x.split('href="')[1].split('" target')[0].split('/team/')[1].split('/')[0]
            d = {}
            d['ss_num'] = ss_num
            d['ss_name'] = ss_name
            d['bs_time'] = bs_time
            d['bs_dz'] = bs_dz
            d['team_id'] = hy
            d['team_name'] = y
            d['ss_s_pl'] = ss_s_pl
            d['ss_p_pl'] = ss_p_pl
            d['ss_f_pl'] = ss_f_pl
            target_list.append(d)
    return target_list


def js_gpjq_lx_wcx_cs(gpjq, source_list):
    tr_list = []
    for i in source_list:
        if i == '1':
            tr_list.append('12球')
        elif i == '2':
            tr_list.append('12球|23球')
        elif i == '3':
            tr_list.append('23球|34球')
        elif i == '4':
            tr_list.append('34球|45球')
        elif i == '5':
            tr_list.append('45球')
        else:
            tr_list.append('非高频球')
    lx_wcx = 0
    for i in tr_list:
        if gpjq not in i:
            lx_wcx += 1
        else:
            break

    return lx_wcx


import pandas as pd
import random
import requests
from bs4 import BeautifulSoup
from datetime import datetime


def get_data_by_ss_id():
    res_list = []

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
        'connection': 'close'
    }
    user_agent_list = [
        "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/68.0.3440.106 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/67.0.3396.99 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; …) Gecko/20100101 Firefox/61.0",
        "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/64.0.3282.186 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/62.0.3202.62 Safari/537.36",
        "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/45.0.2454.101 Safari/537.36",
        "Mozilla/4.0 (compatible; MSIE 7.0; Windows NT 6.0)",
        "Mozilla/5.0 (Macintosh; U; PPC Mac OS X 10.5; en-US; rv:1.9.2.15) Gecko/20110303 Firefox/3.6.15",
    ]
    headers['User-Agent'] = random.choice(user_agent_list)

    jxz_team_list = get_jxz_bs_team()

    weekday_name_list = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    weekday_index = datetime.now().weekday()  # 获取周几（0-6，周一为0）
    week = weekday_name_list[weekday_index]

    for i in jxz_team_list:
        print(i['team_name'])

        bs_num = i['ss_num']
        if bs_num[0: 2] != week:
            break
        bs_time = i['bs_time']
        dz_team = i['bs_dz']
        ss_name = i['ss_name']

        team_name = i["team_name"]

        sleep_time = random.uniform(3, 5)
        # time.sleep(sleep_time)

        qd_dict = {}
        href = ''
        qd_id = i["team_id"]

        url3 = "https://liansai.500.com/team/%s/teamfixture" % i['team_id']
        print(url3)
        url4 = "https://liansai.500.com/team/%s/" % i['team_id']

        response3 = requests.get(url3, headers=headers)
        response4 = requests.get(url4, headers=headers)

        response3.encoding = response3.apparent_encoding
        soup3 = BeautifulSoup(response3.text, 'html.parser')

        response4.encoding = response4.apparent_encoding
        soup4 = BeautifulSoup(response4.text, 'html.parser')

        td_tags3 = soup3.find_all('tr')
        td_tags4 = soup4.find_all('tr')

        try:
            t4 = td_tags4[6].find_all('td')
            team_sj = str(t4[1]).split('价：')[1].split('欧')[0]
        except:
            team_sj = ""

        bf_all_list = []
        jq_res_list = []  # 进球列表
        dq_res_list = []  # 丢球列表
        jqs_list = []
        sbc_list = []
        bqc_all_res_list = []
        for tr in td_tags3[5: -13]:

            t3 = tr.find_all('td')
            if len(t3):
                ls_dz = str(t3[-1]).split('itle="')[1].split('">析')[0].split('数据分析')[0]
                zhu_team = ls_dz.split('VS')[0]
                ke_team = ls_dz.split('VS')[1]
                bf_all = t3[3].get_text().replace(" ", "").replace("\n", "").replace("\t", "")
                bf = bf_all.split('(')[0]
                if zhu_team in team_name:
                    jq_res_list.append(bf.split(':')[0])
                    dq_res_list.append(bf.split(':')[1])
                else:
                    jq_res_list.append(bf.split(':')[1])
                    dq_res_list.append(bf.split(':')[0])
                q1 = int(bf.split(":")[0])
                q2 = int(bf.split(":")[1])
                jqs = str(q1 + q2)

                bqc_r = bf_all.split('(')[1][0:-1]
                bq1 = bqc_r.split(":")[0]
                bq2 = bqc_r.split(":")[1]
                if bq1 > bq2:
                    bqc_res = "胜"
                elif bq1 == bq2:
                    bqc_res = "平"
                else:
                    bqc_res = "负"

                # 完整半全场结果
                bqc_all_r = bf_all.split('(')[0]
                bq_all_1 = bqc_all_r.split(":")[0]
                bq_all_2 = bqc_all_r.split(":")[1]
                if bq_all_1 > bq_all_2:
                    bqc_all_res = "胜"
                elif bq_all_1 == bq_all_2:
                    bqc_all_res = "平"
                else:
                    bqc_all_res = "负"

                bqc_last_res = bqc_res + bqc_all_res

                jqs_list.append(jqs)
                sbc_list.append(bqc_res)
                bqc_all_res_list.append(bqc_last_res)
                # for fr in t3:
                bf_all_list.append(bf_all)
        gpjq = find_high_frequency_goal_range(jqs_list[0:10])  # 高频进球
        zhh_jqs_list = list_item_zh(jqs_list, "jqs")
        qd_dict['team_id'] = qd_id
        qd_dict['team_name'] = team_name
        qd_dict['team_pm'] = ''
        qd_dict['team_href'] = href
        qd_dict['team_bf_all_list'] = bf_all_list
        qd_dict['team_jqs_res_list'] = str(jqs_list)
        qd_dict['team_sbc_res_list'] = str(sbc_list)
        qd_dict['team_gp_jqs'] = gpjq
        qd_dict['team_sbc_jq_rate'] = js_sbcbp_rate(sbc_list) if len(sbc_list) != 0 else ""
        if gpjq == "无高频进球":
            qd_dict['team_lx_gp_jqs_wcx'] = "无高频进球"
            team_lx_gp_jqs_wcx_max = "0"
        else:
            team_lx_gp_jqs_wcx_max = str(max_distance_or_length(zhh_jqs_list, gpjq))
            team_lx_gp_jqs_wcx = zhh_jqs_list.index(gpjq)
            qd_dict['team_lx_gp_jqs_wcx'] = js_gpjq_lx_wcx_cs(gpjq, jqs_list)
        qd_dict['team_gp_jqs_wcx_max_cs'] = team_lx_gp_jqs_wcx_max
        try:
            wz = str(sbc_list.index("平"))
        except:
            wz = ""
        qd_dict['team_lx_sbcp_wcx'] = wz
        qd_dict['team_sbcp_wcx_max_cs'] = str(max_distance_or_length(sbc_list, "平"))
        qd_dict['bs_num'] = bs_num
        print(bs_num)
        qd_dict['bs_time'] = bs_time
        qd_dict['dz_team'] = dz_team
        qd_dict['ss_name'] = ss_name
        jq_pjjq = str(sum([int(i) for i in jqs_list[0: 6]]) / 6)[0:4]
        jq_zj_ten = str(sum([int(i) for i in jq_res_list[0: 6]]) / 6)[0:4]
        dq_zj_ten = str(sum([int(i) for i in dq_res_list[0: 6]]) / 6)[0:4]
        qd_dict['jq_pjjq'] = jq_pjjq
        qd_dict['jq_res_list'] = jq_res_list
        qd_dict['dq_res_list'] = dq_res_list
        qd_dict['jq_zj_ten'] = jq_zj_ten  # 近6场平均进球
        qd_dict['dq_zj_ten'] = dq_zj_ten  # 近6场平均丢球
        qd_dict['bqc_res_list'] = str(bqc_all_res_list)
        qd_dict['ss_s_pl'] = i['ss_s_pl']
        qd_dict['ss_p_pl'] = i['ss_p_pl']
        qd_dict['ss_f_pl'] = i['ss_f_pl']
        qd_dict['team_sj'] = team_sj
        res_list.append(qd_dict)

    # 将数据转换为DataFrame
    df = pd.DataFrame(res_list)

    # 定义列名顺序（根据原始SQL插入语句的字段顺序）
    columns = [
        'team_id', 'team_name', 'team_pm', 'team_href', 'team_bf_all_list',
        'team_jqs_res_list', 'team_sbc_res_list', 'team_gp_jqs', 'team_sbc_jq_rate',
        'team_lx_gp_jqs_wcx', 'team_gp_jqs_wcx_max_cs', 'team_lx_sbcp_wcx',
        'team_sbcp_wcx_max_cs', 'bs_num', 'bs_time', 'dz_team', 'ss_name',
        'jq_pjjq', 'jq_res_list', 'dq_res_list', 'jq_zj_ten', 'dq_zj_ten',
        'bqc_res_list', 'ss_s_pl', 'ss_p_pl', 'ss_f_pl', 'team_sj'
    ]

    # 重新排列列顺序
    df = df[columns]

    # 生成带日期的文件名
    today_date = datetime.now().strftime("%Y%m%d")
    excel_file_path = f"./jc_data_{today_date}.xlsx"
    df.to_excel(excel_file_path, index=False, engine='openpyxl')

    print(f"数据已保存到 {excel_file_path}")


# 注意：需要确保以下函数已定义或导入：
# get_jxz_bs_team(), find_high_frequency_goal_range(), list_item_zh(),
# js_sbcbp_rate(), max_distance_or_length(), js_gpjq_lx_wcx_cs()


if __name__ == '__main__':
    get_data_by_ss_id()
    # goals = [1, 3, 4, 2, 2, 1, 0, 2, 3, 1]
    # print(find_high_frequency_goal_range(goals))
    # get_jr_bs_team()