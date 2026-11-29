"""posts.json の未投稿から1本取り、3つつなげて投稿する。"""
import glob
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

from threads_api import publish_text

POSTS = "posts.json"
EXTRA_PATTERN = "posts_extra*.json"
JST = timezone(timedelta(hours=9))


def load():
    with open(POSTS, encoding="utf-8") as f:
        return json.load(f)


def save(posts):
    with open(POSTS, "w", encoding="utf-8") as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)


def merge_extra(posts):
    """posts_extra*.json（名前が posts_extra で始まるファイル）の新しい投稿を、posts.json の末尾に足す。
    すでに登録されている番号は足さないので、同じファイルが残っていても二重投稿にならない。"""
    known = {p["no"] for p in posts}
    added = []
    for path in sorted(glob.glob(EXTRA_PATTERN)):
        with open(path, encoding="utf-8") as f:
            for entry in json.load(f):
                if entry["no"] not in known:
                    added.append(entry)
                    known.add(entry["no"])
    if added:
        posts.extend(added)
        save(posts)
        print(f"追加の投稿を {len(added)}本 取り込みました。")


def write_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def main():
    posts = load()
    merge_extra(posts)
    pending = [p for p in posts if not p["posted"]]
    if not pending:
        print("未投稿がありません。posts.json に追加してください。")
        write_output("remaining", 0)
        return

    target = pending[0]
    dry = os.environ.get("DRY_RUN") == "1"
    print(f"投稿します: #{target['no']} ({target['type']})")

    # 途中で止まった場合は、続きの部分から再開する（二重投稿を防ぐ）
    for index in range(len(target["thread_ids"]), len(target["parts"])):
        text = target["parts"][index]
        parent = target["thread_ids"][-1] if target["thread_ids"] else None
        if dry:
            print(f"[DRY_RUN] part{index + 1}: {text}")
            continue
        new_id = publish_text(text, reply_to_id=parent)
        target["thread_ids"].append(new_id)
        save(posts)  # 1つ投稿するたびに記録
        print(f"  part{index + 1} 投稿済み: {new_id}")
        time.sleep(3)

    if not dry:
        target["posted"] = True
        target["posted_at"] = datetime.now(JST).isoformat(timespec="seconds")
        save(posts)

    remaining = len([p for p in posts if not p["posted"]])
    print(f"残り: {remaining}本")
    write_output("remaining", remaining)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"失敗: {e}", file=sys.stderr)
        sys.exit(1)
