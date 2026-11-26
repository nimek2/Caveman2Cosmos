"""Exercise the production camera probe with native camera values."""
from NativeRegression import ROOT
source = (ROOT/'Assets/Python/EntryPoints/CvAppInterface.py').read_text()
start = source.index('def isViewportUnitCameraMoving():')
end = source.index('\n# Referenced by the BtS exe.', start)
class Point:
    x = y = z = 0.0
class Camera:
    focus = (1.0, 2.0, 3.0)
    zoom = 0.5
    moving = False
    def GetLookAt(self, point): point.x, point.y, point.z = self.focus
    def GetZoom(self): return self.zoom
    def isMoving(self): return self.moving
camera = Camera()
namespace = dict(CyCamera=lambda: camera, NiPoint3=Point, g_unitNavigationCameraPose=None, xrange=range)
exec(source[start:end], namespace)
probe = namespace['isViewportUnitCameraMoving']
assert probe() and not probe()
camera.moving = True
assert probe()
camera.moving = False
assert not probe()
camera.focus = (5.0, 2.0, 3.0)
assert probe() and not probe()  # Catch movement even before the native flag is set.
camera.zoom = 0.7
assert probe() and not probe()
camera.focus = (5.00001, 2.0, 3.0)
assert not probe()
print('PASS actual camera probe: native movement, observed focus/zoom movement, initial sample and numerical jitter')
