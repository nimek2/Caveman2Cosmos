# FPK RAM Cache and the BtS FPK reader

The memory option targets the original x86 Beyond the Sword 3.19 executable
(SHA-256 `90dbdbdcbd6c631c9d575881d0241d9a2012b1a5957bacbe68212745da22174e`).
This stage concerns art delivery to Gamebryo. It requires no change to Direct3D.

## Loader inspection

The file catalogue opens archives before BUG initializes. In a private Sunlight
load, five C2C archives occupied 941,885,296 bytes of file content in full
mapped views. Four base-game archives had their own separate views. The
`DisablePAKMemoryMapping = 1` control still had all five mapped during this
load. Inspect the actual views when comparing profiles.

The following addresses use the verified executable's preferred base 0x400000.

* 0x685E1B opens the archive. 0x688E60 creates a mapping and requests a view
  with length zero, covering the file. 0x685F60 reads the index and removes
  the temporary file buffer. Entry size and offset live at +0x14 and +0x18.
* 0x687050 resolves entries through the search catalogues at 0xBE29D0 and
  0xBE29D4. 0x68E260 looks up the archive owner in the catalogue's list
  (sentinel at +0x54). Each owner has a critical section at +4 and a file
  object at +0x1C.
* 0x40FF50 tests the owner's mapping. 0x40FE00, 0x40FE70 and 0x40FEC0 can
  expose raw pointers while mapped. Changing just the base pointer to point
  into a moving view would invalidate such pointers.
* 0x686220 serializes entry reads with the owner lock, clamps the read,
  seeks to entry offset plus cursor and copies to the caller's buffer.
  For unmapped files the file object delegates to its buffer at +0x18 via
  seek (0x689191) and read (0x688FF0). 0x688B91 flushes and destroys that
  buffer when closing. The original file handle remains owned by the engine.

## Cache settings

**FPK RAM Cache** is enabled by default on the BUG General tab.
Restart the game after changing it. During global initialization the DLL reads
the saved value of `FPKRAMCache` in the `Main` section of the mod's
`UserSettings\BUG Main Interface.ini`, using the same location as SystemPaths.py.
An explicit true value starts the cache after file catalogue creation, before
XML loading and renderer initialization. Missing or unrecognized settings wait
for BUG. Its regular startup callback still handles first runs, retries an empty
catalogue and detaches the cache if BUG reports the option disabled.
The cache uses Windows system memory and the existing
Gamebryo renderer. No D3D12 device, rendering worker or asset conversion is
required. The original archives are still required on disk.

The DLL checks the image base, FPK code signatures, catalogue layout and
archive and stream vtables. It processes up to 16 C2C archives first, then
the four base game paths `..\assets\assets0.fpk` through `..\assets\assets3.fpk`
(case insensitive). It copies each eligible archive into an anonymous Windows
section, then releases the original view and installs a stream buffer.
Each buffer keeps at most one 4 MiB view. Reads spanning a window boundary
copy the chunks into the caller's destination. Archives that cannot be
copied stay mapped. If a read cannot map a window, it can fall back to the
original file handle.

The initial opening and indexing of the archives still requires the original
views. Early release prevents those views from overlapping later startup
allocations. Decoded meshes, textures, animation state and scene objects
remain under the engine's control. The five C2C archives require 898.25 MiB
of system commit. The four base archives add 326.36 MiB of commit and use
at most 16 MiB of views, freeing about 310.36 MiB more x86 address space.
Windows can page this memory out under pressure.

## Sunlight test on Windows (original five-archive cache)

* Save SHA-256 `0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`,
  turn 3622, player 0, RNG seeds 435088877 and 3013103082. Use a fresh private
  profile for each launch, with graphical paging and a 40 x 26 dynamic
  viewport enabled. Set both preload distances to 4. Use windowed native
  Direct3D 9 at 1280 x 800.
* Navigate to (130,43) on the 144 x 96 map. After settling for 5 seconds,
  translate the camera one plot per step, 36 east, 36 west, 12 north and
  12 south. Request the next step at the first game update after 120 ms.
  Wait 2 seconds between directions and 5 seconds between laps. Repeat
  once, checking camera and viewport coordinates before each movement.
  Check turn, RNG seeds and player during the run. Do not advance a turn.
* Sample the process from outside at approximately 0.45 s intervals.
  Count occupied address space as committed plus reserved regions.
  Compare the last sample before moving with the settled endpoint.
  Inspect the archive objects, process read counters and process hard
  faults over the same interval.
* In a separate native D3D9 timing probe, timestamp entry and return of
  Present with QPC. Record in memory, then read out the timestamps at
  completion. The probe forwards to the system device. It is absent from
  the mod DLL. Report intervals between successful Present returns while
  the game is in the foreground. This measures application frame pacing,
  not monitor scanout or GPU execution time.
* For the moving sample, count complete intervals from the first step of
  each direction to one second after its last step. This includes delayed
  redraws and excludes intervals spanning a scheduled pause. The full
  route also counts the gaps between directions. Use nearest-rank
  percentiles. Compare the two laps per run on the same save, with a
  fresh process each time.

The x86 build passed the VC71 caller and DLL load/unload checks. A separate
x86 reader check compared all 941,885,296 bytes to the five original
archives and tested 220 window crossings, invalid seeks, short EOF reads,
shutdown and the resumed native file position. The game harness ended the
private processes after sampling. It did not exercise a full menu exit.

### Option comparison

