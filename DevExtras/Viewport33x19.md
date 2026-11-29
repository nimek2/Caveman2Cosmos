# Viewport 33x19

Default viewport 33x19 with the committed rolling behavior: horizontal margin12, vertical margin6, shifts4/4, unchanged wrap functions and 40x26 storage capacity. Ring coordinate moduli follow the33x19 startup configuration; clipped-Y shifts use the active height. Runtime resizing between supported sizes is not introduced.

Validated on the original C2C/performanceFinal Sunlight T3622 save SHA256 0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c, display2 3440x1440, graphical paging OFF. Native audit:627 bijective slots, rolling X/Y active, gameplay/terrain/RNG unchanged. Normal camera4 fields/s p95=53.1ms; fast20 fields/s p95=170.4ms (frame callbacks, not DX Present). Six far minimap switches median1.164s; real mouse click0.691s. Report: Build/Viewport33x19Committed_2026-11-29/Report.md. No benchmark hooks are committed.
