# Upstream issue — POSTED

**Posted:** https://github.com/reindertpelsma/kayfabe/issues/627

(Original draft text below.)

**Target:** https://github.com/reindertpelsma/kayfabe/issues/new

**Title:** `AD106 (RTX 4060 Ti) + Windows 580.88: GSP reaches Running with 0 refusals, then the driver de-inits and unloads (Code 43)`

---

On an AD106 (RTX 4060 Ti) with Windows 11 24H2 (26100) and NVIDIA 580.88, clearing all GSP refusals (24 → 0) lets the driver reach GSP phase `Running`, but it then de-inits and unloads and Windows reports `CM_PROB_FAILED_POST_START` (Code 43). We cannot tell yet what check fails after `Running`, or whether AD106 has ever been run on Windows.

## Environment

- host: Linux, NVIDIA 595.91.07 (open), RTX 4060 Ti 8 GB (AD106)
- guest: Windows 11 24H2 (26100), driver 580.88 (32.0.15.8088), `guest-driver=580.65.06`
- flags: `KF3_GFX_POOL_PROBE=1 KF3_DISPLAY_CTRL_PROBE=1 KF3_SW_RUNLIST_PROBE=1 KF3_SW_RUNLIST_HOST_OWNED=1`
- `fb-mb=512` (5120 gives the same result), `display=on`

## What we see

Phase goes `Cold → ProtectedRegionUp → Booted → Running`; after `Running` there are 88 answered controls and ~300 RmControl calls, then:

```
kf3: GSP phase Booted -> Running
kf-rm: AD106 ANSWER (file) 0x20800a91  (NVLINK_RESET_LINKS)
kf-rm: FECS-TRACE GET_FECS_TRACE_HW_ENABLE 0x20800a38: NV_OK bEnable=NV_FALSE
kayfabe: HELD-REPLY fn=UpdateBarPde ... HELD-REPLY-POSTED
kf-rm: AD106 ANSWER (file) 0x20800afe: NV_OK  (bInit=0 -> de-init)
kf3: GSP rpc UnloadingGuestDriver
kf3: GSP phase Running -> Suspending -> Halted
```

The Windows device is `CM_PROB_FAILED_POST_START`. The device log has no UNSERVICED and no error/timeout line; there is no assert and no NVCD crash dump in an 8 GB guest-RAM dump.

## What we changed to get from 24 to 0 refusals

- `crates/kf-rm/src/sw_runlist_host.rs` (`SwRunlistHostOwnedPolicy::respond`, identity-gated): `RpcFunction::Other(4)` (ALLOC_MEMORY) and `RpcFunction::Free` → NV_OK, empty body. (pmsr answers fn4 for an FBSR MemoryList >1 page; the software-runlist one fell through.)
- answered `0x2080080b` BIOS_GET_UEFI_SUPPORT (flags 0x9) and `0x20801110` FIFO_CONFIG_CTXSW_TIMEOUT
- an answers table via env `KF3_AD106_ANSWERS` (TSV: cmd, size, echo|hex) — 53 rows, mostly echo

## Tried without changing the outcome

`fb-mb` 512 vs 5120 · `vga: none` · `display=off` (→ 4 refusals, 0x5080) · FECS `GET_FECS_TRACE_HW_ENABLE` bEnable=TRUE · auto-logon / signed-in desktop · `KF3_GSS_NATIVE=1` (host answers 3 of the 7 GSS controls) · host-true `0x2080a028` (2 domains) + `0x2080a026` via `kf-ctl-probe` · ablation: zero-fill of 52/53 answers has no effect; `0x2080a028` zero-fill → driver asks `0x2080a026` (echo → baseline again)

## Evidence

https://github.com/Alkaid-Git/Project-0x56-evidence — `docs/KAYFABE-AD106-20261220.md`, `docs/ANALYSIS.md`, `docs/NEXT_STEPS.md`, `docs/refusals.md`, patches, `tools/whack.py`

## Questions

1. Has AD106 ever been run on Windows? The FAQ PASS list has no AD106 and the die coverage says Windows not run; PR #334 mentions an AD106 Windows gate PASS — is there a trace for that?
2. Is there a detailed Windows PASS device log (kf3 lines with phase / RmControl) to diff against? The public AD102 log at logs.kayfabe.dev/vast-45609920707-1-0/log.txt has only summary-level Windows lines.
3. `guest-driver=580.65.06` is paired with a 580.88 driver here. Any known AD106-relevant ABI gap?
4. Any hint which check could still fail after `Running` with 0 refusals?
