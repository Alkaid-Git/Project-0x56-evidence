# Follow-up comment for kayfabe#627 (if the repo is not made public)

Post at: https://github.com/reindertpelsma/kayfabe/issues/627

---

Sorry — the evidence repo was private when I posted the link, so it gave 403. (It is now public: https://github.com/Alkaid-Git/Project-0x56-evidence — the link should work.)

If not, here is the short version of what is in it:

- setup: Windows 11 24H2 (26100), driver 580.88 (32.0.15.8088), guest-driver=580.65.06, fb-mb=512, display=on
- flags: KF3_GFX_POOL_PROBE=1 KF3_DISPLAY_CTRL_PROBE=1 KF3_SW_RUNLIST_PROBE=1 KF3_SW_RUNLIST_HOST_OWNED=1
- patches to crates/kf-rm/src/sw_runlist_host.rs (SwRunlistHostOwnedPolicy::respond, identity-gated): RpcFunction::Other(4) (ALLOC_MEMORY) and RpcFunction::Free -> NV_OK, empty body
- answered 0x2080080b (BIOS_GET_UEFI_SUPPORT, flags 0x9) and 0x20801110 (FIFO_CONFIG_CTXSW_TIMEOUT)
- 53-row answers table via env KF3_AD106_ANSWERS (TSV: cmd, size, echo|hex), mostly echo
- result: 24 -> 0 GSP refusals; phase Cold -> ProtectedRegionUp -> Booted -> Running; then 0x20800afe bInit=0 (de-init) -> UnloadingGuestDriver -> Suspended -> Halted; Windows CM_PROB_FAILED_POST_START (Code 43)
- no UNSERVICED / error / timeout in the log; no assert; no NVCD crash dump in an 8 GB guest-RAM dump
- tried without change: fb-mb 512 vs 5120, vga none, display=off (4 refusals), FECS bEnable=TRUE, auto-logon desktop, KF3_GSS_NATIVE=1, host-true 0x2080a028 + 0x2080a026 from kf-ctl-probe; zero-fill ablation: only 0x2080a028 reacts (zero -> asks 0x2080a026)
