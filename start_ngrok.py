# start_ngrok.py - 启动 ngrok 隧道，暴露 8501 端口
# 使用方式：
#   1. 从 https://ngrok.com/download 下载 Windows 版 ngrok
#   2. 解压得到 ngrok.exe，放到本项目根目录 (d:\MyAI_SW\)
#   3. 运行: python start_ngrok.py
import subprocess
import sys
import os
import time
import re
from pathlib import Path

# ngrok.exe 所在路径（优先用项目根目录的，其次用 PATH 里的）
NGROK_EXE = str(Path(__file__).parent / "ngrok.exe")


def find_ngrok() -> str:
    """查找 ngrok 可执行文件"""
    if os.path.exists(NGROK_EXE):
        return NGROK_EXE
    # 尝试 PATH 里找
    result = subprocess.run(
        ["where", "ngrok"], capture_output=True, text=True, shell=True
    )
    if result.returncode == 0 and result.stdout.strip():
        return result.stdout.strip().splitlines()[0]
    return None


def check_auth_token(ngrok_path: str) -> bool:
    """检查是否已配置 authtoken"""
    result = subprocess.run(
        [ngrok_path, "config", "check"],
        capture_output=True, text=True
    )
    # 如果配置文件存在且含 token，返回 True
    return "Authtoken" in result.stdout or result.returncode == 0


def start_tunnel(ngrok_path: str) -> str:
    """启动 ngrok 隧道，返回公网 URL"""
    # 通过 ngrok 的 API 获取公网 URL
    import urllib.request
    import json

    # 启动 ngrok 进程（后台运行）
    proc = subprocess.Popen(
        [ngrok_path, "http", "8501", "--log=stdout"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )

    # 等待 ngrok 启动（最多等 10 秒）
    print("正在启动 ngrok 隧道...")
    for _ in range(20):
        time.sleep(0.5)
        try:
            with urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels") as resp:
                data = json.loads(resp.read().decode())
                tunnels = data.get("tunnels", [])
                if tunnels:
                    public_url = tunnels[0]["public_url"]
                    return public_url
        except Exception:
            continue
    return None


def main():
    # 1. 查找 ngrok
    ngrok_path = find_ngrok()
    if not ngrok_path:
        print("=" * 60)
        print("❌ 未找到 ngrok.exe")
        print("=" * 60)
        print("\n请按以下步骤操作：")
        print("1. 打开 https://ngrok.com/download")
        print("2. 下载 Windows 版 ngrok (zip 文件)")
        print("3. 解压得到 ngrok.exe")
        print(f"4. 把 ngrok.exe 放到: {Path(__file__).parent}")
        print("5. 重新运行: python start_ngrok.py")
        return

    print(f"✅ 找到 ngrok: {ngrok_path}")

    # 2. 检查 authtoken
    print("\n请确保已完成以下步骤：")
    print("  1. 注册 ngrok 账号: https://dashboard.ngrok.com/signup")
    print("  2. 获取 authtoken: https://dashboard.ngrok.com/get-started/your-authtoken")
    print("  3. 配置 token (在命令行执行):")
    print(f'     {ngrok_path} config add-authtoken 你的token')
    print()

    # 3. 启动隧道
    public_url = start_tunnel(ngrok_path)
    if public_url:
        print("\n" + "=" * 60)
        print("✅ 公网访问链接已生成！")
        print("=" * 60)
        print(f"\n🌐 公网地址: {public_url}")
        print(f"\n把这个链接发给别人即可访问你的网站")
        print(f"\n管理面板: http://127.0.0.1:4040")
        print(f"\n按 Ctrl+C 退出\n")
        # 保持运行
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n正在关闭 ngrok...")
            subprocess.run(["taskkill", "/F", "/IM", "ngrok.exe"],
                         capture_output=True, shell=True)
    else:
        print("❌ 启动失败，请检查 authtoken 是否已配置")


if __name__ == "__main__":
    main()
