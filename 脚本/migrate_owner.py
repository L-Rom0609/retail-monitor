#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""仓库 owner 迁移工具（一次性）

把仓库里硬编码的旧 owner 串替换成新 owner。默认 dry-run，只报告不写入。

用法：
  python3 脚本/migrate_owner.py --new-owner NewOrg
  python3 脚本/migrate_owner.py --new-owner NewOrg --apply --transferred
  python3 脚本/migrate_owner.py --verify

重要：
  1. 必须在 GitHub 网页完成 Transfer repository 之后才允许 --apply
     （提前改会让线上四页指向还不存在的仓库路径，看板当场拉不到数据）。
  2. 按字节替换 ASCII 串、不解码文件，因此不会破坏 GB18030 编码的 .bat。
  3. 页面与生成源会被一并替换，天然满足「生成源双写」约定。
  4. 不碰 .git、数据底表、历史备份、二进制包，也不碰本机个人凭证文件
     配置与映射/sync_config.json（该文件需由执行者手工更新 remote_url 与 pat）。
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_OWNER = b"L" + b"-Rom0609"
OLD_PAGES = b"l" + b"-rom0609.github.io"
PERSONAL_CFG = os.path.join("配置与映射", "sync_config.json")

SKIP_DIRS = {
    ".git", ".workbuddy", "历史备份", "数据底表", "node_modules",
    "__pycache__", ".tmp_rebuild_input", ".tmp_patch", ".tmp_dbg",
    "看板发布", "自动同步",
}
SKIP_EXT = {
    ".bin", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp",
    ".xlsx", ".xls", ".zip", ".gz", ".pyc", ".pdf", ".ico",
    ".woff", ".woff2", ".ttf", ".mp4", ".DS_Store",
}
MAX_BYTES = 20 * 1024 * 1024


def iter_files():
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            p = os.path.join(root, fn)
            if os.path.abspath(p) == os.path.abspath(__file__):
                continue
            rel = os.path.relpath(p, HERE)
            if rel == PERSONAL_CFG:
                continue
            if os.path.splitext(fn)[1].lower() in SKIP_EXT:
                continue
            try:
                if os.path.getsize(p) > MAX_BYTES:
                    continue
            except OSError:
                continue
            yield p, rel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new-owner", help="新的 GitHub 组织名或账号名（ASCII）")
    ap.add_argument("--apply", action="store_true", help="实际写入；默认 dry-run")
    ap.add_argument("--transferred", action="store_true",
                    help="确认已在 GitHub 网页完成 Transfer")
    ap.add_argument("--verify", action="store_true", help="只检查旧串残留")
    a = ap.parse_args()

    if a.verify:
        left = []
        for p, rel in iter_files():
            try:
                d = open(p, "rb").read()
            except OSError:
                continue
            n = d.count(OLD_OWNER) + d.count(OLD_PAGES)
            if n:
                left.append((rel, n))
        if left:
            print("仍有旧 owner 残留：")
            for rel, n in left:
                print("  %-64s %d 处" % (rel, n))
            sys.exit(1)
        print("无旧 owner 残留。")
        return

    if not a.new_owner:
        ap.error("需要 --new-owner <新 owner 名>")
    new = a.new_owner.strip()
    if not new or not new.isascii() or not all(c.isalnum() or c in "-_" for c in new):
        ap.error("--new-owner 只能含 ASCII 字母、数字、连字符、下划线")
    if a.apply and not a.transferred:
        ap.error("必须先完成 GitHub Transfer，再显式加 --transferred 才允许 --apply")

    new_owner_b = new.encode("ascii")
    new_pages_b = (new.lower() + ".github.io").encode("ascii")

    total_files = total_hits = 0
    for p, rel in iter_files():
        try:
            d = open(p, "rb").read()
        except OSError:
            continue
        n1 = d.count(OLD_OWNER)
        n2 = d.count(OLD_PAGES)
        if not (n1 or n2):
            continue
        d2 = d.replace(OLD_PAGES, new_pages_b).replace(OLD_OWNER, new_owner_b)
        total_files += 1
        total_hits += n1 + n2
        print("  %-64s %2d 处" % (rel, n1 + n2))
        if a.apply:
            with open(p, "wb") as f:
                f.write(d2)

    print("\n共 %d 个文件 / %d 处；%s" % (
        total_files, total_hits,
        "已写入" if a.apply else "dry-run，未写入（确认 Transfer 后加 --apply --transferred）"))

    if a.apply:
        print("\n下一步（按顺序）：")
        print("  1) 手工更新 配置与映射/sync_config.json：remote_url 改成新仓库地址，pat 换成新 owner 名下的令牌")
        print("  2) bash 脚本/update.sh        # 产生新数据提交，并重新钉 CDN 版本到新 sha")
        print("  3) python3 脚本/migrate_owner.py --verify")
        print("  4) 按《离职交接-看板更新权移交.md》第 6 节完整验收")
        print("  5) 通知所有使用者：线上地址已变为 https://%s/retail-monitor/" % new_pages_b.decode())


if __name__ == "__main__":
    main()
