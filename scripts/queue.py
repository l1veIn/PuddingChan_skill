"""Offline single-GPU coordinator. JSONL events, one MCP process, no cloud fallback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


class Client:
    def __init__(self, exe):
        self.proc = subprocess.Popen([exe, 'mcp'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     encoding='utf-8', errors='strict')
        self.seq = 0
        self.rpc('initialize', dict(protocolVersion='2024-11-05', capabilities={},
                                    clientInfo=dict(name='pudding-queue', version='1')))
        self.send(dict(jsonrpc='2.0', method='notifications/initialized'))
        self.names = {x['name'] for x in self.rpc('tools/list', {})['tools']}
        if not {'studio_media', 'studio_craft', 'studio_get_status'}.issubset(self.names):
            raise RuntimeError('需要同版布丁酱生成引擎')

    def send(self, value):
        self.proc.stdin.write(json.dumps(value, ensure_ascii=False) + '\n')
        self.proc.stdin.flush()

    def rpc(self, method, params):
        self.seq += 1
        self.send(dict(jsonrpc='2.0', id=self.seq, method=method, params=params))
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError('MCP 连接已断，先核对在途任务')
            obj = json.loads(line)
            if obj.get('id') == self.seq:
                if 'error' in obj:
                    raise RuntimeError(str(obj['error'])[:300])
                return obj['result']

    def call(self, tool, **args):
        res = self.rpc('tools/call', dict(name=tool, arguments=args))
        text = res['content'][0]['text']
        if res.get('isError'):
            raise RuntimeError(text[:600])
        return json.loads(text)

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=10)


def event(log, **row):
    row['at'] = time.time()
    s = json.dumps(row, ensure_ascii=False, separators=(',', ':'))
    with log.open('a', encoding='utf-8') as stream:
        stream.write(s + '\n')
    print(s, flush=True)


def safe_name(text):
    return bool(text) and not text.startswith('-') and all(ch.isalnum() or ch in '_-' for ch in text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('plan', type=Path)
    parser.add_argument('--exe', default=os.getenv('PUDDING_BIN', 'pudding.exe'))
    parser.add_argument('--run', action='store_true', help='submit only reviewed fingerprinted rows')
    parser.add_argument('--timeout', type=int, default=3600)
    parser.add_argument('--vram-headroom-gb', type=float, help='传入本机 ComfyUI，默认沿用本机设置')
    parser.add_argument('--reserve-vram-gb', type=float, help='传入本机 ComfyUI，默认沿用本机设置')
    a = parser.parse_args()
    log = a.plan.with_suffix('.events.jsonl')
    pause = a.plan.parent / 'pause.flag'
    rows = json.loads(a.plan.read_text('utf-8-sig'))
    if not isinstance(rows, list) or not rows:
        raise RuntimeError('计划不能为空')
    done = set()
    if log.exists():
        for line in log.read_text('utf-8').splitlines():
            entry = json.loads(line)
            if entry.get('state') in ('awaiting_review', 'accepted'):
                done.add((entry['project'], entry['id']))
    c = Client(a.exe)
    try:
        for x in rows:
            if pause.exists():
                print('已暂停新增，原任务保留')
                break
            base = {k:x[k] for k in ('project','role','segment','seed')}
            if not safe_name(base['role']) or not safe_name(base['project']):
                raise ValueError('使用项目 ID 和唯一角色名')
            opts = dict(provider='comfyui', **base)
            for key in ('vram_headroom_gb', 'reserve_vram_gb'):
                value = x.get(key, getattr(a, key))
                if value is not None:
                    if type(value) not in (float, int) or not 0 <= value < float('inf'):
                        raise ValueError(f'{key} 需要非负有限数')
                    opts[key] = value
            if 'focus_frame' in x:
                opts.update(focus_frame=x['focus_frame'], prompt=x['prompt'])
            info = c.call('studio_media',action='inspect',**opts)
            ident = info['id']
            ref = dict(**base,id=ident,input_sha256=info['input_sha256'])
            if (base['project'],ident) in done or x.get('state') in ('accepted','awaiting_review','skipped'):
                event(log,**ref,state='skip')
                continue
            timing = info.get('local_timing') or {}
            count, pad, model, output = (timing.get(k) for k in
                ('source_frames', 'pad_frames', 'model_frames', 'output_frames'))
            if not (all(type(i) is int for i in (count, pad, model, output)) and
                    count > 0 and 0 <= pad < 17 and count + pad == model and
                    5 <= model <= output and (model - 5) % 17 == (output - 5) % 17 == 0):
                raise RuntimeError('本地参考片有截尾风险，请更新布丁酱后核对入模帧数')
            if not a.run:
                event(log,**ref,state='inspect',existing=info['existing'],poses=info['task'].get('n'),
                      local_timing=timing,blocked_reason=info.get('blocked_reason'))
                continue
            if x.get('input_sha256') != info['input_sha256'] or not x.get('review'):
                raise RuntimeError('先看控制图，记录 review 和精确素材指纹')
            until = time.monotonic() + a.timeout
            previous = None
            submitted = False
            while True:
                status = c.call('studio_get_status',project=base['project'])
                jobs = status.get('media_jobs',[])
                active = next((j for j in jobs if j['id']==ident),None)
                if not submitted and active and active.get('status') in ('failed','cancelled','canceled'):
                    active = None  # one explicit --run may retry a known stopped local job
                if active:
                    state = active['status']
                    if previous != (state,active.get('percent'),active.get('summary')):
                        previous = (state,active.get('percent'),active.get('summary'))
                        event(log,**ref,state=state,progress=active.get('percent'),summary=active.get('summary'))
                    if state == 'succeeded':
                        path = Path(active['output'])
                        if not path.is_file():
                            raise RuntimeError('已登记成功却缺原片，先对账')
                        break
                    if state not in ('queued','running'):
                        raise RuntimeError(active.get('summary') or '异常或未决任务，保留原编号')
                elif info['existing']:
                    raise RuntimeError('已有回片，未在近期任务找到记录。先检查工坊历史，禁止重复录制')
                elif info.get('blocked_reason'):
                    raise RuntimeError(info['blocked_reason'])
                elif not submitted:
                    if pause.exists():
                        return
                    c.call('studio_media',action='submit',input_sha256=info['input_sha256'],**opts)
                    submitted = True
                    event(log,**ref,state='submitted',review=x['review'])
                if time.monotonic()>until:
                    raise RuntimeError('等待超时。原任务可能仍在途，禁止直接重投')
                time.sleep(4)
            result = c.call('studio_craft',action='land',why='验证回片并生成候选，交给独立复审',**base)
            done.add((base['project'],ident))
            event(log,**ref,state='awaiting_review',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  report=result['report'][:700])
    finally:
        c.close()


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
