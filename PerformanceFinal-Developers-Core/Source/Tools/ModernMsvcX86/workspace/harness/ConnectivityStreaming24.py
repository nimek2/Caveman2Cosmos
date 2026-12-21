# Appended to the private benchmark hook; Python 2.4, bounded memory.
def _worker120ConnectivityLine(target, boundary, first):
    line = target.readline(4096)
    if first:
        return line
    while line:
        if not line.endswith('\n'):
            raise RuntimeError('Incomplete or oversized connectivity witness row')
        if int(line.split('\t', 1)[0]) < boundary:
            return line
        line = target.readline(4096)
    return ''

def _worker120ConnectivityStreamSame(currentPath, expectedPath, boundary):
    # The native writer flushes complete, monotonically labelled turn batches
    # before activation of the next turn. Current connectivity data therefore
    # normally IS the completed prefix. Compare every byte in fixed blocks,
    # then check that the reference has no missing row for a completed turn.
    # Synthetic fixtures containing future current rows use the line fallback.
    left = open(currentPath, 'rb')
    right = open(expectedPath, 'rb')
    try:
        left.seek(0, 2)
        size = left.tell()
        left.seek(max(0, size - 4096), 0)
        tail = left.read(4096)
        left.seek(0, 0)
        lastTurn = -1
        if tail:
            if not tail.endswith('\n'):
                return False
            try:
                lastTurn = int(tail.splitlines()[-1].split('\t', 1)[0])
            except ValueError:
                lastTurn = -1
        if lastTurn >= boundary:
            first = True
            while True:
                a = _worker120ConnectivityLine(left, boundary, first)
                b = _worker120ConnectivityLine(right, boundary, first)
                first = False
                if a != b:
                    return False
                if not a:
                    return True
        while True:
            block = left.read(65536)
            if not block:
                break
            if block != right.read(len(block)):
                return False
        following = right.readline(4096)
        if not following:
            return True
        try:
            return int(following.split('\t', 1)[0]) >= boundary
        except ValueError:
            return False
    finally:
        left.close()
        right.close()
