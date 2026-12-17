# Baseline readiness (D1, not measured D5)

Prepare on the same ARM64 Linux machine as the prototype:

```
python3 benchmarks/prepare.py --fixtures .work/fixtures --output .work/baselines \
  --task-source .work/fixtures/task-01 \
  --harness-source .work/fixtures/harness-01
```

Explicit source paths override automatic discovery. Output must be new; it contains an OCI layout tar with separately reusable task/harness layers and a full materialized pair. Inputs are trusted fixture trees. No packages are downloaded or installed by this command.

OCI readiness smoke (dedicated owned namespace):

```
ns=baseline-readiness-$(date +%s)
sudo ctr namespaces create "$ns"
sudo ctr -n "$ns" images import .work/baselines/oci.tar
sudo ctr -n "$ns" run --rm --seccomp --cap-drop CAP_CHOWN --cap-drop CAP_DAC_OVERRIDE --cap-drop CAP_FSETID --cap-drop CAP_FOWNER --cap-drop CAP_MKNOD --cap-drop CAP_NET_RAW --cap-drop CAP_SETGID --cap-drop CAP_SETUID --cap-drop CAP_SETFCAP --cap-drop CAP_SETPCAP --cap-drop CAP_NET_BIND_SERVICE --cap-drop CAP_SYS_CHROOT --cap-drop CAP_KILL --cap-drop CAP_AUDIT_WRITE --user 65534:65534 \
  --memory-limit 268435456 --cpus 1 composition-baseline:fixture smoke
sudo ctr -n "$ns" images remove composition-baseline:fixture
sudo ctr namespaces remove "$ns"
```

Record actual commands/exit logs. Use the prototype's complete security profile for D5, including PID limits; the CLI smoke above is not that complete equivalence proof. Do not restart containerd or clear global caches. Import/unpack are preparation costs, not free launch work. Record cache state and snapshot reuse.

Full-pair baseline uses `fullpair` as an external root with the same OCI execution/security settings as the proposal. Measure materialization separately and disclose component cache reuse.

Dynamic baseline must begin with the same task userspace, mount the locked local wheel set and pip installer, and run pip `--no-index --no-deps --target /opt/harness/site-packages` before the exact workload with matching PYTHONPATH. Do not use an Internet install or compare against a warmed proposal. Dynamic execution wiring remains NOT RUN at D1 until a logged smoke is available.

D5 requires all four paths, five measured samples per declared cache condition, pass/fail output equality, raw failures, build/update bytes/count/time and launch/readiness/cleanup timing. No performance gain is assumed. Prepared inputs and a smoke are not comparative benchmark results.

When fixture `wheels/` exists, prepare.py also creates `dynamic/` and `dynamic-command.json`: the pinned pip installer and local wheels are present but harness packages are installed only by the launch command. Use that rootfs/argv with the same prototype OCI profile. It is a runnable baseline input; execution remains NOT RUN until logged.

Dynamic preparation includes only immutable bootstrap plugin/version inputs; launch copies them alongside the locally installed wheels into the same harness paths as the proposed baseline. Root preparation restores /work ownership65534 and /tmp mode1777 after copytree.
