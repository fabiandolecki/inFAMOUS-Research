import urllib.request as u,json,concurrent.futures as c
base='https://api.github.com/repos/'
urls={'render':base+'microsoft/winget-pkgs/contents/manifests/b/BaldurKarlsson/RenderDoc','manager':'https://api.github.com/search/repositories?q=infamous+mod+manager','addon':'https://api.github.com/search/repositories?q=infamous+blender','tree':base+'deucebucket/infamous-xpp-textures/git/trees/1dc6a7f5f6a7b664fe654d65476d45bd09cc6b98?recursive=1','blender':'https://download.blender.org/release/Blender4.5/blender-4.5.17.sha256','rpcs3':base+'RPCS3/rpcs3','trimesh':'https://pypi.org/pypi/trimesh/json','construct':'https://pypi.org/pypi/construct/json'}
def fetch(k):
 try:
  data=u.urlopen(urls[k],timeout=12).read()
  if k=='blender':return [l for l in data.decode().splitlines() if 'windows-x64.zip' in l]
  d=json.loads(data)
  if k=='render':return [a['name'] for a in d]
  if k=='tree':return {a['path']:a['sha'] for a in d['tree'] if a['type']=='blob'}
  if 'items' in d:return [x['full_name'] for x in d['items'][:8]]
  if 'info' in d:return [d['info'][x] for x in ('version','requires_python','project_urls','license_expression')]
  return [d['html_url'],d['license']['spdx_id']]
 except Exception as e:return str(e)
with c.ThreadPoolExecutor(8) as p:r=dict(zip(urls,p.map(fetch,urls)))
json.dump(dict(urls=urls,results=r),open('checks.json','w'),indent=2)
r.pop('tree');print(r)
