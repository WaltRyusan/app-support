#!/usr/bin/env python3
"""App Store（日本）の類似アプリを探し、レビューを集める。

使い方:
  python3 app_reviews.py search "引越し やること" [件数]
      → 検索結果の App ID・名前・評価数・平均・販売元を出す
  python3 app_reviews.py fetch <出力フォルダ> <App ID> [<App ID> ...]
      → アプリごとに <出力フォルダ>/<App ID>.json へレビューを保存し、星の分布を出す

・レビューは Apple の公開フィード（customerreviews）から、新しい順に最大500件（50件×10ページ）。
  本文を書いた人のレビューだけが入る。評価数（星だけの人を含む）より少ないのは正常
・国は日本（jp）固定。ほかの国を見るときは COUNTRY を変える
"""
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request

COUNTRY = "jp"


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    # 指定しても gzip で返ることがある（ページの終わりの空の応答で起きた）
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return json.loads(data.decode("utf-8"))


def search(term, limit=15):
    q = urllib.parse.urlencode({"term": term, "country": COUNTRY, "entity": "software", "limit": limit})
    for r in get_json(f"https://itunes.apple.com/search?{q}")["results"]:
        avg = r.get("averageUserRating")
        print(f"{r['trackId']}\t{r.get('userRatingCount', 0):>7}件\t"
              f"{avg:.1f}\t{r['trackName']}\t{r.get('sellerName', '')}" if avg is not None else
              f"{r['trackId']}\t      0件\t -\t{r['trackName']}\t{r.get('sellerName', '')}")


def fetch(out_dir, app_ids):
    os.makedirs(out_dir, exist_ok=True)
    for app_id in app_ids:
        reviews = []
        for page in range(1, 11):
            url = f"https://itunes.apple.com/{COUNTRY}/rss/customerreviews/page={page}/id={app_id}/sortby=mostrecent/json"
            try:
                entries = get_json(url)["feed"].get("entry", [])
            except Exception as e:  # 途中のページで切れても、それまでの分は残す
                print(f"  {app_id} page {page}: 取得できず（{e}）")
                break
            if isinstance(entries, dict):
                entries = [entries]
            # 先頭にアプリ自体の情報が入ることがあるので、星のあるものだけ取る
            got = [e for e in entries if "im:rating" in e]
            if not got:
                break
            for e in got:
                reviews.append({
                    "date": e["updated"]["label"][:10],
                    "rating": int(e["im:rating"]["label"]),
                    "version": e.get("im:version", {}).get("label", ""),
                    "title": e["title"]["label"],
                    "content": e["content"]["label"],
                })
            time.sleep(0.5)
        with open(os.path.join(out_dir, f"{app_id}.json"), "w", encoding="utf-8") as f:
            json.dump(reviews, f, ensure_ascii=False, indent=1)
        dist = {s: sum(1 for r in reviews if r["rating"] == s) for s in range(5, 0, -1)}
        span = f"{reviews[-1]['date']}〜{reviews[0]['date']}" if reviews else "-"
        print(f"{app_id}\t{len(reviews)}件\t{span}\t" + " ".join(f"★{s}:{n}" for s, n in dist.items()))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        search(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 15)
    elif len(sys.argv) >= 4 and sys.argv[1] == "fetch":
        fetch(sys.argv[2], sys.argv[3:])
    else:
        print(__doc__)
        sys.exit(1)
