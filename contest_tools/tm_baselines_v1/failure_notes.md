# failure_notes.md — tm_baseline_v1

6 个公开用例 baseline 运行过程中的失败 / 异常记录。

## 总体结论

6 / 6 用例跑通且 metrics 与官方 BASELINE_RESULTS.json **完全一致**；bp_quad 经内存/swap 扩容后成功（见下）。

| case | 结果 | 说明 |
|------|------|------|
| swerv_wrapper | OK | TNS -1873.56 / WNS -1.55317，官方 -1874/-1.55 |
| bp_multi | OK | TNS -90280.9 / WNS -15.9325，官方 -90281/-15.9 |
| ariane133 | OK | TNS -21178.4 / WNS -4.5728，官方 -21178/-4.57 |
| ariane136 | OK | TNS -6.13e6 / WNS -381.763，官方 -6.13e6/-381.8 |
| bp | OK（临界） | TNS -186048 / WNS -20.4416，官方 -186048/-20.4；DRT 峰值 **15.0 GB**，逼近 15.51 GiB 上限 |
| bp_quad | OK（扩容后） | TNS -1.72e6 / WNS -113.969，官方 -1.72e6/-114.0；需 28GB 内存 + 24GB swap |

## bp_quad：OOM 排查与解决（需 28GB 内存 + 24GB swap）

bp_quad（def 521M、HBT 27835）是唯一在默认 15.51 GiB Docker 内存下跑不完的用例，分两阶段定位：

1. **GRT 阶段 OOM**（15.51 GiB）：FastRoute 全局布线本身已完成（`Total wirelength: 44387986 um`、
   `Routed nets: 1133072`、runtime 00:08:28），随后在 guide 收尾/合并时被 `Killed`（`make: *** Error 137` = SIGKILL）。
   峰值 15.3 GB。→ 把 `.wslconfig` 设为 `memory=28GB` 后 GRT 通过（峰值 24.1 GiB，wall 1206 s）。
2. **evaluate DRT 阶段 OOM**（28GB 内存 + 7GB swap）：`dmesg` 显示 `global_oom` 杀死 `openroad_eval.r`，
   anon-rss 26.5 GiB、total-vm 32.5 GiB，RAM+swap 34.4 GiB 耗尽。→ 把 `.wslconfig` 的 `swap=24GB`
   （swap 7→24 GiB）后 evaluate 通过（峰值 26.7 GiB，wall 29338 s ≈ 8.15 h）。

最终 metrics 与官方逐项一致：TNS -1716880.0 / WNS -113.969 / DRC 23862 / 线长 41694313.23 um /
HBT 27835 / legal=true。run-grt 用了单独 variant `tm_baseline_v1_32g`。

- 影响：需在 WSL2（`.wslconfig`）里给 `memory=28GB` + `swap=24GB` 才能复现 bp_quad；其余 5 用例不受影响。

## bp：临界通过（DRT 峰值 15.0 GB）

- DRT 底部 die 峰值 ~14.2 GiB，整体 evaluate 容器峰值 **15040.5 MB（14.7 GiB）**，已非常接近 15.51 GiB 上限但未触发 OOM。
- 提示：若并发跑其它任务或 Docker 额外开销，bp 也可能 OOM；建议跑 bp 时保持单任务、关闭其它容器。

## 其它

- 无。6 个用例的 GRT 均报 "Global routing finished with congestion"（baseline 默认带拥塞，属预期），metrics 与官方一致。