Release DLL SHA-256
`ab08abbf2580493ee80f9eded091002cf6562bb81a457cc1577eb2dfbf9a50a8`.
Run order was off, on, on, off. Averages weight the two launches per
setting equally. The two individual measurements are shown in run order
within each setting. All four runs matched on camera coordinates, final
viewport, RNG, turn, player and the 62 batches of strips. At sample 120
of the first RAM run, one horizontal batch completed a step later,
with viewport X at 128 instead of 130. The next sample matched again.
The other three runs matched on all 193 samples.

| Sunlight | Off | On | Mean change per run |
| --- | ---: | ---: | ---: |
| Occupied x86 VA after settling, MiB | 2942.5 / 2942.5 | 2064.5 / 2096.4 | -862.0 (-29.3%) |
| Peak occupied VA on route, MiB | 2946.2 / 2946.2 | 2068.3 / 2096.4 | -863.9 (-29.3%) |
| Free x86 VA at end, MiB | 1153.5 / 1153.5 | 2031.5 / 1999.6 | +862.0 (+74.7%) |
| Largest free region at end, MiB | 1122.7 / 1120.3 | 1805.2 / 1805.2 | +683.7 (+61.0%) |
| Mapped commit in process, MiB | 1263.1 / 1263.1 | 384.9 / 384.9 | -878.3 (-69.5%) |
| Process private commit, MiB | 1268.5 / 1268.8 | 1261.4 / 1264.8 | -5.6 (-0.4%) |
| Process working set, MiB | 1320.8 / 1321.8 | 1188.6 / 1192.0 | -131.0 (-9.9%) |
| Process logical read bytes on route | 0 / 0 | 0 / 0 | 0 |
| Process hard faults on route | 2 / 2 | 2 / 2 | 0 |
| Horizontal batches (52), ms | 922.0 / 927.5 | 949.6 / 948.2 | +24.1 (+2.6%) |
| Vertical batches (10), ms | 1981.9 / 2018.7 | 2029.6 / 2054.0 | +41.5 (+2.1%) |
| All batches, ms | 2903.9 / 2946.1 | 2979.2 / 3002.1 | +65.7 (+2.2%) |
| Moving intervals counted | 2772 / 2736 | 2913 / 2888 | +146.5 (+5.3%) |
| Moving median, ms | 10.33 / 10.33 | 10.31 / 10.32 | -0.02 (-0.2%) |
| Moving p95, ms | 46.45 / 44.25 | 42.16 / 42.91 | -2.82 (-6.2%) |
| Moving p99, ms | 240.12 / 239.56 | 238.04 / 237.82 | -1.91 (-0.8%) |
| Moving intervals over 100 ms | 101 / 103 | 89 / 96 | -9.5 (-9.3%) |
| Moving intervals over 250 ms | 20 / 17 | 16 / 12 | -4.5 (-24.3%) |
| Longest moving interval, ms | 455.5 / 467.9 | 555.9 / 480.7 | +56.6 (+12.2%) |
| Full route intervals over 250 ms | 23 / 17 | 16 / 12 | -6 (-30%) |
| Longest full route interval, ms | 976.0 / 467.9 | 555.9 / 480.7 | -203.7 (-28.2%) |

The five original views were replaced by 20 MiB of active views. The second
RAM run had about 31 MiB more reserved space than the controls. This
accounts for most of the gap between mapped and net savings. The process
working set excludes the unmapped part of the store. No measurement here
establishes a reduction in total machine RAM use or a new MAF threshold.

Each run made 31 shifts and reported 4,056 horizontal and 1,200 vertical
plot rebuilds. The built-in batch timer covers rollAxis and queuing graphics.
The plot counts use the viewport's accounting for strips and deferred
seams. No rebuild work was eliminated. Vertical movement consumed about
68% of batch time. The last southward step repeatedly stalled for roughly
450-480 ms. The worst moving interval with RAM included 495 ms inside
Present. The 976 ms outlier with the option off crossed a planned pause.
With only two launches per setting, these numbers support a memory gain
and show persistent hitches. They do not establish a speedup.

There were no explicit process read calls on either route with the release
DLL. The two hard faults per run were not attributed to specific files.
This does not rule out disk traffic from paging or other sources.

### File access control

A separate diagnostic DLL counted calls, bytes, new window mappings and
elapsed QPC ticks inside the read method. It also provided a control that
detached the original views and forced every read through the original
file handle. Both runs used the same diagnostic DLL and camera path.
File reads can hit the Windows file cache.

| During the route | Forced file access | RAM |
| --- | ---: | ---: |
| Read requests | 162,735 | 167,494 |
| Bytes requested | 13,941,075 | 14,386,211 |
| Calls to ReadFile for C2C archives | 162,735 | 0 |
| Process read bytes | 13,941,075 | 0 |
| Time inside read, including window maintenance | 285.05 ms | 15.95 ms |
| Mean time per read | 1.752 us | 0.095 us |
| Setup before play | 1.20 ms | 1,364.09 ms |

RAM avoided 162,735 file calls (100%) and used 269.11 ms less time in
read (94.4%) on this trace. It handled 2.9% more calls, so compare the
per-call cost as well (94.6% lower). The 169 new window maps took 0.676 ms
inside the RAM total. The setup cost exceeded this route's read-time
savings by about 1,094 ms. Including load and the route, the RAM adapter
served 1,135,368 requests with zero fallbacks. These timings compare two
unmapped stream implementations. The stock loader uses full views and
does not pay a file call per request.
