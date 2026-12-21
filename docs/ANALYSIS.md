# 论证：refusal 清零之后，为什么驱动还是卸载了

（2026-12-21 12:05–13:55 窗口 · 基于 0 refusals 那一 boot 的日志 + 8GB guest RAM dump + Linux 开源驱动源码）

## 已经证实的事实

1. **refusal = 0**：53 条 echo 答案覆盖了所有曾被拒的控制；日志里没有 `UNSERVICED`、没有 `error/timeout`。
2. **phase 走到 Running**：`Cold → ProtectedRegionUp → Booted → Running`（此前每次都在 ProtectedRegionUp 附近就 Halted）。
3. **最后一条 RmControl 是 `0x20800afe` 的 de-init**：同一 boot 里它被调用两次：
   - 首次 `bInit=1, physAddr=0x27fe9c000`（init）
   - 最后 `bInit=0, physAddr=0`（de-init）
   之后 `UnloadingGuestDriver` → `Running→Suspending→Halted`。
4. **de-init 是标准 teardown**：Linux 同源代码 `gpu_user_shared_data.c` 的 `gpuDestroyRusdMemory_IMPL` → `_gpushareddataDestroyGsp` 正是发 `bInit=FALSE` 的 `INIT_USER_SHARED_DATA`；它属于 `gpuDestroyRusdMemory`（销毁路径），不是崩溃路径。
5. **没有 assert / crash dump**：8GB guest RAM dump（`/opt/kf/tmp/guest_ram_8g.bin`）里 `NVCD`/GUID 只出现在驱动代码字节里，没有 NVCD crash dump 记录；没有运行时的 assertion 文本 → 没触发 RM assert。

## 由此可以下的判断

- 驱动不是在某个 RPC 处被拒（那时 refusal>0）→ 现在是**它自己的初始化检查没过** → 它主动走 cleanup（RUSD deinit）→ UnloadingGuestDriver。
- 也就是说：**有某条 reply 的“内容”不对**（NV_OK 但字段不对），驱动据此判定失败。

## 候选解释（未证实，按可能性）

| # | 解释 | 依据 / 反证 |
|---|---|---|
| A | 某条 `GET_*` 类控制的 echo 输出是空的（如板卡信息、ECC 状态、连接器表），驱动检查不过 | echo 只把请求原样返回，output 字段为 0 |
| B | 某个 echo 的 SET 类控制返回 NV_OK 但驱动随后期望的状态不一致（如 FECS trace） | 已试 FECS bEnable=TRUE → 无变化（负） |
| C | 驱动等待某个通知/事件（不是 RPC 应答）→ 超时 → cleanup | 日志无 timeout 行；无证据 |

## 用 Linux 源码对流程（进行中）

- `gpuCreateRusdMemory_HAL` 在 `memmgrStateInitLocked_IMPL` 里（mem_mgr.c:847）。它之后的顺序：
  `_memmgrInitRUSDHeapSize` → `_memmgrAllocInternalClientObjects` → `memmgrCommitUnprotectedVidmemSegments_HAL` → `memacctInitGpuInfo` → 返回。
- 我们日志里 RUSD init 之后还有 288 条 RmControl：`USER_SHARED_DATA_SET_DATA_POLL`, `EVENT_SET_NOTIFICATION`,
  `GMMU_GET_STATIC_INFO`, ... `PMGR_GET_MODULE_INFO`, NVLINK 系列, CE 系列, FECS, 最后 de-init。
- **下一步**：把这些 control 对回 Linux 源码的调用点，看断在哪一个之后。

## 已做的反向实验（都无变化）

- `vga: none`（去掉 QEMU stdvga）→ 一样
- `display=off` → 4 refusals（0x5080）→ 更早挂
- FECS `GET_FECS_TRACE_HW_ENABLE` bEnable=TRUE → 一样

## 未解

哪条 reply 的内容让驱动判定失败 —— 尚未知。