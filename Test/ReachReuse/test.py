"""Compare shared results to actual cold searches and an optional git baseline."""
import argparse
from pathlib import Path
import os
import shlex
import subprocess as sp
import tempfile
from fixture import src, generate

here=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--before',help='commit prior to shared reachability, e.g. 13ad9b2')
args=parser.parse_args()


def build(folder, before=None):
    generate(folder,before)
    header=folder/'reachable.h'
    header.write_text(header.read_text().replace('protected:', 'public:'))
    exe=folder/'bench'
    sp.run([os.getenv('CXX','g++'),'-std=c++14','-O2','-Wall','-Wextra','-Werror',
            '-Wno-deprecated-copy','-Wno-unused-function',*shlex.split(os.getenv('CXXFLAGS','')),
            *(['-DBASELINE'] if before else []),'-I',src,'-I',folder,here/'bench.cpp','-o',exe],check=True)
    return exe


def run(exe, label, verify=False):
    env=os.environ.copy()
    env.pop('C2C_REACH_VERIFY',None)
    if verify:
        env['C2C_REACH_VERIFY']='1'
    output=sp.check_output([exe],text=True,env=env)
    print(label,output,sep='\n',end='',flush=True)
    return dict(line.split() for line in output.splitlines())


with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    if args.before:
        before=run(build(folder,args.before),args.before)
    exe=build(folder)
    after=run(exe,'current')
    shadow=run(exe,'verification',True)
    assert after['digest']==shadow['digest'] and int(shadow['verified'])>0
    if args.before:
        assert before['digest']==after['digest']
        assert int(after['edges'])<int(before['edges'])
