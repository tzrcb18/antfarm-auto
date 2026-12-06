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
# 换成你这个游侠网目标地址
URL_LIST = [
    "https://xxx.xxx"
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
    """
    target_md 示例：12.06
    页面标记：【12.6】，所以统一处理：去掉日期里前导0，兼容两种写法
    """
    # 12.06 → 12.6
    target_md_nopad = re.sub(r"\.0", ".", target_md)
    print(f"目标匹配日期：原始={target_md}，无0版本={target_md_nopad}")

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0"
        }
        r = requests.get(url, headers=headers, timeout=15)
        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        text = soup.get_text("\n")

        # 匹配 【12.6】 块
        pat_block = re.compile(rf"【{re.escape(target_md_nopad)}】(.*?)(【\d+\.\d+】|$)", re.S)
        m = pat_block.search(text)
        if not m:
            print("页面没有找到当天日期块")
            return None
        block_text = m.group(1)

        # 提取两行问答：问题？答案
        qa_pat = re.compile(r"(.*？)\s*([^\n]+)")
        qa_list = qa_pat.findall(block_text)
        qa_list = [(q.strip(), a.strip()) for q, a in qa_list if q and a]
        if len(qa_list) >= 2:
            return {
                "date": target_md_nopad,
                "q1": qa_list[0][0],
                "ans1": qa_list[0][1],
                "q2": qa_list[1][0],
                "ans2": qa_list[1][1]
            }
        else:
            print(f"找到日期块，但问答数量不足，抓到：{qa_list}")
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
        print("flag.txt 写入本地完成")
    except Exception:
        traceback.print_exc()
        print("警告：本地flag写入失败")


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
        time.sleep(2)

    if not qa:
        print("未抓取到今日题目")
        # 这里如果你不想页面没更新就告警刷屏，可以改成 exit 0，静默跳过
        sys.exit(0)

    msg = (
        f"📅 {qa['date']}\n"
        f"1. {qa['q1']}\n✅ {qa['ans1']}\n\n"
        f"2. {qa['q2']}\n✅ {qa['ans2']}"
    )
    send_wechat_text("【蚂蚁庄园 今日答案】", msg)

    sent.add(today)
    save_flag(sent)
    print("✅业务完成，脚本正常退出")
    sys.exit(0)


if __name__ == "__main__":
    main()
