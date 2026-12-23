"""Offline acceptance test. Uses disposable local Git remotes."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess, sys, json
from flow import git

root=Path(__file__).resolve().parent
def run(*args,ok=True):
    p=subprocess.run([sys.executable,'flow.py',*args],cwd=root,capture_output=True,text=True)
    if (p.returncode==0)!=ok:
        raise RuntimeError(p.stderr or p.stdout)
    return p.stdout

with TemporaryDirectory() as temp:
    d=Path(temp)
    cfg=d/'repos.json'
    cfg.write_bytes((root/'repos.example.json').read_bytes())
    args=['DEMO-42','--config',str(cfg),'--fixture','issue.json']
    plan=json.loads(run('plan',*args))
    assert set(plan['candidates'])=={'service','ui'}
    run('branch',*args,'--repo','unknown',ok=False)
    for name in plan['candidates']:
        path=d/'.local'/name
        path.mkdir(parents=True)
        remote=d/(name+'.git')
        git(d,'init','-q','--bare',str(remote))
        git(path,'init','-q','-b','develop')
        git(path,'config','user.name','Demo')
        git(path,'config','user.email','demo@example.invalid')
        git(path,'config','commit.gpgsign','false')
        git(path,'remote','add','origin',str(remote))
        src=path/'status.py'
        src.write_text("labels={'AVAILABLE':'Hazır','UNAVAILABLE':'Kapalı'}\n",encoding='utf8')
        git(path,'add','status.py')
        git(path,'commit','-qm','baseline')
        git(path,'push','-q','origin','develop')
        selected=args+['--repo',name]
        run('branch',*selected)
        run('draft',*selected,ok=False)
        with src.open('a',encoding='utf8') as f:
            f.write("labels['DEGRADED']='Kısıtlı'\n")
        run('draft',*selected,ok=False)
        subprocess.run([sys.executable,'-B','-c',
            "from status import labels; assert labels=={'AVAILABLE':'Hazır','UNAVAILABLE':'Kapalı','DEGRADED':'Kısıtlı'}"],
            cwd=path,check=True)
        git(path,'commit','-qam','DEMO-42 Add status')
        result=json.loads(run('draft',*selected))
        assert result['payload']['toRef']['id']=='refs/heads/develop'
        run('publish',*selected,'--approve',result['sha'],ok=False)
        git(path,'push','-q','origin','HEAD:refs/heads/feature/DEMO-42')
        assert git(remote,'rev-parse','feature/DEMO-42')==result['sha']
        print(name,'OK | feature/DEMO-42 -> develop | local push + PR draft')
