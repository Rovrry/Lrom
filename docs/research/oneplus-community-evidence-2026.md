# 一加（OnePlus）刷机社区证据链核查报告（2026-12）

> 核查日期：2026-12-05
> 目标：为 Lrom 收口为一加（OnePlus）专用 Linux 线刷工具箱提供多方交叉核验的刷机设计依据，杜绝凭经验或单一媒体传言硬编码安全规则。

---

## 1. 证据来源清单

| 编号 | 来源 | 性质 | 用途 |
|---|---|---|---|
| S1 | [Bartixxx32/OnePlus-antirollchecker](https://github.com/Bartixxx32/OnePlus-antirollchecker)（`README.md` / `config.py` / `hardcode_rules.py`，更新至 2026-12-02） | 自动化 OTA 实测数据库 | 一加全系多区域型号代码与 `xbl_config` ARB 索引实测 |
| S2 | XDA Forums 一加 ColorOS / OxygenOS 16 ARB 警示与 FastbootD 救砖帖 | 社区实机反馈 | 熔断后果、Virtual A/B `snapshot-update cancel` 与 `-cow` 清理实践 |
| S3 | AOSP `fastboot` 协议与 Virtual A/B 官方文档 | 上游规范 | `create-logical-partition` 字节单位与 `snapshot-update-status` 状态机 |
| S4 | 酷安 / 大侠阿木固件站一加板块 | 国内一加刷机社区 | ColorOS 国行版本触发线、9008 免授权失效与 OCDT 保护共识 |

---

## 2. ARB 熔断与安全表交叉校正结论

### 2.1 发现并修复的高危漏拦（S1 实测）

| 机型 | 型号代码 | 旧表触发版本 | 2026-12 实测最早 ARB=1 版本 | 结论 |
|---|---|---|---|---|
| OnePlus Pad 3 | `OPD2415` | `16.0.10.600` | `OPD2415_16.0.3.500(EX01)` | 旧阈值偏高，已回调至 `16.0.3.500` |
| OnePlus Pad 2 Pro | `OPD2413` | `16.0.10.600` | `OPD2413_16.0.7.200(CN01)` | 旧阈值偏高，已回调至 `16.0.7.200` |
| OnePlus 13R / Ace 5 | 补 `CPH2647` | 缺少北美版 `CPH2647` | `CPH2647_16.0.10.600(EX01)`（同系 `16.0.3.500`） | 补齐北美区型号 |
| OnePlus 12 | 补 `CPH2583` | 缺少北美版 `CPH2583` | 同系 `16.0.3.500` | 补齐北美区型号 |

### 2.2 证伪媒体误报 & 补全实测 ARB=0 安全表（S1 实测至 2026-12-02）

- **OnePlus 16 (`PYB110`)**：截至 `PYB110_17.0.2.301(CN01)` 实测 ARB=0。
- **OnePlus 15 (`PLK110` / `CPH2747` / `CPH2745` / `CPH2749`)**：截至 `17.0.1.203` 全区域实测 ARB=0（部分媒体/帖子误将其归入熔断列表）。
- **OnePlus Ace 5 Pro (`PKR110`)**、**OnePlus 15R (`CPH2769`/`CPH2767`/`CPH2771`)**、**OnePlus 15T (`PLZ110`)**、**Ace 6T (`PLR110`)**、**Nord 4/5/6**、**12R/11/11R/Open**：截至 2026-12-02 均实测 ARB=0。
- **谨慎排除项（`hardcode_rules.py`）**：Nord CE 2 Lite / CE 3 / CE 3 Lite / CE 4 Lite 与 OnePlus 9RT 被上游标注为硬编码 ARB 保护，不纳入安全表（其中 Nord CE 4 Lite 标记为 `Confidence.REPORTED` 仅警告）。

---

## 3. FastbootD 与 Virtual A/B 逻辑分区机制核查（S2 + S3）

1. **`snapshot-update-status` 挂起快照保护**
   - 当设备存在未合并的 Virtual A/B OTA 快照（`fastboot getvar snapshot-update-status` 返回 `snapshotted` 或 `merging`）时，FastbootD 会拒绝 `delete-logical-partition`、`resize` 和 `fastboot -w`（报错如 `Erase of metadata is not allowed in snapshotted state`）。
   - **落地改动**：`FlashExecutor._run_phase(Phase.FASTBOOTD)` 在强力重建逻辑分区前只读查询 `snapshot-update-status`，仅当明确为 `snapshotted` / `merging` 时主动执行 `fastboot snapshot-update cancel` 清理挂起快照；并在 `_recovery_hint` 中补充针对性恢复命令。
2. **`create-logical-partition <name> <size>` 参数单位**
   - AOSP `fastboot` 协议规定 `<size>` 单位为**字节**，而非 4096 字节块。
   - Lrom 原先传入 `max(1, op.size // 4096)` 实际创建了一个很小的占位分区，随后 `fastboot flash` 在写入时自动按镜像尺寸扩容——行为稳定有效但注释有误，现已修正代码说明以避免误导后续开发。
3. **非一加范围收口**
   - 移除 `arb_db.py` 中非一加（OPPO Find X7 Ultra 等）记录，聚焦一加手机与平板设备。
