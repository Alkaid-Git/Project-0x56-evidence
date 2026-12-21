# 2026-12-21 22:30 — 19-flag Windows 'Code 0' 集合：状态变了！（不再 Code 43，变成 BSOD 0x10E）

## 发现

`scripts/bench/windows/kf3_flags.sample.env` 里有 **「recorded Windows Code 0 holds」的 19 条 flag**
（注释说 source = traces/sweep_windows_20261021/p19.flags，2026-10-21）。
我们之前只用了 4 条：GFX_POOL_PROBE / DISPLAY_CTRL_PROBE / SW_RUNLIST_PROBE / SW_RUNLIST_HOST_OWNED。

19 条：
```
KF3_WIN_USER_CHANNELS_PASSTHROUGH=1  KF3_WIN_TWIN_DEFAPI_OBJECT=1  KF3_KERNEL_GR_CE=1  KF3_KERNEL_GR_WORK=1
KF3_TRANSLATED_CE_RELAY=1  KF3_DEFERRED_API=1  KF3_PREEMPT_BIND_PROBE=1  KF3_DISPLAY_IMP_ENABLE=1
KF3_DISPLAY_CTRL_PROBE=1  KF3_ZCULL_BIND_PROBE=1  KF3_SW_RUNLIST_HOST_OWNED=1  KF3_ASYNC_PREEMPT=1
KF3_GFX_POOL_PROBE=1  KF3_SW_RUNLIST_PROBE=1  KF3_MEMORY_LIST_PROBE=1  KF3_DISPLAY_SDR_COLOR=1
KF3_DISPLAY_CAPS_PROBE=1  KF3_DISPLAY_LUT_MIRROR=1  KF3_DISPLAY_ILUT_OFFSET_256=1
```

## 结果（一步步加 echo 答案）

1. 19 flags，55 条答案 → refusals **10**（新控制）：
   `0x00730288` SET_OD_PACKET 60B · `0x20801220` GR_GFX_POOL_INITIALIZE 16B · `0x20801222` GR_GFX_POOL_REMOVE_SLOTS 276B ·
   `0x00730293` SET_HDMI_SINK_CAPS 12B · `0x007302a2` GET_HDMI_GPU_CAPS 8B · `0x007302a6` GET_HDMI_SCDC_DATA 12B ·
   `0x00730128` 20B · `0x2080a630` 1160B · `0x2080852e` 528B · plus `fn103/0x000090f1` alloc
   → echo 加这 9 条 (64) → refusals 3 (`0x20801221` GR_GFX_POOL_ADD_SLOTS 272B, `0x20808530` 912B, alloc 0x90f1)
   → 再加 2 条 (66) → **refusals 1**：只剩 `fn103/0x000090f1` alloc
2. 这个 alloc 的拒绝理由：`RPC-REFUSED Objects(Graph(ConflictingAlloc(NodeKey{client:0xc1d00002, handle:0xff000870})))` → 0x56
   （handle 0xff000870 是 FERMI_VASPACE_A；之前在 log 里 1301 行已有 VAS-DECL）
3. **phase 到 Running 后不再 Halted**（停了，Running 一直刷），Windows 直接 **蓝屏**：
   **Stop code: VIDEO_MEMORY_MANAGEMENT_INTERNAL**（screenshot shots/nineteen.png，640x480）
4. ssh banner 超时 → 系统在 dump。

## 意义

- 4-flag 配置：0 refusals → Running → **Halted** → Code 43。
- 19-flag 配置：1 refusal（VASPACE alloc conflict）→ Running 保持 → **BSOD VIDEO_MEMORY_MANAGEMENT_INTERNAL**。
- 状态变了 —— 这条 flag 集合才是“Code 0”那波的配置，值得跟。

## 下一步

- 解 `0x90f1` alloc 的 ConflictingAlloc（重复 alloc 同一个 handle 0xc1d00002:0xff000870）：看 rmgraph 的“idempotent 重发”分支 / 是否可让第二次 alloc 通过。
- 或看 VIDEO_MEMORY_MANAGEMENT_INTERNAL 是谁触发的（video memory manager 拿到的内存信息不对？）。

## 23:10 续：rmgraph 冲突例外 → 又往前走了

- 给 rmgraph 加例外：VASPACE alloc 同 class 冲突（先 parent 不同，后放宽到同 class 全部 Ok）。
- 先 13 refusals → 现在 12（0x90f1 消失；新出现 HDCP/GSS 等）→ 加 11 条 echo（answers 77）→ 现在 2 条：
  - `0x2080b202` (3232B) → 加 echo 即可
  - `fn103/0x0000402c` NV40_I2C alloc → capability.rs 里明确 DeniedEntry `NoPhysicalBoardBus`（故意拒的）
