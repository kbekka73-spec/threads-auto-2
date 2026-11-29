"""Threads API の小さな道具箱（Python標準ライブラリだけで動く）"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://graph.threads.net/v1.0"


def _request(method, path, params):
    params = dict(params)
    params["access_token"] = os.environ["THREADS_ACCESS_TOKEN"]
    if method == "GET":
        url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
        data = None
    else:
        url = f"{BASE}/{path}"
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as e:
        # URLにトークンが入っているので、URLはログに出さない
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"Threads API error {e.code} on {method} {path}: {body}") from None


def api_get(path, params=None):
    return _request("GET", path, params or {})


def api_post(path, params=None):
    return _request("POST", path, params or {})


def my_profile():
    return api_get("me", {"fields": "id,username"})


def _wait_ready(container_id, max_wait=60):
    """投稿の下準備が終わるまで待つ（公式は約30秒の待ちを推奨）"""
    time.sleep(3)
    waited = 3
    while waited < max_wait:
        status = api_get(container_id, {"fields": "status,error_message"})
        state = status.get("status")
        if state == "FINISHED":
            return
        if state in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container_id} failed: {status}")
        time.sleep(5)
        waited += 5
    time.sleep(10)  # 状態が取れなかったときの保険


def publish_text(text, reply_to_id=None):
    """テキストを1つ投稿して、公開された投稿のIDを返す。reply_to_idがあれば返信になる。"""
    user_id = os.environ["THREADS_USER_ID"]
    params = {"media_type": "TEXT", "text": text}
    if reply_to_id:
        params["reply_to_id"] = reply_to_id
    container = api_post(f"{user_id}/threads", params)["id"]
    _wait_ready(container)
    return api_post(f"{user_id}/threads_publish", {"creation_id": container})["id"]
