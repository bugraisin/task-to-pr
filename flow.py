"""One Jira ticket, multiple local repositories. Python 3.10+."""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
from urllib import request, parse

def git(path, *args):
    return subprocess.check_output(['git','-C',str(path),*args], text=True).strip()

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def api(service, endpoint, data=None):
    url=os.environ[service+'_URL'].rstrip('/')
    u=parse.urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.query or u.fragment:
        raise ValueError('HTTPS base URL required')
    req=request.Request(url+endpoint, json.dumps(data).encode() if data else None,
        {'Authorization':'Bearer '+os.environ[service+'_TOKEN'],'Content-Type':'application/json'})
    with request.build_opener(NoRedirect).open(req,timeout=25) as result:
        return json.load(result)

def route(fields, repos):
    components={c['name'].casefold() for c in fields.get('components',[])}
    body=(fields['summary']+' '+(fields.get('description') or '')).casefold()
    hits={}
    for name,r in repos.items():
        why=[c for c in r['components'] if c.casefold() in components]
        why += [k for k in r['keywords'] if k.casefold() in body]
        if why:
            hits[name]=why
    return hits

def draft(key,repo,summary,base):
    ref={'slug':repo['slug'],'project':{'key':repo['project']}}
    return {'title':key+' '+summary,'description':'Jira '+key,
        'fromRef':{'id':'refs/heads/feature/'+key,'repository':ref},
        'toRef':{'id':'refs/heads/'+base,'repository':ref}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['plan','branch','draft','publish'])
    p.add_argument('key')
    p.add_argument('--config',default='repos.local.json')
    p.add_argument('--fixture')
    p.add_argument('--repo')
    p.add_argument('--approve')
    p.add_argument('--report')
    a=p.parse_args()
    if not re.fullmatch('[A-Z][A-Z0-9_]*-[1-9][0-9]*',a.key):
        p.error('Invalid Jira key')
    cfg=Path(a.config).resolve()
    repos=json.loads(cfg.read_text(encoding='utf8'))
    issue=(json.loads(Path(a.fixture).read_text(encoding='utf8')) if a.fixture else
        api('JIRA','/rest/api/2/issue/'+a.key+'?fields=summary,description,components'))
    if issue['key']!=a.key:
        p.error('Issue mismatch')
    fields=issue['fields']
    hits=route(fields,repos)
    if a.action=='plan':
        print(json.dumps(dict(task=a.key,fields=fields,candidates=hits,
            paths={n:repos[n]['path'] for n in hits}),ensure_ascii=False,indent=2))
        if not hits:
            p.error('No matching repository. Check mapping.')
        return
    if a.repo not in hits:
        p.error('Select one matching --repo')
    r=repos[a.repo]
    path=(cfg.parent/r['path']).resolve()
    base=r.get('base','develop')
    branch='feature/'+a.key
    if Path(git(path,'rev-parse','--show-toplevel')).resolve()!=path or git(path,'status','--porcelain'):
        p.error('Need a clean repository root')
    if a.action=='branch':
        git(path,'switch','-c',branch,'origin/'+base,'--no-track')
        return
    sha=git(path,'rev-parse','HEAD')
    if git(path,'branch','--show-current')!=branch or not git(path,'rev-list','origin/'+base+'..HEAD'):
        p.error('Expected a committed feature branch')
    pr=draft(a.key,r,fields['summary'],base)
    if a.report:
        pr['description']+='\n'+Path(a.report).read_text(encoding='utf8')
    print(json.dumps({'sha':sha,'payload':pr},indent=2,ensure_ascii=False))
    if a.action=='publish':
        if a.fixture or not a.report or a.approve!=sha or not r.get('remote') or git(path,'remote','get-url','--push','origin')!=r['remote']:
            p.error('Live issue, report, exact SHA and matching origin required')
        if input('Type PUBLISH '+a.repo+' to push and open PR: ')!='PUBLISH '+a.repo:
            p.error('Cancelled')
        git(path,'push','origin',sha+':refs/heads/'+branch)
        endpoint='/rest/api/1.0/projects/{}/repos/{}/pull-requests'.format(
            *[parse.quote(r[k],safe='') for k in ('project','slug')])
        print(api('BITBUCKET',endpoint,pr)['links']['self'][0]['href'])

if __name__=='__main__':
    main()
