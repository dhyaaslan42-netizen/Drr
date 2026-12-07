import sys,hashlib,urllib.request,urllib.parse,os,time
UA="ReelEditBot/1.0 (video editing research)"
os.makedirs("cand",exist_ok=True)
for i,line in enumerate(open(sys.argv[1])):
    t=line.strip()
    if not t: continue
    name=t.split(":",1)[1].replace(" ","_")
    h=hashlib.md5(name.encode()).hexdigest()
    q=urllib.parse.quote(name)
    ext=os.path.splitext(name)[1].lower()
    urls=[f"https://upload.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/1280px-{q}" + (".png" if ext in (".svg",".gif") else ""),
          f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{q}"]
    out=f"cand/c{i:02d}{ext if ext not in ('.svg','.gif') else '.png'}"
    ok=False
    for u in urls:
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA}),timeout=60).read()
            open(out if 'thumb' in u or ext not in ('.gif',) else out.replace('.png','.gif'),"wb").write(r); ok=True; print(out,len(r),t); break
        except Exception as e: err=e
    if not ok: print("FAIL",t,err)
    time.sleep(6)
