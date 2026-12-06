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
        "text": {"content": f"{title}\n{content}"}
    }
    resp = requests.post(url, json=payload, timeout=10)
    print("推送返回：", resp.json())
    return resp.json()


def get_today_qa(url, target_md):
    # 12.06 → 12.6
    target_nopad = re.sub(r"\.0", ".", target_md)
    print(f"目标日期原始：{target_md}，待匹配：{target_nopad}")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        r = requests.get(url, headers=headers, timeout=15)
        print(f"http status: {r.status_code}")
        # 打印部分源码，看有没有目标标记
        print("===== page snippet =====")
        print(r.text[:3000])
        print("========================")

        r.encoding = "utf-8"
        soup = BeautifulSoup(r.text, "html.parser")
        raw_text = soup.get_text()
        # 清除所有空白字符，降低换行、空格干扰
        flat_text = re.sub(r"\s+", "", raw_text)

        # 宽松匹配：【任意空白+12.6+任意空白】
        pat = re.compile(rf"【\s*{re.escape(target_nopad)}\s*】(.*?)(【\d+\.\d+】|$)", re.S)
        m = pat.search(flat_text)
        if not m:
            print(f"宽松匹配也没有找到【{target_nopad}】")
            return None

        block = m.group(1)
        qa_pat = re.compile(r"(.*？)(.*?)")
        qa_list = qa_pat.findall(block)
        qa_list = [(q.strip(), a.strip()) for q, a in qa_list if q and a]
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
        sys.exit(0)

    msg = (
        f"📅 {qa['date']}\n"
        f"1. {qa['q1']}\n✅ {qa['ans1']}\n\n"
        f"2. {qa['q2']}\n✅ {qa['ans2']}"
    )
    send_wechat_text("【蚂蚁庄园 今日答案】", msg)
    sent.add(today)
    save_flag(sent)
    print("✅业务完成")
    sys.exit(0)


if __name__ == "__main__":
    main()
