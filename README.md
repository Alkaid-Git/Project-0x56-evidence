# Project-0x56-evidence

> **NV_ERR_NOT_SUPPORTED** (0x56) — the error that never stops coming.

Field notes from trying to make [kayfabe](https://github.com/reindertpelsma/kayfabe) work with a **stock NVIDIA Windows driver on an AD106 (RTX 4060 Ti)**.

中文版：[README.zh-CN.md](README.zh-CN.md)

kayfabe is a QEMU device that makes a guest believe in an NVIDIA GPU: an emulated PCI device plus a faked GSP, so a stock NVIDIA driver loads in the guest while the real card stays on the Linux host. Its measured Windows gate PASS list has no AD106 — this repo is what happened when we tried anyway.

## Status (2026-12-20)

- Windows 10 19045 and Windows 11 24H2, driver 580.88 (32.0.15.8088) — same result.
- The driver loads, the GSP handshake happens, `ProtectedRegionUp` is reached.
- Then the Windows driver asks ~24 RM controls nobody answers → `GSP REFUSED fn76/0x… = 0x56` → `UnloadingGuestDriver` → `phase=Halted` → Device Manager: **CM_PROB_FAILED_POST_START**.
- With kayfabe's own experimental flags and two small patches (below) the refusal count moved:

```
base                                        24
+ KF3_GFX_POOL_PROBE=1                     39
+ KF3_DISPLAY_CTRL_PROBE=1                 34
+ KF3_SW_RUNLIST_PROBE=1                   35
+ KF3_SW_RUNLIST_HOST_OWNED=1              34
+ patch: fn4 ALLOC_MEMORY -> NV_OK         37
+ patch: fn10 FREE -> NV_OK                36
+ answer: 0x2080080b BIOS_GET_UEFI_SUPPORT   35
+ answer: 0x20801110 FIFO_CONFIG_CTXSW...     34
+ answers file: 0x20800a3a echo               34
+ answers file: 0x20800a39 echo               34
+ answers file: 0x20800a37 echo               33
+ answers file: 0x0073011d echo               32
+ answers file: 0x00730285 echo               31
```

- Now at **33 refusals**, last = `0x0073011d`.
- The latest answers (0x20800a3a / 0x20800a39 / 0x20800a37, FECS-trace WR-offset family) are in the answers file.
- Tools: `tools/whack.py` — scan / run / auto / report (see below).
- This is not a bug and not a config knob: it is an **unimplemented code path**. Every refusal is a control the Windows driver asks that kayfabe has never answered for this die. Every answer we add lets the driver ask the next one.

## What is here

| file | what |
|---|---|
| [`docs/KAYFABE-AD106-20261220.md`](docs/KAYFABE-AD106-20261220.md) | the field log (Chinese): evidence, what was tried, the progression |
| [`docs/refusals.md`](docs/refusals.md) | refused control IDs, in order, before/after |
| [`patches/0001-sw-runlist-host-ad106-experiment.patch`](patches/0001-sw-runlist-host-ad106-experiment.patch) | the two `sw_runlist_host.rs` hunks |

## The flags

```
KF3_GFX_POOL_PROBE=1 KF3_DISPLAY_CTRL_PROBE=1 KF3_SW_RUNLIST_PROBE=1 KF3_SW_RUNLIST_HOST_OWNED=1
```

plus `fb-mb=512` (512 MiB of VRAM is plenty for poking; 5120 was what we first used — 8 GB card).

## The patch (summary)

`crates/kf-rm/src/sw_runlist_host.rs`, `SwRunlistHostOwnedPolicy::respond()`:

- `RpcFunction::Other(4)` (`ALLOC_MEMORY`) → `NV_OK`, empty body
- `RpcFunction::Free` (fn 10) → `NV_OK`, empty body

Both only when the Windows identity has been declared (as the rest of that policy already requires). `pmsr.rs` already answers fn4 for an FBSR SYSTEM MemoryList of >1 page; the software-runlist one (64-byte prefix, pageCount 0, length 0x7000) fell through.

## What would be next

1. Answer `0x2080080b` (`BIOS_GET_UEFI_SUPPORT`; docs say with `gop=on` the answer is `PRESENCE_YES | IS_EFI_INIT_TRUE`).
2. Keep going — the next refusal is usually right behind it.
3. Or: an upstream fix, or a proper capture on real AD106 Windows hardware.

---

Not affiliated with NVIDIA. Obviously.


## Latest (2026-12-21 04:10)

- The echo answers cleared **every** refusal: **0 refusals** (53 answers in answers.tsv).
- After that the GSP phase went **Cold → ProtectedRegionUp → Booted → Running** (before that the flow died at ProtectedRegionUp).
- It still ends with UnloadingGuestDriver → Halted, and Windows still reports **CM_PROB_FAILED_POST_START**. No UNSERVICED / error / timeout in the device log — likely an echoed query answer is silently invalid.
- Tooling: tools/harvest_headers.py (NVIDIA ctrl header index: 1071 controls), tools/whack.py (scan/run/auto/report), tools/gate.py (the review check), and the KF3_AD106_ANSWERS answers file.


Upstream issue: https://github.com/reindertpelsma/kayfabe/issues/627
