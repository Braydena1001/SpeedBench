# Changelog

## Unreleased

## v0.4.5

### Added

- Added a Benchmark Profiles page for saving named benchmark snapshots,
  loading saved benchmark settings, renaming or deleting profiles, and
  comparing current CPU and device results against a baseline.
- Added throughput-based, open-ended category scores to the Dashboard.
- Added HTML benchmark report export with hardware, environment, sensor,
  settings, score, and result details.
- Added live temperature summaries to CPU stress tests and cancellation
  controls for CPU sorting and focused device benchmarks.
- Added battery, AC-power, and Windows power-plan context for reports.
- Added a sidebar update check using the GitHub latest-release API.

### Changed

- Updated the application, benchmark submissions, and API version to `0.4.5`.
- Clarified the update-check message when no stable GitHub release exists.

## v0.4.4

### Added

- Added a Benchmark tab guide explaining how to use SpeedBench, what each
  benchmark measures, and how its results relate to real-world workloads.

### Changed

- Organized benchmark controls into separate CPU, GPU, memory, storage, and
  network sections, with improved spacing and responsive layout.
- Updated the application, benchmark submissions, and API version to `0.4.4`.

## v0.4.3

### Added

- Added the custom SpeedBench application icon.

### Changed

- Discover OpenCL GPU devices automatically during startup, without blocking
  the interface.
- Show a startup screen while system specifications, GPU devices, and initial
  hardware temperatures are loaded; continue after a timeout if GPU discovery
  is slow.
- Remove synchronous process-start and shutdown waits from the UI so hardware
  monitoring and benchmark actions remain responsive.
- Updated the application, benchmark submissions, and API version to `0.4.3`.

## v0.4.2

### Added

- Expanded storage benchmarks with 4K random read/write IOPS, latency
  percentiles, and configurable queue depth.
- Added GPU precision, memory-bandwidth, and shader benchmarks for supported
  OpenCL devices.
- Added integer, floating-point, cryptographic, compression, and physics CPU
  workload benchmarks.
- Added local percentile ranking, overall category scoring helpers, saved
  benchmark profiles, and baseline regression comparisons.

### Changed

- Simplified hardware monitoring into CPU, GPU, drive, and RAM temperature
  sections; filtered invalid readings and sensor thresholds.
- Updated the application, benchmark submissions, and API version to `0.4.2`.

## v0.4.1

### Added

- Memory write, copy, and sampled read bandwidth benchmarks.
- Local loopback network transfer benchmarks.

## v0.4.0

### Added

- CPU benchmark input patterns: random, sorted, reverse-sorted, and nearly
  sorted.
- GPU compute and storage benchmarks.
- Process memory insights, hardware sensor monitoring, and expanded system
  information.
- Additional sorting visualizer metrics, appearance themes, and accessibility
  settings.

### Changed

- SpeedBench now requests administrator permission when it opens.
- Improved hardware information retrieval and motherboard serial-number
  normalization.
- Updated app and API version to `0.4.0`.

## v0.3.1

### Changed

- Disabled UPX compression in the Windows package to reduce antivirus
  false-positive risk.
- Improved GPU VRAM detection with DXGI adapter data and PCI device matching;
  removed the unreliable WMI `AdapterRAM` fallback.
- Updated the app, benchmark submissions, leaderboard requests, and API
  version to `0.3.1`.

## v0.3.0

### Added

- A CPU Stress Test page with configurable duration and thread count, progress
  reporting, and a Stop control.
- A System Specs page with an overview of operating system, CPU, memory,
  motherboard, BIOS, graphics, storage, and network information.

### Changed

- Improved GPU VRAM detection using NVIDIA-SMI and Windows display-adapter
  registry information, with WMI as a fallback.
- Updated the app, benchmark submissions, leaderboard requests, and API
  version to `0.3.0`.

## v0.2.0

### Added

- Multi-threaded benchmark runs with a selectable CPU thread count.
- Execution-mode tracking in benchmark history and separate online leaderboard results.
- A standalone CPU hardware-monitor helper that streams sensor readings as JSON.

### Changed

- Updated the app, benchmark submissions, leaderboard requests, and API version to `0.2.0`.
