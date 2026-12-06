# -*- coding: utf-8 -*-
import os
import time
import requests
import re
import traceback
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
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "Chrome/120.0.0.0 Safari/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=15)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
        pure_text = soup.get_text(separator="\n")

        block_pattern = re.compile(r"【(\d+\.\d+)】")
        blocks = block_pattern.split(pure_text)

        for i in range(1, len(blocks), 2):
            date_str = blocks[i].strip()
            block_content = blocks[i + 1].strip()
            if date_str != target_md:
                continue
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
        return None
    except Exception as e:
        print(f"访问/解析异常: {str(e)}")
        traceback.print_exc()
        return None


def load_sent_dates():
    sent = set()
    if os.path.exists(FLAG_FILE):
        try:
            with open(FLAG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if s:
                        sent.add(s)
        except Exception as e:
            print(f"读取flag异常：{e}")
            traceback.print_exc()
    return sent


def save_sent_dates(sent_set):
    try:
        with open(FLAG_FILE, "w", encoding="utf-8") as f:
            for d in sent_set:
                f.write(d + "\n")
        print("flag写入成功")
    except Exception as e:
        print(f"写入flag异常：{e}")
        traceback.print_exc()


if __name__ == "__main__":
    try:
        sent_dates = load_sent_dates()
        today_md = datetime.now().strftime("%m.%d")
        print(f"脚本运行当日月日：{today_md}")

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

        msg_block = (
            f"📅 {today_qa_item['date']}\n"
            f"1. {today_qa_item['q1']}\n✅答案：{today_qa_item['ans1']}\n\n"
            f"2. {today_qa_item['q2']}\n✅答案：{today_qa_item['ans2']}\n"
            "——————————\n"
        )
        final_msg = msg_block
        send_wechat_text("【蚂蚁庄园 今日答案】", final_msg)

        # 推送成功优先保证业务成功，写flag出错不影响退出码
        new_sent = set(sent_dates)
        new_sent.add(today_md)
        save_sent_dates(new_sent)

        print(f"✅今日 {today_md} 推送完成")
        exit(0)
    except Exception as e:
        print(f"脚本顶层异常：{e}")
        traceback.print_exc()
        # 如果消息已经发出去了，就算后续异常，也返回0；如果还没发，才返回1
        exit(1)
