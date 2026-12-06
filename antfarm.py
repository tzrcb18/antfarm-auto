# -*- coding: utf-8 -*-
import os
import time
import requests
import re
from bs4 import BeautifulSoup
from datetime import datetime

WECOM_KEY = os.getenv("WECOM_WEBHOOK_KEY")
URL_LIST = [
    "https://app.ali213.net/gl/562127.html"
]
FLAG_FILE = "flag.txt"


def send_wechat_text(title, content):
    webhook = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={WECOM_KEY}"
    msg = {
        "msgtype": "text",
        "text": {
            "content": f"{title}\n{content}"
        }
    }
    res = requests.post(webhook, json=msg)
    print("推送返回：", res.json())
    return res.json()


def get_today_qa(url, target_md):
    """
    解析页面，只返回目标MM.DD的问答
    :param url: 页面链接
    :param target_md: 当日月日字符串，例如 "12.06"
    :return: dict 问答对象 / None 找不到当天数据
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "Chrome/120.0.0.0 Safari/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=15)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
        pure_text = soup.get_text(separator="\n")
        print("页面文本片段:\n", pure_text[:3000])

        block_pattern = re.compile(r"【(\d+\.\d+)】")
        blocks = block_pattern.split(pure_text)
        # blocks 结构: ["前缀文本", "11.13", "块内容", "11.12", "块内容", ...]

        for i in range(1, len(blocks), 2):
            date_str = blocks[i].strip()
            block_content = blocks[i + 1].strip()
            if date_str != target_md:
                continue
            # 匹配问答
            qa_pat = re.compile(r"(.*？)\s*([^\n]+)")
            qa_list = qa_pat.findall(block_content)
            qa_list = [(q.strip(), a.strip()) for q, a in qa_list
                       if q.strip() and a.strip()]
            if len(qa_list) >= 2:
                return {
                    "date": date_str,
                    "q1": qa_list[0][0],
                    "ans1": qa_list[0][1],
                    "q2": qa_list[1][0],
                    "ans2": qa_list[1][1]
                }
        # 遍历完没有匹配到当日
        return None

    except Exception as e:
        print(f"访问/解析异常: {str(e)}")
        return None


def load_sent_dates():
    sent = set()
    if os.path.exists(FLAG_FILE):
        with open(FLAG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s:
                    sent.add(s)
    return sent


def save_sent_dates(sent_set):
    with open(FLAG_FILE, "w", encoding="utf-8") as f:
        for d in sent_set:
            f.write(d + "\n")


if __name__ == "__main__":
    sent_dates = load_sent_dates()
    # 获取今日 MM.DD，补零格式 如 "12.06"
    today_md = datetime.now().strftime("%m.%d")
    print(f"脚本运行当日月日：{today_md}")

    # ✅核心：今天已经推送过，直接全部跳过，不访问网页，不推送
    if today_md in sent_dates:
        print(f"✅今日 {today_md} 已经成功推送过，本次直接跳过执行")
        exit(0)

    if not WECOM_KEY:
        send_wechat_text("配置错误", "仓库Secret WECOM_WEBHOOK_KEY未填写")
        exit(1)

    today_qa_item = None
    for link in URL_LIST:
        item = get_today_qa(link, today_md)
        time.sleep(1)
        if item is not None:
            today_qa_item = item
            break

    if today_qa_item is None:
        send_wechat_text("【蚂蚁庄园任务告警】", f"页面未抓取到今日 {today_md} 的问答答案，请检查页面更新情况")
        exit(1)

    # 组装消息，只推送当天这一组
    msg_block = (
        f"📅 {today_qa_item['date']}\n"
        f"1. {today_qa_item['q1']}\n✅答案：{today_qa_item['ans1']}\n\n"
        f"2. {today_qa_item['q2']}\n✅答案：{today_qa_item['ans2']}\n"
        "——————————\n"
    )
    final_msg = msg_block
    send_wechat_text("【蚂蚁庄园 今日答案】", final_msg)

    # 标记今日已推送，后续再次运行直接跳过
    new_sent = set(sent_dates)
    new_sent.add(today_md)
    save_sent_dates(new_sent)

    print(f"✅今日 {today_md} 推送完成，已写入flag，下次触发自动跳过")
    exit(0)
