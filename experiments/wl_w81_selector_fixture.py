"""Zero-advance CLI regression for mixed W8.1 selectors."""
import hashlib,itertools,json,pathlib,subprocess,sys,tempfile

def require(ok,msg):
    if not ok:raise AssertionError(msg)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    ref,cp=map(pathlib.Path,sys.argv[1:3]);view=pathlib.Path(__file__).with_name('wl_w81_view.py')
    r=json.loads(ref.read_bytes());c=json.loads(cp.read_bytes());p=r['params'];law=c['law_sha256'];nx=p['shape'][1];dx=p['dx_m'];core=p['core'];nodes=[core[0],core[len(core)//2],core[-1]]
    require(c['epoch']==0,'fixture CP0');require(len(set(nodes))==3,'fixture core')
    before={str(f):sha(f) for f in (ref,cp)};checks=[]
    def xy(n):return ['--xy',str((n%nx)*dx),str((n//nx)*dx)]
    def run(args,expected=None,cpfile=cp,lawsha=law):
        result=subprocess.run([sys.executable,str(view),str(ref),str(cpfile),'--law-sha256',lawsha,*args],capture_output=True,text=True)
        if expected is None:
            require(result.returncode==0,result.stderr);return json.loads(result.stdout)
        require(result.returncode!=0 and expected in result.stderr, f'expected {expected}: {result.stdout} {result.stderr}');return None
    for order in itertools.permutations(nodes):
        ids=list(itertools.chain.from_iterable(['--node',str(n)] for n in order))
        mixed=['--node',str(order[0]),*xy(order[1]),'--node',str(order[2])]
        alt=[*xy(order[0]),'--node',str(order[1]),*xy(order[2])]
        expected=run(ids)
        require([v['node'] for v in expected['cells']]==list(order),'node order')
        require(run(mixed)==expected and run(alt)==expected and run(mixed)==expected,'mixed selector equivalence/repetition')
        checks.append(list(order))
    for args,msg in [(['--node',str(nodes[0]),*xy(nodes[0])],'query core/duplicate/count'),(['--node','0'],'query core/duplicate/count'),(['--xy',str(dx/2),'0'],'coordinate not exact cell center'),(['--xy','nan','0'],'coordinate'),([], 'query core/duplicate/count')]:
        run(args,msg)
    run(['--node',str(nodes[0])],'checkpoint law',lawsha='0'*64)
    with tempfile.TemporaryDirectory() as tmp:
        bad=pathlib.Path(tmp)/'bad.json';c['state']['epoch']=-1;bad.write_text(json.dumps(c));run(['--node',str(nodes[0])],'checkpoint integrity',cpfile=bad)
    require(before=={str(f):sha(f) for f in (ref,cp)},'input mutation')
    print(json.dumps({'status':'PASS','permutations':checks,'equivalence_checks':18,'negative_checks':7,'inputs_sha256':before,'physical_attempts':0},sort_keys=True))
if __name__=='__main__':main()
