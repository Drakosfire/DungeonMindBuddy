Build from the reviewed Git archive of deploy/precision and src/rules_precision
with docker build -f deploy/precision/Dockerfile. Keep all data out of the build.
Mount only inputs.json, the two reviewed vector files and mpnet and ettin
in a read-only /bundle volume. Use no network, a read-only root, tmpfs /tmp,
no capabilities, no new privileges, 1.5 CPU and 2560 MiB. Bind only the Buddy
artifacts/precision-l-521 directory (10001, mode 0700) at /run/precision.
Buddy needs a matching inputs.json in that directory. Never mount World data.
Check the startup walk probe and a synthetic question over precision.sock
before activating Buddy. Roll Buddy back first, then stop the worker.
