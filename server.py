import json, time, threading, uuid, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
requests, sessions = {}, {}
lock = threading.Lock()
owners = {'staff':'shop','other':'shop','reg':'event','check':'event'}
def clean(now):
    for k,v in list(requests.items()):
        if now-v['time']>=3600000: del requests[k]
    for k,v in list(sessions.items()):
        if now-v['at']>=20000: del sessions[k]
def sweep():
    while True:
        with lock: clean(int(time.time()*1000))
        time.sleep(1)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,code,data,kind='application/json'):
        if kind=='application/json': data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if urlsplit(self.path).path in ('', '/', '/index.html'): self.reply(200,Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
        else: self.reply(404,{'error':'Not found'})
    def do_POST(self):
        if urlsplit(self.path).path!='/api': return self.reply(404,{'error':'Not found'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096: raise ValueError()
            d=json.loads(self.rfile.read(n)); role=d['role']; device=d['device']; tab=d['tab']; person=d['person'].strip(); action=d['action']
            if role not in ('shop','event') or not all(isinstance(x,str) and 0<len(x)<=100 for x in (device,tab,person)) or len(person)>30: raise ValueError()
        except (ValueError,KeyError,TypeError,AttributeError): return self.reply(400,{'error':'入力エラー'})
        with lock:
            now=int(time.time()*1000); clean(now); error=None; k=d.get('id'); v=requests.get(k) if isinstance(k,str) else None
            if action=='leave': sessions.pop((device,tab),None)
            else:
                sessions[(device,tab)]={'device':device,'role':role,'person':person,'at':now}
                if action=='send' and isinstance(k,str) and owners.get(k)==role and not v: requests[k]={'time':now,'status':'active','version':uuid.uuid4().hex}
                elif action in ('react','delete') and v and d.get('version')==v['version']:
                    if action=='delete': del requests[k]
                    elif d.get('status') in (('solved',) if owners[k]==role else ('ack','done','wait','solved')): v['status']=d['status']
                    else: error='操作できません'
                elif action!='poll': error='依頼の状態が変わりました。再確認してください。'
            members={v['device']:v for v in sorted(sessions.values(),key=lambda v:v['at'])}
            result={'requests':{k:dict(v) for k,v in requests.items()},'members':[{'role':v['role'],'person':v['person']} for v in members.values()]}
            if error: result['error']=error
        self.reply(200,result)
if __name__=='__main__':
    threading.Thread(target=sweep,daemon=True).start(); ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8000'))),Handler).serve_forever()
