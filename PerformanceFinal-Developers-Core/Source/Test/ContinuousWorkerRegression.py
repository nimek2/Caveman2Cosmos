"""End-to-end bundled worker IPC with synthetic turn bodies and native shells."""
from pathlib import Path
import argparse,json,mmap,os,struct,subprocess,sys,tempfile,time
parser=argparse.ArgumentParser();parser.add_argument('--runtime',type=Path,required=True);args=parser.parse_args()
runtime=args.runtime.resolve();sys.path.insert(0,str(runtime))
import SharedSave as shared
import ContinuousArchive as archive
archive.ZSTD=str(runtime/'zstd.exe')
python=runtime/'Python/python.exe'
def wait(check,process):
 deadline=time.monotonic()+15
 while not check():
  if process.poll() is not None:raise AssertionError('Worker exited: '+str(process.returncode))
  if time.monotonic()>deadline:raise AssertionError('Worker timeout')
  time.sleep(.005)
def shell(turn):
 data=bytearray(52+len(shared.MARKER));struct.pack_into('<I',data,0,302);struct.pack_into('<I',data,44,len(shared.MARKER));data[48:48+len(shared.MARKER)]=shared.MARKER
 data.extend(struct.pack('<I',turn));return bytes(data)
with tempfile.TemporaryDirectory(prefix='c2c-continuous-internal-') as folder:
 output=Path(folder);session=output/'.pending'/'session';session.mkdir(parents=True)
 env=dict(os.environ,BTS_C2C_ZSTD=str(runtime/'zstd.exe'))
 flags=subprocess.CREATE_NO_WINDOW
 owner=subprocess.Popen([str(python),'-I','-c','import sys;sys.stdin.buffer.read()'],stdin=subprocess.PIPE,creationflags=flags)
 worker=None
 try:
  with (output/'worker.log').open('wb') as log:
   tag='Local\\C2CWorkerInternal-'+str(os.getpid())
   worker=subprocess.Popen([str(python),'-I',str(runtime/'SharedSave.py'),'game-worker',str(session),tag,str(owner.pid)],env=env,stdout=log,stderr=log,creationflags=flags)
   wait(lambda:(session/'ready').is_file(),worker)
   with mmap.mmap(-1,shared.HEADER_BYTES+shared.CAPACITY,tagname=tag) as mapping:
    bodies={}
    for turn in range(303,312):
     target=output/('Turns303-310.CivBeyondSwordSave' if turn<311 else 'Turns311-318.CivBeyondSwordSave')
     raw=bytes(range(256))*256+struct.pack('<I',turn);bodies[turn]=raw
     native=shell(turn);shared.validate_shell(native)
     snapshot=session/'snapshot.CivBeyondSwordSave';snapshot.write_bytes(native)
     (session/'request').write_text('%d\n%s\n%s\n'%(turn,snapshot,target),encoding='utf-8')
     mapping[shared.HEADER_BYTES:shared.HEADER_BYTES+len(raw)]=raw
     shared.SLOT.pack_into(mapping,0,shared.SHARED_MAGIC,shared.READY,turn,len(raw),0,0)
     wait(lambda:shared.SLOT.unpack_from(mapping)[1]==shared.FREE,worker)
    first=output/'Turns303-310.CivBeyondSwordSave';second=output/'Turns311-318.CivBeyondSwordSave'
    wait(lambda:second.is_file(),worker)
    with first.open('rb') as source:assert [entry[0] for entry in archive.index(source)]==list(range(303,311))
    with second.open('rb') as source:assert [entry[0] for entry in archive.index(source)]==[311]
    for turn in range(303,312):
     target=first if turn<311 else second
     with mmap.mmap(-1,shared.HEADER_BYTES+shared.CAPACITY) as restored:
      selected,count,_,_=shared.load(target,restored,session/('load-%d.native'%turn),turn)
      assert selected==turn and restored[shared.HEADER_BYTES:shared.HEADER_BYTES+count]==bodies[turn]
   owner.stdin.close();assert owner.wait(timeout=10)==0;assert worker.wait(timeout=15)==0
   assert not (session/'base.raw').exists() and not (session/'request').exists()
 finally:
  if owner.poll() is None:owner.terminate();owner.wait(timeout=10)
  if worker is not None and worker.poll() is None:worker.terminate();worker.wait(timeout=10)
print('PASS bundled worker IPC: 8+1 separate files, all nine exact round trips, native headers, normal owner exit and private scratch cleanup')
