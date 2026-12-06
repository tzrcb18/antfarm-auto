# -*- coding: utf-8 -*-
import os
import sys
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
    url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={WECOM_KEY}"
    payload = {
        "msgtype": "text",
        "text": {
            "content": f"{title}\n{content}"
        }
    }
    resp = requests.post(url, json=payload, timeout=10)
    print("推送返回：", resp.json())
    return resp.json()


def get_today_qa(url, target_md):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"
        }
        r = requests.get(url, headers=headers, timeout=15)
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text("\n")

        pat = re.compile(r"【(\d+\.\d+)】")
        blocks = pat.split(text)
        for i in range(1, len(blocks), 2):
            date_str = blocks[i].strip()
            if date_str != target_md:
                continue
            qa_pat = re.compile(r"(.*？)\s*([^\n]+)")
            qa_list = qa_pat.findall(blocks[i + 1])
            qa_list = [(q.strip(), a.strip()) for q, a in qa_list if q and a]
            if len(qa_list) >= 2:
                return {
                    "date": date_str,
                    "q1": qa_list[0][0],
                    "ans1": qa_list[0][1],
                    "q2": qa_list[1][0],
                    "ans2": qa_list[1][1]
                }
        return None
    except Exception:
        traceback.print_exc()
        return None


def load_flag():
    s = set()
    if os.path.exists(FLAG_FILE):
        try:
            with open(FLAG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        s.add(line)
        except Exception:
            traceback.print_exc()
    return s


def save_flag(s_set):
    try:
        with open(FLAG_FILE, "w", encoding="utf-8") as f:
            for item in s_set:
                f.write(f"{item}\n")
        print("flag.txt 写入完成")
    except Exception:
        traceback.print_exc()
        print("警告：flag 写入失败，但消息已经推送成功")


def main():
    sent = load_flag()
    today = datetime.now().strftime("%m.%d")
    print(f"脚本运行当日月日：{today}")

    if today in sent:
        print(f"✅今日 {today} 已经推送过，直接退出")
        sys.exit(0)

    if not WECOM_KEY:
        send_wechat_text("配置错误", "WECOM_WEBHOOK_KEY 为空")
        sys.exit(1)

    qa = None
    for link in URL_LIST:
        qa = get_today_qa(link, today)
        if qa:
            break
        time.sleep(1)

    if not qa:
        send_wechat_text("【蚂蚁庄园任务告警】", f"未抓取到今日 {today} 的题目")
        sys.exit(1)

    msg = (
        f"📅 {qa['date']}\n"
        f"1. {qa['q1']}\n✅ {qa['ans1']}\n\n"
        f"2. {qa['q2']}\n✅ {qa['ans2']}"
    )
    send_wechat_text("【蚂蚁庄园 今日答案】", msg)

    # 推送成功优先保证返回成功，flag 保存失败只是警告
    sent.add(today)
    save_flag(sent)
    print("✅业务完成，脚本正常退出")
    sys.exit(0)


if __name__ == "__main__":
    main()
