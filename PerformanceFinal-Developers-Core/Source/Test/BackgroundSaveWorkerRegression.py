from pathlib import Path
import argparse,json,mmap,os,struct,subprocess,sys,tempfile,time
parser=argparse.ArgumentParser();parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
W=args.output.resolve();W.mkdir(parents=True,exist_ok=True)
runtime=args.runtime.resolve();sys.path.insert(0,str(runtime))
import SharedSave as shared
import ContinuousArchive as archive
archive.ZSTD=str(runtime/'zstd.exe')
python=runtime/'Python/python.exe'
def wait(check,p):
    end=time.monotonic()+30
    while not check():
        assert p.poll() is None,('worker exited',p.returncode)
        assert time.monotonic()<end,'timeout'
        time.sleep(.005)
def shell(turn):
    b=bytearray(52+len(shared.MARKER));struct.pack_into('<I',b,0,302);struct.pack_into('<I',b,44,len(shared.MARKER));b[48:48+len(shared.MARKER)]=shared.MARKER;b.extend(struct.pack('<I',turn));return bytes(b)
with tempfile.TemporaryDirectory(dir=W,prefix='worker-check-') as d:
    root=Path(d);cont=root/'continuous';auto=root/'auto';auto.mkdir();session=cont/'.pending'/'session';session.mkdir(parents=True)
    gate=root/'compress-go';log=root/'worker.log';flags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS
    env=dict(os.environ,BTS_C2C_ZSTD=str(runtime/'zstd.exe'))
    owner=subprocess.Popen([str(python),'-I','-c','import sys;sys.stdin.buffer.read()'],stdin=subprocess.PIPE,creationflags=flags)
    worker=None
    try:
        with log.open('wb') as out:
            tag='Local\\C2CBackgroundSaveTest-'+str(os.getpid())
            worker=subprocess.Popen([str(python),'-I',str(Path(__file__).with_name('BackgroundSaveWorkerHost.py')),str(runtime),str(session),tag,str(owner.pid),str(gate)],stdout=out,stderr=out,env=env,creationflags=flags)
            wait(lambda:(session/'ready').is_file(),worker)
            ready=json.loads((session/'ready').read_text());assert ready['pid']==worker.pid!=owner.pid
            with mmap.mmap(-1,shared.HEADER_BYTES+shared.CAPACITY,tagname=tag) as mapping:
                def send(turn,target,kind='continuous',payload=None,extra=None):
                    raw=payload or bytes(range(256))*512+struct.pack('<I',turn)
                    (session/'snapshot.CivBeyondSwordSave').write_bytes(shell(turn))
                    request='%d\n%s\n%s\n%s\n2\n'%(turn,session/'snapshot.CivBeyondSwordSave',target,kind)
                    if extra is not None:request+=str(extra)+'\n'
                    (session/'request').write_text(request,encoding='utf-8')
                    mapping[shared.HEADER_BYTES:shared.HEADER_BYTES+len(raw)]=raw
                    shared.SLOT.pack_into(mapping,0,shared.SHARED_MAGIC,shared.READY,turn,len(raw),0,0)
                    wait(lambda:shared.SLOT.unpack_from(mapping)[1]==shared.FREE,worker)
                    return raw
                first=cont/'Continuous-first.CivBeyondSwordSave';second=cont/'Continuous-second.CivBeyondSwordSave'
                send(400,first,'combined',extra=auto/'AutoSave_400.CivBeyondSwordSave')
                # Compression is explicitly blocked, yet a second independent
                # autosave and the following turn must be received and released.
                send(401,first)
                send(402,first)
                assert not first.exists() and not list(auto.glob('*.CivBeyondSwordSave'))
                before=log.read_text();assert before.count('"event": "received"')>=3 and '"event": "published"' not in before
                gate.write_text('go')
                for turn in range(403,408):send(turn,first)
                send(408,second)
                for turn in (404,408,412):send(turn,auto/('AutoSave_%d.CivBeyondSwordSave'%turn),'autosave')
                replacement=send(412,auto/'AutoSave_412.CivBeyondSwordSave','autosave',b'large-reloaded-body-' + b'X'*(80*1024*1024))
                # Exit immediately after IPC acceptance; all accepted work must drain.
                owner.stdin.close();assert owner.wait(timeout=10)==0;assert worker.wait(timeout=30)==0
            with first.open('rb') as f:assert [r[0] for r in archive.index(f)]==list(range(400,408))
            with second.open('rb') as f:assert [r[0] for r in archive.index(f)]==[408]
            assert sorted(p.name for p in auto.glob('*.CivBeyondSwordSave'))==['AutoSave_408.CivBeyondSwordSave','AutoSave_412.CivBeyondSwordSave']
            with mmap.mmap(-1,shared.HEADER_BYTES+shared.CAPACITY) as mapping:
                turn,count,_,_=shared.load(auto/'AutoSave_412.CivBeyondSwordSave',mapping,session/'load.native')
                assert turn==412 and mapping[shared.HEADER_BYTES:shared.HEADER_BYTES+count]==replacement
            events=[json.loads(line) for line in log.read_text().splitlines()]
            recv=[e for e in events if e['event']=='received'];pub=[e for e in events if e['event']=='published']
            assert len(recv)==len(pub)==13,(len(recv),len(pub))
            assert {e['thread'] for e in recv}.isdisjoint({e['thread'] for e in pub})
            assert all(e['pid']==worker.pid for e in events)
            (W/'worker-test.json').write_text(json.dumps(dict(passed=True,workerPid=worker.pid,parentPid=owner.pid,events=events,ipcReleasedBeforeCompression=True,parentExitDrained=True,rotation='8+1',retention=2,replacementRoundtrip=True),indent=2))
    finally:
        gate.touch()
        if owner.poll() is None:owner.terminate();owner.wait(timeout=10)
        if worker is not None and worker.poll() is None:worker.terminate();worker.wait(timeout=10)
print('PASS independent low-priority save process: IPC released before blocked compression; continuous 8+1 + autosave FIFO; atomic overwrite, retention, exact load and normal-exit drain')
