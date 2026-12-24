This benchmark is just a fun project and a learning experience for me. I have been working on this for a while and just recently made the repo for it.

Benchmarks can run with one thread or with a selected number of CPU threads.
Multi-threaded runs sort independent portions of each dataset concurrently and
merge the sorted portions before verifying the result. The selected execution
mode is recorded in local history; online leaderboard submissions show both single threaded and multi threaded runs.

CPU benchmarks support random, sorted, reverse-sorted, and nearly sorted input.
Nearly sorted input starts sorted and applies about one percent random swaps.
Input patterns are recorded in local history and exports, and leaderboard
results are separated by pattern. The sorting visualizer shows running and
total comparison, swap, and write counts; `std::sort` only exposes its recorded
output writes.

The CPU Stress Test page can apply a sustained workload for up to 24 hours or
run without a time limit using a selected number of CPU threads. Unlimited
runs continue until stopped manually. It does not monitor temperatures:
ensure your system is adequately cooled, stay nearby, and stop the test if
temperatures rise or the system becomes unstable.

The Process Memory page lists up to 20 running processes using the most RAM
and refreshes while the page is open. Memory usage is reported as resident
memory (RSS); some protected processes may not be accessible without elevated
permissions. It also shows each process's share of installed RAM and
best-effort guesses about common process roles and memory factors. These
guesses are based on process names and cannot identify the exact cause of an
application's memory use. Conservative close advice distinguishes optional
apps from Windows/security processes and unknown processes; the page does not
close anything.

SpeedBench requests administrator permission when it opens so Windows can
provide elevated access for hardware sensors and other system information.
The Hardware Monitor page displays CPU, GPU, drive, and RAM temperatures in
separate sections using the bundled LibreHardwareMonitor sensor helper.
Availability and accuracy depend on the hardware and sensor-driver support.
On startup, SpeedBench loads system specifications and the first available
temperature readings before showing the main window.

I will admit to using AI to help me get started on the project and helping me find errors in my code and finding similar projects to see how others coded it. 
The online database and leaderboards are on a free trial which is why the online leaderboards will take a minute to load. The app will stop responding, just wait a few seconds and it should load. The server shuts down after 30 seconds of inactivity.

The Local leaderboard lets you export and import your complete benchmark
history as a SpeedBench JSON file. Importing the same file more than once
skips runs already present in local history.

The Profiles page saves named snapshots of hardware specifications, benchmark
settings, and completed CPU/device benchmark results. Saved profiles can
restore the benchmark theme, thread count, and input pattern, while the
comparison table highlights improvements, regressions, missing values, and
changes within a selectable threshold.

The Dashboard shows open-ended category scores in points for CPU, GPU,
memory, storage, and network benchmarks. Points are derived from measured
throughput; they are not percentages or rankings against local history.
Category points use different test metrics and should not be compared across
categories.
HTML reports include system and environment context, live sensor summaries,
benchmark settings, category scores, and results.

CPU, CPU stress, and focused device benchmarks can be cancelled while running.
The CPU stress page refreshes available temperature readings and the app
records battery, AC, and Windows power-plan context for reports.

Use "Check for Updates" in the sidebar to query the latest GitHub release.

The CPU leaderboard can be filtered by processor name, minimum physical-core
count, and minimum installed memory. Local results record those hardware
details for new runs; older history without hardware metadata will not match
nonzero minimums.

The CPU Benchmark page also includes GPU compute and storage tests. GPU tests
use OpenCL and require a working OpenCL driver for the GPU. PyOpenCL is
included in the application dependencies and packaged builds. GPU devices
are discovered automatically at startup; use Discover GPUs to rescan.
Storage tests write a temporary random-data file (16-512 MiB) to a folder you
select, flush it to disk, measure sequential reads, and remove the file when
complete. Read speeds may be affected by the operating-system file cache.
Memory tests measure write, copy, and sampled read bandwidth. The network test
uses a local loopback socket, so it benchmarks TCP transfer throughput without
sending data outside the computer.

Settings include Dark, Light, Midnight, Ocean, Forest, Sunset, Dracula, Nord,
Rose, Solarized, and Terminal themes, as well as large interface text,
high-contrast colors, and reduced visualizer motion. These preferences are
saved between app launches.