- 备注：改完（VASPACE exception 之后）phase 仍是 Running、halted False（VM 在 BSOD 后 recovery-retry 起过一次）。

### 本轮修改（代码）
- `crates/kf-rm/src/rmgraph.rs` — ConflictingAlloc 分支加例外：同 class 的 origin node → Ok(())（EXPERIMENT）
- answers.tsv: 77 行（+11: 0x00730280,0x00730122,0x00730282,0x2080b201,0x2080852f,0x2080a618,0x2080a619,0x2080853a,0x2080853b,0x007302a5,0x20800a9a）

### 下一步
- 加 `0x2080b202` echo；
- 决定是否 hack-allow `NV40_I2C`（去掉 capability.rs 的 DeniedEntry 0x402c），重编再试。

## 23:20 续：放行 NV40_I2C 之后 → 0 refusals，但 BSOD 变了

- 改：`rmrpc/mod.rs` 的能力门放行 `h.class == 0x402c`（NV40_I2C）；`chanlink::alloc_shape` 给 0x402c 一个 `NoDeclaredFacts` 形状。
- 加 `0x2080b202` echo（3232B）→ answers 78。
- boot：**refusals 0**，phase Running（86 行），halted False。
- 截图（1024x768）：**蓝屏 Stop code: SYSTEM_SERVICE_EXCEPTION，What failed: nvlddmkm.sys**
  （上一次是 VIDEO_MEMORY_MANAGEMENT_INTERNAL / 640x480）→ 又变了，驱动是自己在 syscall 里挂。
- 疑点：我们 rmgraph 的例外只 return Ok(()) 没更新节点（parent/facts 还是旧的）→ 可能造成后续状态不一致。

### 19-flag 线的状态序列
1. 4 flag：0 refusals → Running → Halted → Code 43
2. 19 flag（+11 echo）：1 refusal（VASPACE 冲突）→ Running 保持 → BSOD VIDEO_MEMORY_MANAGEMENT_INTERNAL
3. +rmgraph VASPACE 例外、+11 echo：12 → 2 refusals → BSOD 未看（应该同 2 之前）
4. +NV40_I2C 放行 + 0x2080b202 echo：**0 refusals** → BSOD **SYSTEM_SERVICE_EXCEPTION (nvlddmkm.sys)**

## 00:47 — 小目标（每项只测一次）：re-home 版本

- 把 rmgraph 的 VASPACE 冲突例外从 `Ok(())`（不改状态）改成 **re-home**：把 node 的 parent/facts 更新成新声明，children 边也搬过去。
- 重编 → 开机一次：**refusals 0**；phase `Running` 只打了 3 行就没了；log 停在 00:44:53，qemu 进程消失（约启动后 13s）。
  → 和以前「BSOD→自动重启→qemu 按 reboot=shutdown 退出」的模式一样，所以 **很可能又 BSOD 了**，只是没来得及截图。
- 没拿到 bugcheck 参数/minidump（qemu 已退出；要读得再开一次机）。
- 结论：re-home 后 0 refusals → 很快就崩（比之前更早）。

## 01:05 — 三次尝试用完：拿到 bugcheck 参数了

- attempt 1: 边开机边每 ~2s 截图 → 抓到蓝屏（同 `SYSTEM_SERVICE_EXCEPTION` / nvlddmkm.sys）；中间经历 recovery 一次 → 重试后 Running → BSOD。
- attempt 2: 再开一次 → 同哈希的蓝屏截图（确定性复现）。
- attempt 3: 把 19 flag 换回 4 flag（不蓝屏的配置）→ 成功开机（halted True）→ 用 ssh 读 Windows 事件日志 / minidump。

### BugCheck（Event 1001）
`0x0000003b (0x00000000c0000005, 0xfffff8024622498f, 0xffffab0d557a5e60, 0x0000000000000000)`
- 0x3B = SYSTEM_SERVICE_EXCEPTION
- 0xC0000005 = ACCESS_VIOLATION
- 指令地址 0xfffff8024622498f；访问地址 0xffffab0d557a5e60

### minidump
5 个 dmp 已拷到 host `/mnt/WD_1_T/ops/obj/kvm/_whack/minidumps/`（PAGEDU64 内核 dump，2.4MB 每个）：
122126-8828-01 23:12 · 122226-5656 00:44 · 122226-6890 00:53 · 122226-7265 00:56 · 122226-5140 01:01

- 当前 whack FLAGS 已回 4-flag（baseline，SUPPORTED，halted True）。
