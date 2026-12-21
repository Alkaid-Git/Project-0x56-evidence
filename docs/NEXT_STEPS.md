# Next steps: where to go after 0 refusals → Running → teardown

State at the end of the 12:05–13:55 window: 0 refusals (53 echo answers), GSP phase Cold → ProtectedRegionUp → Booted → Running →
then the driver de-inits (0x20800afe bInit=0) → UnloadingGuestDriver → Halted; Windows: CM_PROB_FAILED_POST_START (Code 43).

## What is already excluded (measured)

- `vga: none` (no QEMU stdvga) — no change
- `display=off` — 4 refusals (0x5080 NV50_DEFERRED_API_CLASS) → worse
- FECS `GET_FECS_TRACE_HW_ENABLE` bEnable=TRUE — no change
- `0x20802806` measured value 0 instead of echo — no change (when driver is 580.88)
- AutoAdminLogon / signed-in desktop — no change
- 8GB guest RAM dump: no NVCD crash dump, no runtime assert text (NVCD bytes are only in driver code)
- Windows event logs: no NVIDIA error events; only PnP 1011 'configuration failed, device deleted' per boot

## What to try next (in order)

1. **Ablate the 53 answers** — for each answered control, change `echo` → `hex` zero (size from the RMCTL log line)
   and boot; note whether (refusals, last_refusal, running?) changes. Automate with whack.py (≈1.5 min per boot).
   The one whose value matters is the current suspect.
2. **Align the post-Running RmControl sequence with the Linux source** (`/tmp/ogkm`, 145M shallow clone):
   `memmgrStateInitLocked_IMPL` (mem_mgr.c:718) calls `gpuCreateRusdMemory_HAL` at :847, then
   `_memmgrInitRUSDHeapSize` / `_memmgrAllocInternalClientObjects` / `memmgrCommitUnprotectedVidmemSegments_HAL`;
   after that 288 RmControls happen in our log before the de-init. Find which call site is the last one reached.
3. **Find the RM assert journal in the RAM dump** — `RmRC2SwRmAssert3_RECORD` (168 B × 24 slots, `rmcd.h:245`,
   `journal.c:2800`). No NVCD dump was found by signature, so a structural search is needed.
4. **True values for query replies** — from NVIDIA headers (we have 1071 controls indexed), `measured_constants.tsv`
   (only 0x20802806 matched), or a real AD106 Windows capture.
5. **Ask upstream** — with this exact state (0 refusals, Running, 0x20800afe de-init, Code 43) and the logs.

## Warning from this window

- Windows Update reinstalled 610.88 (oem6.inf) during a 4h gap, which made the flow stall at Booted/ProtectedRegionUp
  with odd frts_offset values (0x15380000 / 0xa920000 / 0xfffffec0000). Deleting oem6 made Windows fall back to
  580.88 (oem2.inf) and the baseline returned. wuauserv is now stopped+disabled (NoAutoUpdate=1).
- **Always check** `Get-PnpDeviceProperty ... DEVPKEY_Device_DriverVersion` == 32.0.15.8088 / `oem2.inf` before an experiment.
