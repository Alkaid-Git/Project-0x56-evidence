# The refusals, in order

From the last `win11-kf` boot (2026-12-20): Windows 11 24H2 (26100), NVIDIA 580.88, kayfabe guest-driver 580.65.06, AD106.

## Base — no probes (24)

```
1. 0x20800a87
2. 0x20800afe
3. 0x20800aff
4. 0x20800aaf
5. 0x00800292
6. 0x20800a80
7. 0x20802a0f
8. 0x2080017e
9. 0x20800a30
10. 0x20800a2e
11. 0x20800b03
12. 0x20800b05
13. 0x20800a3f
14. 0x2080012b
15. 0x2080013f
16. 0x20809004
17. 0x00801306
18. 0x20810108
19. 0x20800ab8
20. 0x20800173
21. 0x20802a12
22. 0x20800160
23. 0x2080012f
24. 0x2080121f
```

## After the 4 probe flags + the fn4/fn10 patch (36; last one is the blocker)

| # | control | note |
|---|---|---|
| 1 | `0x20800a87` | already in base |
| 2 | `0x20800afe` | already in base; AD106-only vs AD102 PASS |
| 3 | `0x20800aff` | already in base; AD106-only vs AD102 PASS |
| 4 | `0x20800aaf` | already in base; AD106-only vs AD102 PASS |
| 5 | `0x00800292` | already in base; AD106-only vs AD102 PASS |
| 6 | `0x20800a80` | already in base |
| 7 | `0x20802a0f` | already in base |
| 8 | `0x2080017e` | already in base |
| 9 | `0x20800a30` | already in base |
| 10 | `0x20800a2e` | already in base |
| 11 | `0x20800b03` | already in base |
| 12 | `0x20800b05` | already in base |
| 13 | `0x20800a3f` | already in base |
| 14 | `0x2080012b` | already in base |
| 15 | `0x2080013f` | already in base |
| 16 | `0x20809004` | already in base; AD106-only vs AD102 PASS |
| 17 | `0x00801306` | already in base; AD106-only vs AD102 PASS |
| 18 | `0x20810108` | already in base; AD106-only vs AD102 PASS |
| 19 | `0x20800ab8` | already in base; AD106-only vs AD102 PASS |
| 20 | `0x20800173` | already in base; AD106-only vs AD102 PASS |
| 21 | `0x20802a12` | already in base; AD106-only vs AD102 PASS |
| 22 | `0x20800160` | already in base; AD106-only vs AD102 PASS |
| 23 | `0x2080012f` | already in base; AD106-only vs AD102 PASS |
| 24 | `0x20802806` | already in base |
| 25 | `0x2080205b` | new after probes |
| 26 | `0x2080a060` | new after probes |
| 27 | `0x20802068` | new after probes |
| 28 | `0x00800106` | new after probes |
| 29 | `0x2080a801` | new after probes |
| 30 | `0x2080a02f` | new after probes |
| 31 | `0x208081ea` | new after probes |
| 32 | `0x00730285` | new after probes |
| 33 | `0x0073011d` | new after probes |
| 34 | `0x20800a3a` | new after probes |
| 35 | `0x20801110` | new after probes |
| 36 | `0x2080080b` | **blocker — BIOS_GET_UEFI_SUPPORT, not claimed** |

## Notes

- AD102 Windows PASS also refused 11 of the base 24 (`0x20800a87 0x20800a80 0x20802a0f 0x2080017e 0x20800a30 0x20800a2e 0x20800b03 0x20800b05 0x20800a3f 0x2080012b 0x2080013f`), so those are not fatal.
- The 13 AD106-only refusals of the base run: `0x00800292` `0x00801306` `0x2080012f` `0x20800160` `0x20800173` `0x20800aaf` `0x20800ab8` `0x20800afe` `0x20800aff` `0x2080121f` `0x20802a12` `0x20809004` `0x20810108`
- Comparison log: <https://logs.kayfabe.dev/vast-45609920707-1-0/log.txt> (AD102, Windows gate PASS, 2026-11-25).

## The ladder

| step | refusals |
|---|---|
| base | 24 |
| `KF3_GFX_POOL_PROBE=1` | 39 |
| `+ KF3_DISPLAY_CTRL_PROBE=1` | 34 |
| `+ KF3_SW_RUNLIST_PROBE=1` | 35 |
| `+ KF3_SW_RUNLIST_HOST_OWNED=1` | 34 |
| `+ fn4 ALLOC_MEMORY → NV_OK` | 37 |
| `+ fn10 FREE → NV_OK` | 36 |

## Latest (2026-12-21 01:15)

After the UEFI + CTXSW answers and the answers-file echoes (0x20800a3a, 0x20800a39, 0x20800a37):

- **33 refusals, last = `0x0073011d`**
- tail: `0x2080a060 0x20802068 0x00800106 0x2080a801 0x2080a02f 0x208081ea 0x00730285 0x0073011d`
- answers.tsv: `0x20800a3a 0 echo`, `0x20800a39 0 echo`, `0x20800a37 0 echo`

## Latest (2026-12-21 01:25)

- **31 refusals, last = 0x208081ea**
- answers.tsv: 0x20800a3a, 0x20800a39, 0x20800a37, 0x0073011d, 0x00730285 (all echo)


## Latest (2026-12-21 02:10)

- **16 refusals, last = 0x2080a028**
- 0x20800a87 0x20800afe 0x20800aff 0x20800aaf 0x00800292 0x20800a80 0x20802a0f 0x2080017e 0x20800a30 0x20800a2e 0x20800b03 0x20800b05 0x20800a3f 0x2080012b 0x2080013f 0x2080a028

## Latest (2026-12-21 02:35)

- **8 refusals, last = 0x2080017e**
- 0x20800a87 0x20800afe 0x20800aff 0x20800aaf 0x00800292 0x20800a80 0x20802a0f 0x2080017e

## Latest (2026-12-21 03:00)

- **2 refusals, last = 0x20800afe**
- 0x20800a87 0x20800afe

## New wave (2026-12-21 03:15)

- after clearing the original 24: **6 refusals**
- 0x20802609 0x20803039 0x20802a0e 0x20800aab 0x20800a93 0x20800a5f (last 0x20800a5f)

## Latest (2026-12-21 03:40)

- **3 refusals, last = 0x20800ac8**
- 0x20802609 0x20800ac7 0x20800ac8

## ZERO (2026-12-21 03:45)

- **0 refusals** after 0x20802609 echo — but the device still Halts (CM_PROB_FAILED_POST_START).
- The echo answers reached zero; now some echoed query answer is likely silently invalid.

## Exp: vga none (04:10)

- vga=none with all 53 answers: same result (0 refusals, Booted/Running, still FAILED_POST_START). vga std not the cause; restored.
