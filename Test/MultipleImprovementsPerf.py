"""Compare production layer queries using VC71; this is not a turn benchmark."""
from pathlib import Path
import argparse
import json
import shutil
import statistics
import subprocess

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--baseline-ref', required=True)
parser.add_argument('--type-count', type=int, choices=(23,64), default=23)
parser.add_argument('--dependency-root', type=Path, default=root / 'Build/deps')
args = parser.parse_args()
out = root / ('Build/MultipleImprovementsPerf/%d' % args.type_count)
out.mkdir(parents=True, exist_ok=True)
deps = args.dependency_root
toolkit = deps / 'Microsoft Visual C++ Toolkit 2003'
sdk = deps / 'Microsoft SDKs/Windows/v6.0'

benchmark = r'''
#include "CvGameCoreDLL.h"
#include "CvAdditionalImprovements.h"
#include <ctime>
MockContext GC;
volatile int checksum = 0;
int main() {
 GC.infos.assign(65, CvImprovementInfo());
 GC.game.enabled = true;
 for (int bit = 0; bit < 64; ++bit) {
  GC.infos[bit+1].bit = bit;
  CvAdditionalImprovements::registerType(bit, bit+1);
 }
 GC.infos[64].upgrade = 63;
 GC.infos[63].upgrade = 62;
 GC.infos[63].pillage = 64;
 CvAdditionalImprovements empty, occupied;
 assert(occupied.set(NO_IMPROVEMENT, 64));
 assert(empty.get(0) == NO_IMPROVEMENT && occupied.get(0) == 64);
 assert(CvAdditionalImprovements::isUpgrade(64,62));
 assert(!CvAdditionalImprovements::isUpgrade(64,61));
 for (int kind = 0; kind < 4; ++kind) {
  int sum = 0;
  const int count = kind < 3 ? 10000000 : 200000;
  const clock_t start = clock();
  if (kind == 0) for (int i=0;i<count;++i) sum += empty.get(0);
  if (kind == 1) for (int i=0;i<count;++i) sum += occupied.get(0);
  if (kind == 2) for (int i=0;i<count;++i) sum += occupied.getReplacement(63);
  if (kind == 3) for (int i=0;i<count;++i) sum += CvAdditionalImprovements::isUpgrade(64, (i&1) ? 62 : 61);
  checksum = sum;
  printf("RESULT %d %.3f %d\n",kind,1000.0*(clock()-start)/CLOCKS_PER_SEC,sum);
 }
 printf("LAYER_BYTES %u\n",(unsigned)sizeof(CvAdditionalImprovements));
}
'''
benchmark = benchmark.replace('64',str(args.type_count)).replace('63',str(args.type_count-1)).replace('62',str(args.type_count-2)).replace('61',str(args.type_count-3))
(out / 'queries.cpp').write_text(benchmark)
source = subprocess.check_output(
    ['git', 'show', args.baseline_ref + ':Sources/CvAdditionalImprovements.cpp'], cwd=root)
(out / 'before.cpp').write_bytes(source)
shutil.copyfile(root / 'Sources/CvAdditionalImprovements.cpp', out / 'after.cpp')
for variant in ('before', 'after'):
    subprocess.run([
        str(toolkit / 'bin/cl.exe'), '/nologo', '/O2', '/Ob0', '/EHsc', '/MT',
        '/I' + str(root / 'Test/MultipleImprovementsStubs'),
        '/I' + str(root / 'Sources'), '/I' + str(deps / 'Boost-1.55.0/include'),
        '/I' + str(toolkit / 'include'), '/I' + str(sdk / 'Include'),
        str(out / 'queries.cpp'), str(out / (variant + '.cpp')),
        '/Fe' + str(out / (variant + '.exe')), '/link',
        '/LIBPATH:' + str(toolkit / 'lib'), '/LIBPATH:' + str(sdk / 'Lib')], cwd=out, check=True)
samples = {'before': [], 'after': []}
for repeat in range(7):
    for variant in (('before', 'after') if repeat % 2 == 0 else ('after', 'before')):
        output = subprocess.check_output([str(out / (variant + '.exe'))], cwd=out, text=True)
        rows = [line.split() for line in output.splitlines() if line.startswith('RESULT ')]
        assert [int(row[3]) for row in rows] == [-10000000, args.type_count * 10000000, args.type_count * 10000000, 100000]
        samples[variant].append([float(row[2]) for row in rows])
        print(variant, repeat, samples[variant][-1], flush=True)
report = {'baselineRef': args.baseline_ref, 'typeCount': args.type_count,
          'workload': 'production C++ with isolated XML/engine substitutes; VC71 /O2 /Ob0; seven alternating samples',
          'turnPerformanceClaim': False, 'samplesMs': samples,
          'workloads': ['10M empty-layer reads', '10M highest registered bit reads', '10M same-family replacements', '200K upgrade graph queries']}
report['beforeMedianMs'] = [statistics.median(x[i] for x in samples['before']) for i in range(4)]
report['afterMedianMs'] = [statistics.median(x[i] for x in samples['after']) for i in range(4)]
report['changePercent'] = [round((a / b - 1) * 100, 2) if b else None
                           for a, b in zip(report['afterMedianMs'], report['beforeMedianMs'])]
(out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
