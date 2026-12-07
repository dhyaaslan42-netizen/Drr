import sys,json,time,urllib.request,urllib.parse
UA="ReelEditBot/1.0 (video editing research)"
def q(params,host="commons.wikimedia.org"):
    params=dict(params,format="json")
    url=f"https://{host}/w/api.php?"+urllib.parse.urlencode(params)
    for i in range(12):
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=30)
            return json.load(r)
        except Exception as e:
            time.sleep(5*(i+1))
    raise SystemExit("fail "+url)
if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="cat":
        d=q({"action":"query","list":"categorymembers","cmtitle":sys.argv[2],"cmlimit":"200"})
        for m in d["query"]["categorymembers"]: print(m["title"])
    elif mode=="search":
        d=q({"action":"query","list":"search","srsearch":sys.argv[2],"srnamespace":"6|14","srlimit":"30"})
        for m in d["query"]["search"]: print(m["title"])
    elif mode=="info":
        for t in sys.argv[2:]:
            d=q({"action":"query","titles":t,"prop":"imageinfo","iiprop":"url|size|extmetadata"})
            for p in d["query"]["pages"].values():
                ii=p.get("imageinfo",[{}])[0]; md=ii.get("extmetadata",{})
                g=lambda k:md.get(k,{}).get("value","")[:150]
                print(json.dumps({"t":t,"url":ii.get("url"),"w":ii.get("width"),"h":ii.get("height"),"lic":g("LicenseShortName"),"artist":g("Artist"),"date":g("DateTimeOriginal"),"desc":g("ImageDescription")},ensure_ascii=False))
            time.sleep(1)
