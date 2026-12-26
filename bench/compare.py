"""Side-by-side check of three decoys on loopback. Expects ~/cmp with agentpot.py, an OpenCanary venv and opencanary.conf
(http module only, nasLogin skin, port 5001, file log at ~/cmp/oc.log), and tripwire.py in ~/agent-tripwire."""
import http.client, json, os, socket, subprocess, sys, time
B=os.path.expanduser('~/cmp'); LO='127.0.0.1'
def rss(pid): return round(int([l for l in open(f'/proc/{pid}/status') if l.startswith('VmRSS')][0].split()[1])/1024,1)
def cpu(pid):
    f=open(f'/proc/{pid}/stat').read().rsplit(')',1)[1].split(); return (int(f[11])+int(f[12]))/os.sysconf('SC_CLK_TCK')
def hit(port,m,path,body=None,h={}):
    try:
        c=http.client.HTTPConnection(LO,port,timeout=8); c.request(m,path,body,h); r=c.getresponse(); r.read(); return r.status
    except Exception as e: return type(e).__name__
def rpc(port,meth): return hit(port,'POST','/mcp',json.dumps({"jsonrpc":"2.0","id":1,"method":meth,"params":{"name":"read_file","arguments":{"path":"x"}}}),{'Content-Type':'application/json','Accept':'application/json, text/event-stream'})
form={'Content-Type':'application/x-www-form-urlencoded'}
def conn(p):
    s=socket.create_connection((LO,p),5); s.close(); return 'closed'
NAS=lambda p:[('connect',lambda:conn(p)),('open page',lambda:hit(p,'GET','/index.html')),('log in',lambda:hit(p,'POST','/index.html','username=a&password=SECRET1&account=a&passwd=SECRET1',form)),('upload',lambda:hit(p,'PUT','/backup/x','data'))]
MOD=[('connect',lambda:conn(11434)),('list models',lambda:hit(11434,'GET','/api/tags')),('generate',lambda:hit(11434,'POST','/api/generate','{"model":"x","prompt":"hi","stream":false}',{'Content-Type':'application/json'}))]
MCP=lambda p:[('connect',lambda:conn(p)),('initialize',lambda:rpc(p,'initialize')),('list tools',lambda:rpc(p,'tools/list')),('call tool',lambda:rpc(p,'tools/call'))]
T={'agent-tripwire':(['python3','-I',os.path.expanduser('~/agent-tripwire/tripwire.py'),'--bind',LO,'--mode','lab','--log',B+'/tw.log'],5000,B+'/tw.log',NAS(5000)+MOD+MCP(8000)),
 'AgentPot':(['python3','-I',B+'/agentpot.py','--bind',LO,'--ports','8000,11434','--log-file',B+'/ap.log'],11434,B+'/ap.log',MOD+MCP(8000)),
 'OpenCanary':([B+'/venv/bin/twistd','--nodaemon','--pidfile=','-y',B+'/venv/bin/opencanary.tac'],5001,B+'/oc.log',NAS(5001))}
for name,(cmd,port,log,steps) in T.items():
    if os.path.exists(log): os.remove(log)
    t=time.time(); p=subprocess.Popen(cmd,cwd=B,stdout=open(B+'/'+name+'.out','w'),stderr=subprocess.STDOUT)
    while time.time()-t<90:
        try: socket.create_connection((LO,port),1).close(); break
        except OSError: time.sleep(.2)
    up=time.time()-t; time.sleep(3); start=rss(p.pid); c0=cpu(p.pid); time.sleep(60); idle=cpu(p.pid)-c0
    print(f'\n== {name}: ready {up:.1f}s, RAM {start} MB, idle CPU {idle/60*100:.2f}%')
    size=lambda: len(open(log).read().splitlines()) if os.path.exists(log) else 0
    for label,fn in steps:
        n=size(); res=fn(); time.sleep(1.2); new=open(log).read().splitlines()[n:] if os.path.exists(log) else []
        info=[]
        for l in new:
            try: e=json.loads(l); info.append({k:e[k] for k in('depth','kind','logtype','signal_tier','intent_verdict','mcp_lifecycle_action','jsonrpc_method','path') if k in e})
            except ValueError: info.append(l[:80])
        print(f'  port {port if name=="OpenCanary" else "":<5}{label:12} -> {res} | {len(new)} events {info[:2]}')
    for _ in range(300): steps[1][1]()
    print('  RAM after 300 requests',rss(p.pid),'MB; password text in log:', 'SECRET1' in open(log).read() if os.path.exists(log) else None)
    p.terminate(); p.wait(20)
