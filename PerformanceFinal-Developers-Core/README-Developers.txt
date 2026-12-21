performanceFinal Developers - 6098e13e66953810d79e7e8364c43768ded023d1
Install Players over complete ORIGINAL SVN r11689 to play.

Source contains the exact committed C++ sources, headers, build tools and tests.
Sources/lib includes the legacy Xerces archive checked by the build recipe;
unused legacy PDB/IDE files and personal AGENTS instructions are omitted.
The matching final PDB is supplied in Symbols, possibly in a separate ZIP.

Build from Source with Python 3.10+, pinned LLVM 23.1.6, the C2C VC71/SDK6/
Python2.4/Boost dependency bundle, modern MSVC/UCRT x86 import libraries and
Xerces-C 3.1.1 source. External compiler/SDK dependencies are not bundled.
See Source/Tools/Clang/README.md. Preserve the legacy STL/CRT and Python ABI.

python ../BuildRelease.py --llvm-bin C:/LLVM23/bin --deps C:/C2C/Build/deps --msvc-lib C:/Dependencies/MSVC/lib/x86 --ucrt-lib C:/Dependencies/UCRT/x86 --xerces-source C:/Dependencies/xerces-c-3.1.1 --output ../Output --jobs 2

Configuration: x86 O2/SSE2, Full LTO, no PGO; no private source changes.
The release wrapper adds /FI Sources/CvGameAI.h for the unity containing
CvPropertySource.cpp, to resolve its missing complete-type include.
BuildRelease.py is supplied beside Source; run it from Source as above.
Patches/performanceFinal-against-SVN-r11689-Sources.patch is a SOURCE-ONLY review
patch against source-equivalent Git dab4823fe466f3140df55de2ed2991d01dd9d7dc.
It includes upstream/master changes too. It is not an asset installer.
Use complete Source to build; use Players for the complete runtime overlay.
Build-Identity and Source-hashes identify the supplied DLL, PDB and sources.
Verification records the actual tests; no fresh performance gain is claimed.
