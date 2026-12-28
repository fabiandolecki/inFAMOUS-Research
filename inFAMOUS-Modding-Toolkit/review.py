import json,urllib.request as u,concurrent.futures as c,re,datetime
def check(pair):
 k,url=pair
 try:
  with u.urlopen(u.Request(url,headers={'User-Agent':'Mozilla/5.0 ToolkitSourceReview'}),timeout=10) as f:
   raw=f.read(500000).decode(errors='ignore')
   t=re.search('<title[^>]*>(.*?)</title>',raw,re.S|re.I)
   d=dict(http=f.status,url=f.url,title=' '.join(t[1].split())[:160] if t else '')
   if 'api.github.com' in url:
    j=json.loads(raw)
    if isinstance(j,list):d['packages']=[x['name'] for x in j][-5:]
    else:d.update(repo=j.get('full_name'),license=(j.get('license') or {}).get('spdx_id'),archived=j.get('archived'),sha=j.get('sha'))
   return k,d
 except Exception as e:return k,dict(url=url,error=str(e)[:100])
jobs={}
for a in json.load(open('tools.json')):
 i=str(a['id'])
 if i in ('2','3'):continue
 url=a['url'];jobs[i]=url
 if 'github.com/' in url:jobs[i+'repo']='https://api.github.com/repos/'+'/'.join(url.split('/')[3:5])
 w=a['winget_id']
 if w:jobs[i+'pkg']='https://api.github.com/repos/microsoft/winget-pkgs/contents/manifests/'+w[0].lower()+'/'+w.replace('.','/')
jobs['commit']=jobs['1repo']+'/commits/1dc6a7f5f6a7b664fe654d65476d45bd09cc6b98'
with c.ThreadPoolExecutor(10) as pool:
 results=dict(pool.map(check,jobs.items()))
json.dump(results,open('sources.json','w'),indent=2)
print(results['1'])
