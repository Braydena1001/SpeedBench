# Changelog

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
