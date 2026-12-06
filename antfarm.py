# -*- coding: utf-8 -*-
import os
import sys
import time
import requests
import re
import traceback
from bs4 import BeautifulSoup
from datetime import datetime

WECOM_WEBHOOK_KEY = os.getenv("WECOM_WEBHOOK_KEY")
URL_LIST = [
    "https://app.ali213.net/gl/562127.html"
]
FLAG_FILE = "flag.txt"


def send_wechat_text(title, content):
    webhook_url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={WECOM_WEBHOOK_KEY}"
    payload = {
        "msgtype": "text",
        "text": {"content": f"{title}\n{content}"}
    }
    resp = requests.post(webhook_url, json=payload, timeout=10)
    print("推送返回：", resp.json())
    return resp.json()


def get_today_qa(url, target_md):
    # 处理日期 12.06 → 12.6，适配页面【12.6】格式
    target_nopad = re.sub(r"\.0", ".", target_md)
    print(f"目标日期原始：{target_md}，待匹配页面标记：【{target_nopad}】")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        r = requests.get(url, headers=headers, timeout=15)
        print(f"HTTP状态码: {r.status_code}")
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        lines = soup.get_text().splitlines()

        in_block = False
        qa_list = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            # 命中当日日期标记，开始收集问答
            if re.match(rf"【\s*{re.escape(target_nopad)}\s*】", line):
                in_block = True
                continue
            # 遇到下一个日期块，停止收集
            if in_block and re.match(r"【\d+\.\d+】", line):
                break
            # 在块内，以中文问号分割问题和答案
            if in_block and "？" in line:
                q_part, a_part = line.split("？", 1)
                question = q_part.strip() + "？"
                answer = a_part.strip()
                qa_list.append((question, answer))

        print(f"当前块收集问答：{qa_list}")
        if len(qa_list) >= 2:
            return {
                "date": target_nopad,
                "q1": qa_list[0][0],
                "ans1": qa_list[0][1],
                "q2": qa_list[1][0],
                "ans2": qa_list[1][1]
            }
        else:
            print(f"找到日期块，但问答不足两条：{qa_list}")
            return None

    except Exception:
        traceback.print_exc()
        return None


def load_flag():
    sent = set()
    if os.path.exists(FLAG_FILE):
        try:
            with open(FLAG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if s:
                        sent.add(s)
        except Exception:
            traceback.print_exc()
    return sent


def save_flag(s_set):
    try:
        with open(FLAG_FILE, "w", encoding="utf-8") as f:
            for item in s_set:
                f.write(f"{item}\n")
        print("flag.txt 本地写入完成")
    except Exception:
        traceback.print_exc()


def main():
    sent_dates = load_flag()
    today_md = datetime.now().strftime("%m.%d")
    print(f"脚本运行北京时间月日：{today_md}")

    # 今日已推送，直接跳过
    if today_md in sent_dates:
        print(f"✅今日 {today_md} 已经推送过，直接退出")
        sys.exit(0)

    if not WECOM_WEBHOOK_KEY:
        send_wechat_text("配置错误", "WECOM_WEBHOOK_KEY 环境变量未配置")
        sys.exit(1)

    today_qa = None
    for link in URL_LIST:
        today_qa = get_today_qa(link, today_md)
        if today_qa:
            break
        time.sleep(2)

    if not today_qa:
        print("未抓取到今日题目，静默退出，等待下一轮cron重试")
        sys.exit(0)

    msg_content = (
        f"📅 {today_qa['date']}\n"
        f"1. {today_qa['q1']}\n✅ {today_qa['ans1']}\n\n"
        f"2. {today_qa['q2']}\n✅ {today_qa['ans2']}"
    )
    send_wechat_text("【蚂蚁庄园 今日答案】", msg_content)

    sent_dates.add(today_md)
    save_flag(sent_dates)
    print("✅推送完成，flag已保存，今日后续任务将跳过")
    sys.exit(0)


if __name__ == "__main__":
    main()
