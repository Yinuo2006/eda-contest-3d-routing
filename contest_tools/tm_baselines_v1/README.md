# tm_baselines_v1 — 6 公开用例 baseline 运行与资源测试

2026 EDA 精英挑战赛 赛题5（华为海思命题：时序驱动与 HB 布局协同的面对面键合 3D-IC 三维全局布线）。

本目录是 **用户（timeyang）** 负责的 6 个公开用例 baseline 运行记录：对公共 Open3DBench
die-by-die GRT + 二进制 DRT/DRC/STA 评测器跑通默认 baseline，并记录资源占用（内存/时间）与最终指标，
用于与一诺负责的 bp_fe / bp_be 优化结果对齐、以及评估大用例（尤其 bp_quad）对 15.5 GiB 内存上限的压力。

## 最终结果（6 / 6 成功）

| case | TNS (ns) | WNS (ns) | DRC | 线长 (um) | HBT | 评测器耗时 | DRT 峰值内存 | 状态 |
|------|---------|---------|-----|-----------|-----|-----------|-------------|------|
| swerv_wrapper | -1873.56 | -1.55317 | 15382 | 3723936.61 | 1278 | 3079 s | 8.9 GB | ✅ 与官方一致 |
| bp_multi | -90280.9 | -15.9325 | 13778 | 3883744.71 | 3072 | 2859 s | 10.3 GB | ✅ 与官方一致 |
| ariane133 | -21178.4 | -4.5728 | 15276 | 5678764.46 | 4025 | 4603 s | 12.2 GB | ✅ 与官方一致 |
| ariane136 | -6130640.0 | -381.763 | 15964 | 5667695.84 | 4046 | 4936 s | 12.3 GB | ✅ 与官方一致 |
| bp | -186048 | -20.4416 | 18874 | 7813311.28 | 3847 | 5738 s | **15.0 GB** | ✅ 与官方一致（临界）|
| bp_quad | -1716880.0 | -113.969 | 23862 | 41694313.23 | 27835 | 29066 s | **26.7 GB** | ✅ 与官方一致 |

6 个用例的 metrics 与官方 `BASELINE_RESULTS.json` **逐项完全一致**，证明镜像 `gaocr/3dbench-contest:20260914`
（ID ac5b1f7476f5）与评测器 20260914 版本正确、baseline 可复现。

## 用例清单

| case | config | def 大小 | HBT 数 | 状态 |
|------|--------|---------|--------|------|
| ariane133 | designs/nangate45_3D/ariane133/config.mk | 48M | 4025 | 完成 |
| ariane136 | designs/nangate45_3D/ariane136/config.mk | 50M | 4046 | 完成 |
| bp | designs/nangate45_3D/black_parrot/config.mk | 145M | 3847 | 完成（15.0 GB 临界）|
| bp_multi | designs/nangate45_3D/bp_multi_top/config.mk | 43M | 3072 | 完成 |
| bp_quad | designs/nangate45_3D/bp_quad/config.mk | 521M | 27835 | 完成（27.4GiB + 24GiB swap）|
| swerv_wrapper | designs/nangate45_3D/swerv_wrapper/config.mk | 22M | 1278 | 完成 |

## 文件说明

- `run_baselines.sh` — 可复现的一键运行脚本（按顺序跑 run-grt + evaluate，采集时间/内存，写两个 csv）。
- `extract_metrics.py` — 从 `metrics.json` 提取指标的小工具（run_baselines.sh 调用）。
- `baseline_summary.csv` — 每个用例的最终指标：TNS / WNS / DRC / 线长 / HBT 数 / 评测器耗时 / 合法性 / 状态。
- `resource_summary.csv` — 每个用例每阶段（run-grt、evaluate）的墙钟时间、容器峰值内存、退出码。
- `case_inventory.tsv` — 用例输入清单（config、def 大小、HBT 数、状态）。
- `environment.txt` — 宿主机 / Docker / 镜像 / 构建版本等环境快照。
- `failure_notes.md` — 失败与异常记录（bp_quad OOM 排查与解决、bp 临界说明）。
- `drc_analysis.md` — DRC 分层与热点诊断（metal1–3 占比、metal2 主导、20µm 网格热点）。
- `timing_analysis.md` — 最差时序路径诊断（slew 瓶颈、六用例时序横向对比）。
- `logs/<case>_<step>.log` — 每个用例每个阶段的完整日志。

## 复现方式

```bash
# 在装有 Docker Desktop 的 Windows 上（已 pull gaocr/3dbench-contest:20260914）
cd <本目录>
bash run_baselines.sh
```

脚本对每个用例依次执行 `contest run-grt`（产出 `output/<case>/tm_baseline_v1/5_1_grt.odb`）与
`contest evaluate`（固定 DRT+DRC+STA 评测），每阶段在容器内用 cgroup `memory.peak` 记录峰值内存、`date +%s`
记录墙钟时间。`run-grt` 内部会先 materialize 源码并校验 source-version == build-version（当前 HEAD a266dbc4
与 build 一致）。宿主机需 `MSYS_NO_PATHCONV=1` 避免 Git Bash 转义容器路径。

## 关键结论

1. **镜像/评测器版本正确**：全部 6 用例 metrics 与官方 baseline 完全一致。
2. **内存随规模增长，bp_quad 是唯一突破 15.51 GiB 的用例**：
   - DRT 峰值：swerv 8.9 GB → bp_multi 10.3 GB → ariane133 12.2 GB → ariane136 12.3 GB → bp **15.0 GB** → bp_quad **26.7 GB**。
   - bp_quad（521M def / 27835 HBT）在 15.51 GiB 下连 GRT 都跑不完；调 `.wslconfig` 至 `memory=28GB` + `swap=24GB` 后跑通：GRT 峰值 24.1 GiB、evaluate DRT 峰值 26.7 GiB（见 failure_notes.md）。
3. **建议**：跑 bp_quad 需把 WSL2 内存调到 ≥28 GB 并给 ≥24 GB swap（否则 evaluate 的 DRT 阶段 global OOM）；跑 bp 时保持单任务、关闭其它容器。
