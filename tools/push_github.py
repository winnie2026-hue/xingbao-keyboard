"""一键把 D:\\Rime 的当前源码同步到 GitHub 仓库并推送。

用法：
    python tools/push_github.py                 # 同步 + 提交 + 推送
    python tools/push_github.py -m "说明"       # 指定这次提交的说明
    python tools/push_github.py --dry-run       # 只看会做什么，不落地

凭据两种方式，按顺序尝试：
    1. tools/.github_token 里放一个 Personal Access Token（该文件已在 .gitignore 排除，
       不会进仓库）。脚本用它拼临时 URL 推送，不修改 git remote。
    2. 没有 token 就走 Windows 凭据管理器——只要 GitHub Desktop 登录过就能直接用。

网络：自动读取本机系统代理（注册表 Internet Settings）并传给 git；
直连不行时这是必须的，否则会报 Could not resolve host: github.com。
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPO = Path.home() / "Documents" / "GitHub" / "xmjd6-personal"
TOKEN_FILE = ROOT / "tools" / ".github_token"

GIT_CANDIDATES = (
    r"C:\Program Files\Git\cmd\git.exe",
    r"C:\Program Files (x86)\Git\cmd\git.exe",
)


def find_git():
    for path in GIT_CANDIDATES:
        if Path(path).is_file():
            return path
    return "git"  # 交给 PATH


def find_repo():
    from_env = os.environ.get("XINGBAO_REPO", "").strip()
    if from_env and Path(from_env).is_dir():
        return Path(from_env)
    if DEFAULT_REPO.is_dir():
        return DEFAULT_REPO
    raise SystemExit("找不到仓库工作副本。设置环境变量 XINGBAO_REPO 指向它，或克隆到 %s" % DEFAULT_REPO)


def detect_proxy():
    """读本机系统代理；返回 http://host:port 或 None。"""
    try:
        import winreg
    except ImportError:
        return None
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        )
    except OSError:
        return None
    with key:
        try:
            enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
            server, _ = winreg.QueryValueEx(key, "ProxyServer")
        except OSError:
            return None
    if not enabled or not server:
        return None
    server = str(server).strip()
    if "=" in server:  # 形如 http=127.0.0.1:12000;https=127.0.0.1:12000
        pairs = dict(item.split("=", 1) for item in server.split(";") if "=" in item)
        server = pairs.get("https") or pairs.get("http") or ""
    if not server:
        return None
    return server if "://" in server else "http://" + server


def read_token():
    if not TOKEN_FILE.is_file():
        return ""
    text = TOKEN_FILE.read_text(encoding="utf-8", errors="replace").strip()
    # 允许文件里带 github_pat_xxx 或直接一行 token
    match = re.search(r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})", text)
    return match.group(1) if match else text.splitlines()[0].strip() if text else ""


