import os
_root = os.environ['C2C_CONNECTIVITY_STREAM_FIXTURE']
if not os.path.isdir(_root):
    os.makedirs(_root)
_source = os.path.join(os.environ['C2C_BENCHMARK_CHECKOUT'], 'Tools', 'ModernMsvcX86', 'workspace', 'harness', 'ConnectivityStreaming24.py')
execfile(_source)
_left = os.path.join(_root, 'current.tsv')
_right = os.path.join(_root, 'reference.tsv')
def _write(path, value):
    f = open(path, 'wb')
    f.write(value)
    f.close()
_cases = [('', '', True), ('821\t1\n', '821\t1\n822\t2\n', True),
    ('821\t1\n', '821\t1\n821\t2\n', False),
    ('821\t1\n', '821\t9\n822\t2\n', False),
    ('turn\tvalue\n821\t1\n822\t8\n', 'turn\tvalue\n821\t1\n822\t9\n', True),
    ('821\t1', '821\t1\n', False)]
for a, b, expected in _cases:
    _write(_left, a)
    _write(_right, b)
    assert _worker120ConnectivityStreamSame(_left, _right, 822) == expected
# Inspect actual method read bounds, not just a memory estimate. Chunk and row
# boundary cuts, a late mismatch, missing prefix rows and future reference data.
_realOpen = open
_maxRead = [0]
class _BoundedFile:
    def __init__(self, target):
        self.target = target
    def read(self, size=-1):
        assert size >= 0 and size <= 65536
        _maxRead[0] = max(_maxRead[0], size)
        return self.target.read(size)
    def readline(self, size=-1):
        assert size >= 0 and size <= 4096
        return self.target.readline(size)
    def seek(self, *args):
        return self.target.seek(*args)
    def tell(self):
        return self.target.tell()
    def close(self):
        self.target.close()
def open(path, mode):
    return _BoundedFile(_realOpen(path, mode))
f = _realOpen(_left, 'wb')
g = _realOpen(_right, 'wb')
for i in xrange(300000):
    row = '821\t%d\t0\t1\t2\t3\t4\t5\t6\t7\t8\t9\t10\t11\n' % i
    f.write(row)
    g.write(row)
f.close()
g.write('822\t0\n')
g.close()
assert _worker120ConnectivityStreamSame(_left, _right, 822)
f = _realOpen(_right, 'r+b')
f.seek(os.path.getsize(_left) - 5)
f.write('X')
f.close()
assert not _worker120ConnectivityStreamSame(_left, _right, 822)
assert _maxRead[0] == 65536
print 'PASS actual Python2.4 streaming: all bytes compared;64KiB maximum read;300000rows,block cuts,late mismatch,missing/incomplete rows,future reference and fixture fallback'
