"""Camera translation regression; run with the game's Python 2.4."""
import os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
source = open(os.path.join(root, 'Assets/Python/EntryPoints/CvAppInterface.py')).read()
start = source.index('def centerViewportCamera(')
end = source.index('\ndef ', start + 1)

class Point:
    def __init__(self, x=0, y=0, z=0):
        self.x, self.y, self.z = x, y, z

class Camera:
    def __init__(self, look, offset):
        self.look = Point(*look)
        self.position = Point(look[0]+offset[0], look[1]+offset[1], look[2]+offset[2])
        self.destination = Point(self.position.x, self.position.y, self.position.z)
        self.translations = 0
        self.released = False
    def ReleaseLockedCamera(self):
        self.released = True
    def GetLookAt(self, out):
        out.x, out.y, out.z = self.look.x, self.look.y, self.look.z
    def Translate(self, delta):
        for point in (self.look, self.position, self.destination):
            point.x += delta.x
            point.y += delta.y
            point.z += delta.z
        self.translations += 1

scope = {'NiPoint3': Point, 'CyCamera': lambda: camera}
exec compile(source[start:end], 'centerViewportCamera', 'exec') in scope

cases = (
    ((90, 4770, 80.5), (90, -1350, 80.5)),  # unwrapped ring -> southern pole
    ((90, -6210, 80.5), (90, 1890, 80.5)),  # reverse pole jump
    ((36090, 90, 94), (90, 90, 80.5)),       # wrapped X and terrain height
    ((-1890, 90, 80.5), (90, 90, 94)),      # sea -> land
    ((90, 90, 80.5), (90, 90, 80.5)),       # already centered
)
for look, target in cases:
    for offset in ((170, -3490, 3402), (90, -1507, 979), (75, -800, 440)):
        camera = Camera(look, offset)
        scope['centerViewportCamera'](target)
        assert (camera.look.x, camera.look.y, camera.look.z) == target
        assert (camera.position.x-camera.look.x, camera.position.y-camera.look.y,
                camera.position.z-camera.look.z) == offset
        assert (camera.destination.x, camera.destination.y, camera.destination.z) == (
                camera.position.x, camera.position.y, camera.position.z)
        assert camera.translations == 1
        assert camera.released
print 'PASS Python 2.4: 15 camera jumps preserve camera/target offset and pan destination across ring seams, both poles and terrain heights; no zoom setter'