def run(cmd, cwd=None, check=True):
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise SystemExit(
            "命令失败：%s\n%s\n%s"
            % (" ".join(str(c) for c in cmd), result.stdout.strip(), result.stderr.strip())
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-m", "--message", default="", help="提交说明")
    parser.add_argument("--dry-run", action="store_true", help="只显示动作，不提交不推送")
    args = parser.parse_args()

    git = find_git()
    repo = find_repo()
    proxy = detect_proxy()
    token = read_token()

    print("项目目录：%s" % ROOT)
    print("仓库副本：%s" % repo)
    print("系统代理：%s" % (proxy or "未启用"))
    print("推送凭据：%s" % ("Token（tools/.github_token）" if token else "Windows 凭据管理器"))

    # 用户的所有设备使用远端 main 唯一版本。先验证远端头是本地 HEAD 的祖先，
    # 再对齐源码；若其他设备先提交，停止而不是让旧源码覆盖最新词库。
    base = [git, "-C", str(repo)]
    if proxy:
        base += ["-c", "http.proxy=%s" % proxy, "-c", "https.proxy=%s" % proxy]
    target = "https://%s@github.com/winnie2026-hue/xingbao-keyboard.git" % token if token else "origin"
    remote_head = None
    if not args.dry_run:
        result = run(base + ["ls-remote", target, "refs/heads/main"], check=False)
        if result.returncode or not result.stdout.strip():
            raise SystemExit("无法核对最新远端 main，已停止同步；请恢复连接。")
        remote_head = result.stdout.split()[0]
        if not re.fullmatch(r"[0-9a-f]{40}", remote_head):
            raise SystemExit("远端 main 提交无法识别，已停止。")
        if run(base + ["merge-base", "--is-ancestor", remote_head, "HEAD"], check=False).returncode:
            raise SystemExit("远端 main 已更新或本机历史不完整；请先安全合并最新提交，核对本机加词，再推送。")
        checker = repo / "tools" / "check_candidate_rules.py"
        if not checker.is_file():
            raise SystemExit("本机仓库缺少统一候选预检工具；请先同步 GitHub 最新版本。")

    # 1. 源码对齐工作副本
    sync = ROOT / "tools" / "sync_repo.py"
    if sync.is_file():
        print("\n[1/3] 同步源码到工作副本…")
        if args.dry_run:
            print("  （演练：会执行 %s %s）" % (sync.name, repo))
        else:
            run([sys.executable, str(sync), str(repo)])
            print("  完成")
    else:
        print("\n[1/3] 没找到 tools/sync_repo.py，跳过同步")

    # 不论词从哪个设备添加，都在实际待提交的仓库工作树中检查。
    if not args.dry_run:
        run([sys.executable, str(repo / "tools" / "import_country_flag_emoji.py"), "--check"], cwd=repo)
        print("\n[预检] 比较最新 main，检查新增词组候选规则…")
        for baseline in (remote_head, "9e9dce67c9c14d0a6b493760e1e41c29b1304380"):
            result = run([sys.executable, str(checker), "--root", str(repo),
                          "--git", git, "--base", baseline], check=False)
            print(result.stdout.strip())
            if result.returncode:
                print(result.stderr.strip())
                raise SystemExit("新增候选预检未通过：未提交、未推送；请按规则审核。")

    # 2. 提交
    print("\n[2/3] 提交改动…")
    if not args.dry_run:
        run([git, "-C", str(repo), "add", "-A"])
    status = run([git, "-C", str(repo), "status", "--porcelain"])
    changed = [line for line in status.stdout.splitlines() if line.strip()]
    if not changed:
        print("  没有改动")
    else:
        print("  改动 %d 项" % len(changed))
        for line in changed[:12]:
            print("    " + line)
        if len(changed) > 12:
            print("    … 另有 %d 项" % (len(changed) - 12))
        message = args.message.strip() or "更新源码 %s" % __import__("time").strftime("%Y-%m-%d %H:%M")
        if args.dry_run:
            print("  （演练：会提交，说明「%s」）" % message)
        else:
            msg_file = repo / ".git" / "XINGBAO_COMMIT_MSG"
            msg_file.write_text(message, encoding="utf-8")
            run([git, "-C", str(repo), "-c", "i18n.commitEncoding=utf-8",
                 "commit", "-F", str(msg_file)])
            msg_file.unlink(missing_ok=True)
            print("  已提交：%s" % message)

    # 3. 推送
    print("\n[3/3] 推送…")
    base = [git, "-C", str(repo)]
    if proxy:
        base += ["-c", "http.proxy=%s" % proxy, "-c", "https.proxy=%s" % proxy]
    ahead = run([git, "-C", str(repo), "rev-list", "--count", "origin/main..HEAD"]).stdout.strip()
    if ahead == "0":
        print("  远端已经是最新，无需推送")
        return 0
    if args.dry_run:
        print("  （演练：会推送 %s 个提交）" % ahead)
        return 0

    if token:
        url = "https://%s@github.com/winnie2026-hue/xingbao-keyboard.git" % token
        target = url
    else:
        target = "origin"
    result = run(base + ["push", target, "main"], check=False)
    if result.returncode != 0:
        err = (result.stderr or "") + (result.stdout or "")
        print("  推送失败：")
        for line in err.strip().splitlines()[:8]:
            print("    " + line)
        if "Could not resolve host" in err:
            print("\n  原因：没走代理。检查系统代理是否开着，或手动指定 http.proxy。")
        elif "could not read Username" in err or "credential" in err.lower() or "quit" in err:
            print("\n  原因：凭据失效。打开 GitHub Desktop 点一次 Push origin，"
                  "它会把凭据写回系统；或在 tools/.github_token 写一个 token。")
        elif "non-fast-forward" in err or "rejected" in err:
            print("\n  原因：远端有别的设备推的新提交，先执行：")
            print("    git -C \"%s\" pull --rebase origin main" % repo)
        return 1

    head = run([git, "-C", str(repo), "rev-parse", "--short", "HEAD"]).stdout.strip()
    print("  完成，远端 main 现在是 %s" % head)
    return 0


if __name__ == "__main__":
    sys.exit(main())
