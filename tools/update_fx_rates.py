"""抓取最新汇率，写成输入法离线读取的 fx_rates.tsv。

用法：
  python tools/update_fx_rates.py                  # 写项目根目录的 fx_rates.tsv
  python tools/update_fx_rates.py --proxy http://127.0.0.1:7891
  python tools/update_fx_rates.py --check          # 只打印，不写文件

数据源（按顺序尝试，都免费、不需要密钥）：
  1. cdn.jsdelivr.net 的 fawazahmed0/currency-api（覆盖最全，含 TWD／THB／MYR）
  2. api.frankfurter.app（欧洲央行口径，币种较少，作备用）

接口给的是「1 人民币合多少外币」，这里取倒数写成「1 单位外币合多少人民币」。
输入法本身不联网；fx_rates.tsv 改完立即生效，不需要重新部署。
"""

from pathlib import Path
import argparse
import datetime
import json
import os
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "fx_rates.tsv"

NAMES = {
    "CNY": "人民币", "USD": "美元", "EUR": "欧元", "JPY": "日元", "GBP": "英镑",
    "HKD": "港币", "AUD": "澳元", "CAD": "加元", "SGD": "新元", "KRW": "韩元",
    "THB": "泰铢", "TWD": "新台币", "MYR": "马币",
}
ORDER = list(NAMES)

HEADER = (
    "# 汇率数据：代码<TAB>中文名<TAB>1 单位合多少人民币<TAB>更新日期\n"
    "# 由 tools/update_fx_rates.py 生成；输入法离线读取，改完立即生效，不需要重新部署。\n"
)

SOURCES = [
    ("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/cny.json", "jsdelivr"),
    ("https://api.frankfurter.app/latest?from=CNY", "frankfurter"),
]


def _get(url, proxy, timeout=25):
    """先走 urllib；代理或 TLS 不配合时退回系统 curl。"""
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(url, headers={"User-Agent": "xingbao-fx/1.0"})
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.read()
    except Exception as first:
        command = ["curl.exe", "-sS", "-L", "--max-time", str(timeout)]
        if proxy:
            command += ["-x", proxy]
        command.append(url)
        try:
            result = subprocess.run(command, capture_output=True, timeout=timeout + 10)
            if result.returncode == 0 and result.stdout:
                return result.stdout
        except Exception:
            pass
        raise RuntimeError(f"取汇率失败：{first}") from first


def _parse(kind, payload):
    data = json.loads(payload.decode("utf-8"))
    if kind == "jsdelivr":
        per_cny = {code.upper(): value for code, value in data["cny"].items()}
        day = data.get("date") or datetime.date.today().isoformat()
    else:
        per_cny = {code.upper(): value for code, value in data["rates"].items()}
        day = data.get("date") or datetime.date.today().isoformat()
    return per_cny, day


def fetch(proxy=None):
    problems = []
    for url, kind in SOURCES:
        try:
            return _parse(kind, _get(url, proxy))
        except Exception as error:  # 换下一个源
            problems.append(f"{kind}: {error}")
    raise RuntimeError("所有汇率源都失败：" + "；".join(problems))


def build(per_cny, day):
    lines = [HEADER]
    for code in ORDER:
        if code == "CNY":
            lines.append(f"CNY\t{NAMES[code]}\t1\t{day}\n")
            continue
        value = per_cny.get(code)
        if not value:
            continue
        lines.append(f"{code}\t{NAMES[code]}\t{1 / value:.6f}\t{day}\n")
    return "".join(lines), day


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proxy", default=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"))
    parser.add_argument("--check", action="store_true", help="只打印，不写文件")
    args = parser.parse_args()

    per_cny, day = fetch(args.proxy)
    text, day = build(per_cny, day)
    print(text)
    if args.check:
        print(f"CHECK ONLY：数据日期 {day}，未写文件")
        return
    TARGET.write_text(text, encoding="utf-8")
    print(f"WROTE {TARGET.name}（{day}）")


if __name__ == "__main__":
    main()
