# -*- coding: utf-8 -*-
import os
import sys
import time
import requests
import re
import traceback
from bs4 import BeautifulSoup
from datetime import datetime

# 企业微信webhook key，从环境变量读取
WECOM_WEBHOOK_KEY = os.getenv("WECOM_WEBHOOK_KEY")

# 目标抓取页面地址
URL_LIST = [
    "https://app.ali213.net/gl/562127.html"
]

# 记录已推送日期的标记文件
FLAG_FILE = "flag.txt"


def send_wechat_text(title, content):
    """企业微信机器人发送文本消息"""
    webhook_url = f"https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key={WECOM_WEBHOOK_KEY}"
    payload = {
        "msgtype": "text",
        "text": {"content": f"{title}\n{content}"}
    }
    resp = requests.post(webhook_url, json=payload, timeout=10)
    print("推送返回：", resp.json())
    return resp.json()


def get_today_qa(url, target_md):
    """
    抓取页面，匹配当日【月.日】区块，提取2道问答
    target_md 示例 "12.07"，网页标记格式为【12.7】
    """
    target_nopad = re.sub(r"\.0", ".", target_md)
    print(f"待匹配页面标记：【{target_nopad}】")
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
            # 匹配开始标记 【12.7】
            if re.match(rf"【\s*{re.escape(target_nopad)}\s*】", line):
                in_block = True
                continue
            # 遇到下一个日期标记则结束读取
            if in_block and re.match(r"【\d+\.\d+】", line):
                break
            # 在区块内，识别带问号的问答行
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
    """读取flag.txt，返回已推送日期集合"""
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
    """写入flag.txt保存已推送日期集合"""
    try:
        with open(FLAG_FILE, "w", encoding="utf-8") as f:
            for item in s_set:
                f.write(f"{item}\n")
        print("flag.txt 本地写入完成")
    except Exception:
        traceback.print_exc()


def main():
    sent_dates = load_flag()
    today_full = datetime.now().strftime("%Y-%m-%d")
    today_md = datetime.now().strftime("%m.%d")

    print(f"脚本本地北京时间：{today_full}，月日部分：{today_md}")

    # 如果今日已经推送过，直接退出
    if today_full in sent_dates:
        print(f"✅今日 {today_full} 已经推送过，直接退出")
        sys.exit(0)

    # 校验webhook密钥环境变量
    if not WECOM_WEBHOOK_KEY:
        send_wechat_text("配置错误", "WECOM_WEBHOOK_KEY 环境变量未配置")
        sys.exit(1)

    today_qa = None
    for link in URL_LIST:
        today_qa = get_today_qa(link, today_md)
        if today_qa:
            break
        time.sleep(2)

    # 没有抓取到今日题目，静默退出等待下次cron重试
    if not today_qa:
        print("未抓取到今日题目，静默退出，等待下一轮cron重试")
        sys.exit(0)

    msg_content = (
        f"📅 {today_qa['date']}\n"
        f"1. {today_qa['q1']}\n✅ {today_qa['ans1']}\n\n"
        f"2. {today_qa['q2']}\n✅ {today_qa['ans2']}"
    )
    send_wechat_text("【蚂蚁庄园 今日答案tzrcb18】", msg_content)

    sent_dates.add(today_full)
    save_flag(sent_dates)
    print(f"✅推送完成，记录{today_full}已推送，今日后续任务将跳过")
    sys.exit(0)


if __name__ == "__main__":
    main()
