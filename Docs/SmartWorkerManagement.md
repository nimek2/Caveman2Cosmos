# Smart Worker Management

Enable **Smart Task Management** in General → Misc. This also enables [garrison and transport assignments](SmartAI.md). Default off. It is sampled at the next world turn in single-player on Earth. The option excludes humans including their automated units, NPCs, cargo and automated groups. It has its own indexes and works without switches 1 to 7.

The first request classifies plots by owner and purpose. Workers share road, improvement-yield road, irrigation, resource connection, land bonus, sea bonus and fort candidates. Lost improvements and roads return through the ordinary city, resource and road logic. This does not issue a special repair order or add calls to previously unused AI roles. Neutral locations require discovery. Searches visit sectors in expanding rings starting within two plots. They continue farther if no local job succeeds. See [local searches and two-way assignment](SmartAI.md#local-searches-and-two-way-assignment) for the shared policy. Owner, improvement, bonus, route, working city and radius changes mark individual entries for refresh. Search snapshots contain IDs and survive mission callbacks.

City assignments reuse a ranked list until the next round or a best-build refresh. Workers try city plots by distance, with the city build value breaking ties. Each candidate still requires a valid build, available worker capacity and an actual path to that candidate. Existing mission reservations coordinate workers. The option can change targets, stacking and random draws. It does not change how fast improvements are built. Loading, changing maps or disabling clears transient data.

Run from the checkout with Python 3 and g++.

~~~sh
python -B Test/SmartWorkerManagement/test.py
python -B Test/SmartWorkerManagement/test.py Test.CivBeyondSwordSave
~~~

The optional Sunlight test uses the original post 28 save. One query per AI role record, with a single area and full discovery for the fixture, returns 125,208 road and 56,552 connection candidates for 374 land workers and 92,002 resource candidates for 252 sea workers. These are candidate counts before the local search. Full scans would visit 5,170,176, 5,170,176 and 3,483,648 tiles respectively. Smart Map Processing already filters these searches when enabled. The counts cannot be added to its savings. Tests cover real scheduling code and city assignment with stub game objects. A full Windows test should compare time, completed jobs, idle workers and unconnected resources over repeated runs from the same position.
