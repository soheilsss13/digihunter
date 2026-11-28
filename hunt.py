#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shakar-e Ganj (Digikala treasure hunt) gallery scanner.
Stdlib only — no pip install needed. Works on macOS/Linux with python3.

WHAT IT DOES
  1. Enumerates ALL products in the 8 hunt categories (via api.digikala.com).
  2. Pulls EVERY gallery image URL of every product.
  3. Writes report.html  -> open it in your browser:
        - dark grid of every gallery image
        - a small JS pass flags "red text on black background" images
          (the treasure-code style) with a red border and floats them up
  4. Writes urls.txt     -> all image URLs (one per line) for backup use.

USAGE
  python3 hunt.py                 # scan everything
  python3 hunt.py 11112 11586     # scan only some category ids
  open report.html                # macOS  |  xdg-open report.html  # Linux
"""

import html
import json
import os
import re
import sys
import time
import urllib.request

# ---- the 8 hunt categories (from the official round link) -----------------
# 9463  sweatshirts/hoodies   10942 body splash      5604  av accessories
# 11225 melted gold           2402  air purifiers    10476 soundbars
# 11112 full gold coin        11586 quarter gold coin
ALL_CATS = [9463, 10942, 5604, 11225, 2402, 10476, 11112, 11586]

UA = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
    "Referer": "https://www.digikala.com/",
}

IMG_RE = re.compile(r"https://dkstatics-public\.digikala\.com/digikala-products/[^\"'\\ <>\)]+")
DKP_RE = re.compile(r"dkp-(\d{5,10})")


def get_bytes(url, tries=3, timeout=30):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                print("   ! failed:", url[:110], "->", e)
                return None
            time.sleep(1.2 + i)


def get_json(url):
    b = get_bytes(url)
    if not b:
        return None
    try:
        return json.loads(b.decode("utf-8", "ignore"))
    except Exception:
        return None


def normalize(u):
    """Small-but-legible variant; keeps text readable for the code hunt."""
    u = u.split("?")[0]
    return u + "?x-oss-process=image/resize,m_lfit,h_800,w_800/quality,q_90"


def product_ids(cat):
    """All product ids in one category, via the search API (paginated)."""
    ids, page = [], 1
    while page <= 120:  # 120 pages x 24 = ~2900 products max per category
        j = get_json(f"https://api.digikala.com/v1/search/?categories[0]={cat}&page={page}")
        items = []
        if isinstance(j, dict):
            data = j.get("data") or {}
            items = data.get("products") or data.get("items") or []
        if not items:
            # fallback: scrape the SSR search page for dkp ids
            b = get_bytes(f"https://www.digikala.com/search/?categories%5B0%5D={cat}&page={page}")
            if b:
                txt = b.decode("utf-8", "ignore")
                found = DKP_RE.findall(txt)
                if found and page == 1:
                    print(f"   (search API empty for {cat}, using web page fallback)")
                for pid in found:
                    if pid not in ids:
                        ids.append(pid)
                if not found:
                    break
                page += 1
                time.sleep(0.2)
                continue
            break
        for it in items:
            pid = it.get("id")
            if pid is None:
                m = DKP_RE.search(str((it.get("url") or {}).get("uri", "")))
                pid = m.group(1) if m else None
            if pid and str(pid) not in ids:
                ids.append(str(pid))
        print(f"   cat {cat} page {page}: total {len(ids)} products")
        page += 1
        time.sleep(0.15)
    return ids


def gallery_urls(pid):
    """Every digikala-product image URL found in the product payload."""
    j = get_json(f"https://api.digikala.com/v1/product/dkp-{pid}/")
    urls = []
    if j is None:
        return urls
    stack = [j]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)
        elif isinstance(o, str) and "dkstatics-public.digikala.com/digikala-products/" in o:
            u = normalize(o)
            if u not in urls:
                urls.append(u)
    return urls[:30]


PAGE_HEAD = """<!doctype html><html><head><meta charset="utf-8">
<title>Shakar-e Ganj gallery scan</title><style>
body{background:#0b0b0b;color:#ddd;font-family:sans-serif;margin:12px}
h2{color:#e33;border-bottom:1px solid #333;padding-bottom:4px}
.p{margin:18px 0}
.t{color:#9cf;font-size:14px}
.grid{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 22px}
.grid img{height:150px;border:2px solid #222;background:#111;object-fit:contain}
.grid img.flag{border:3px solid #f33;box-shadow:0 0 12px #f00;height:220px}
.legend{position:fixed;top:8px;right:8px;background:#111;border:1px solid #444;padding:10px;font-size:12px}
</style></head><body>
<div class="legend"><b>COLOR FLAGGER</b><br>red/black code-style images<br>get a <span style="color:#f33">red border</span> &amp; float up.<br>
If nothing is flagged, just scroll —<br>the code image pops out visually.</div>
<h1>Shakar-e Ganj &mdash; all gallery images</h1>
"""

PAGE_TAIL = """<script>
(function(){
  function score(img){
    try{
      var c=document.createElement('canvas');
      var w=c.width=Math.min(img.naturalWidth||300,300), h=c.height=Math.min(img.naturalHeight||300,300);
      var x=c.getContext('2d'); x.drawImage(img,0,0,w,h);
      var d=x.getImageData(0,0,w,h).data, red=0, blk=0, n=w*h;
      for(var i=0;i<d.length;i+=4){
        var r=d[i],g=d[i+1],b=d[i+2];
        if(r>70 && r>g*1.7 && r>b*1.7) red++;
        if(r<45 && g<45 && b<45) blk++;
      }
      return (red/n)*(blk/n)*10000; // red text on black bg -> high
    }catch(e){ return -1; } // CORS-tainted canvas -> skip silently
  }
  var imgs=[].slice.call(document.querySelectorAll('.grid img'));
  imgs.forEach(function(im){
    var probe=new Image();
    probe.crossOrigin='anonymous';
    probe.onload=function(){
      var s=score(probe);
      if(s>4){ im.classList.add('flag'); im.parentNode.prepend(im); }
    };
    probe.onerror=function(){};
    probe.src=im.src;
  });
})();
</script></body></html>"""


def fetch_mode(products):
    """Download every gallery image into fetched/<dkp>/NN.jpg so the files
    can be pushed to GitHub and inspected remotely."""
    os.makedirs("fetched", exist_ok=True)
    n = 0
    for pid, us in products:
        d = os.path.join("fetched", f"dkp-{pid}")
        os.makedirs(d, exist_ok=True)
        for i, u in enumerate(us, 1):
            p = os.path.join(d, f"{i:02d}.jpg")
            if os.path.exists(p) and os.path.getsize(p) > 2000:
                continue
            b = get_bytes(u, tries=2, timeout=25)
            if b and len(b) > 2000:
                with open(p, "wb") as f:
                    f.write(b)
                n += 1
        print(f"   fetched dkp-{pid} ({len(us)} imgs)")
    print(f"DOWNLOADED {n} new images into fetched/")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    do_fetch = "--fetch" in sys.argv
    cats = [int(a) for a in args] or ALL_CATS
    products = []  # (pid, [urls])
    for cat in cats:
        print(f"== category {cat} ==")
        ids = product_ids(cat)
        print(f"   -> {len(ids)} products, fetching galleries...")
        for k, pid in enumerate(ids):
            us = gallery_urls(pid)
            if us:
                products.append((pid, us))
            if (k + 1) % 25 == 0:
                print(f"   ... {k+1}/{len(ids)} galleries ({sum(len(u) for _,u in products)} imgs)")
            time.sleep(0.1)
    total = sum(len(u) for _, u in products)
    print(f"TOTAL: {len(products)} products, {total} gallery images")

    with open("urls.txt", "w", encoding="utf-8") as f:
        for pid, us in products:
            for u in us:
                f.write(f"{pid}\t{u}\n")

    with open("report.html", "w", encoding="utf-8") as f:
        f.write(PAGE_HEAD)
        for pid, us in products:
            f.write(f'<div class="p"><div class="t">dkp-{pid} &mdash; {len(us)} images</div><div class="grid">')
            for u in us:
                f.write(f'<img loading="lazy" src="{html.escape(u)}">')
            f.write("</div></div>")
        f.write(PAGE_TAIL)
    print("WROTE report.html  (open it in your browser)")
    print("WROTE urls.txt     (all image urls)")
    if do_fetch:
        fetch_mode(products)


if __name__ == "__main__":
    main()
