# Project-0x56-evidence（中文）

> **NV_ERR_NOT_SUPPORTED**（0x56）—— 那个永远停不下来的错。

在 **AD106（RTX 4060 Ti）** 上，用**原版 NVIDIA Windows 驱动**跑 [kayfabe](https://github.com/reindertpelsma/kayfabe) 的现场记录。

kayfabe 是一个 QEMU 设备：让 guest 相信有一块 NVIDIA 显卡（虚拟 PCI 设备 + 伪造的 GSP），于是原版 NVIDIA 驱动能在 guest 里加载，而真卡留在 Linux 宿主上。它公开的 Windows gate PASS 名单里没有 AD106 —— 这个仓库就是「硬要试」之后发生的事。

英文版：[README.md](README.md)

## 状态（2026-12-20）

- Windows 10 19045 和 Windows 11 24H2，驱动 580.88（32.0.15.8088）—— 结果一样。
- 驱动能加载，GSP 握手能过，能到 `ProtectedRegionUp`。
- 之后 Windows 驱动会问 ~24 个没人应答的 RM 控制 → `GSP REFUSED fn76/0x… = 0x56` → `UnloadingGuestDriver` → `phase=Halted` → 设备管理器：**CM_PROB_FAILED_POST_START**。
- 靠 kayfabe 自带的实验开关 + 两处小补丁（见下），refusal 数一步步推着走：

```
基线                                        24
+ KF3_GFX_POOL_PROBE=1                     39
+ KF3_DISPLAY_CTRL_PROBE=1                 34
+ KF3_SW_RUNLIST_PROBE=1                   35
+ KF3_SW_RUNLIST_HOST_OWNED=1              34
+ 补丁：fn4 ALLOC_MEMORY -> NV_OK           37
+ 补丁：fn10 FREE -> NV_OK                  36
+ 答案：0x2080080b BIOS_GET_UEFI_SUPPORT    35
+ 答案：0x20801110 FIFO_CONFIG_CTXSW...      34
+ 答案文件：0x20800a3a echo                  34
+ 答案文件：0x20800a39 echo                  34
+ 答案文件：0x20800a37 echo                  33
+ 答案文件：0x0073011d echo                  32
+ 答案文件：0x00730285 echo                  31
```

- 现在 **33 条 refusal**，最后 = `0x0073011d`。
- 最新答案（0x20800a3a / 0x20800a39 / 0x20800a37，FECS trace WR offset 家族）在答案文件里。
- 工具：`tools/whack.py` —— scan / run / auto / report。
- 这不是 bug，也不是配置：这是一条**没实现的代码路径**。每条 refusal 都是 Windows 驱动会问、而 kayfabe 在这个 die 上从来没答过的控制。每答一个，驱动就继续问下一个。

## 这里有什么

| 文件 | 内容 |
|---|---|
| [`docs/KAYFABE-AD106-20261220.md`](docs/KAYFABE-AD106-20261220.md) | 现场记录（中文原文）：证据、试过什么、进展 |
| [`docs/refusals.md`](docs/refusals.md) | refusal 控制 ID 清单（按顺序，之前 / 之后） |
| [`patches/0001-sw-runlist-host-ad106-experiment.patch`](patches/0001-sw-runlist-host-ad106-experiment.patch) | `sw_runlist_host.rs` 的两段补丁 |
| [`README.md`](README.md) | English version |

## 开关

```
KF3_GFX_POOL_PROBE=1 KF3_DISPLAY_CTRL_PROBE=1 KF3_SW_RUNLIST_PROBE=1 KF3_SW_RUNLIST_HOST_OWNED=1
```

外加 `fb-mb=512`（512 MiB 显存折腾够了；一开始用的是 5120 —— 8GB 卡）。

## 补丁（摘要）

`crates/kf-rm/src/sw_runlist_host.rs` 的 `SwRunlistHostOwnedPolicy::respond()`：

- `RpcFunction::Other(4)`（`ALLOC_MEMORY`）→ `NV_OK`，空 body
- `RpcFunction::Free`（fn 10）→ `NV_OK`，空 body

都只在 Windows 身份声明之后（跟该 policy 其它部分一样）。`pmsr.rs` 已经会答 FBSR 的 fn4（SYSTEM MemoryList >1 page）；software-runlist 这条（64 字节前缀、pageCount 0、length 0x7000）落空了。

## 下一步

1. 答 `0x2080080b`（`BIOS_GET_UEFI_SUPPORT`；文档说 gop=on 时答案是 `PRESENCE_YES | IS_EFI_INIT_TRUE`）。
2. 继续 —— 下一个 refusal 一般就在后面。
3. 或者：等上游修 / 在真 AD106 Windows 机器上抓一份测量。

---

与 NVIDIA 无关。显然。


## 最新（2026-12-21 04:10）

- echo 答案把 refusal 清零了：**0 refusals**（answers.tsv 53 条）。
- 之后 GSP phase 走到 **Cold → ProtectedRegionUp → Booted → Running**（之前卡死在 ProtectedRegionUp）。
- 仍以 UnloadingGuestDriver → Halted 结束；Windows 仍报 **CM_PROB_FAILED_POST_START**。设备日志里没有 UNSERVICED / error / timeout —— 可能是某个 echo 的查询应答字段不对，被驱动静默判定失败。
- 工具：tools/harvest_headers.py（NVIDIA ctrl 头索引，1071 个 control）、tools/whack.py（scan/run/auto/report）、tools/gate.py（药监检）、KF3_AD106_ANSWERS 答案文件。


Upstream issue: https://github.com/reindertpelsma/kayfabe/issues/627
