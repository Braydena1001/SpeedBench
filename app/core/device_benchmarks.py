import os
import shutil
import socket
import tempfile
import threading
import time
import hashlib
import math
import zlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor


class GPUBackendUnavailable(RuntimeError):
    pass


def get_gpu_devices():
    try:
        import pyopencl as cl
    except ImportError as error:
        raise GPUBackendUnavailable(
            "PyOpenCL is not installed. Reinstall SpeedBench or install "
            "its requirements to enable GPU tests."
        ) from error

    devices = []
    try:
        for platform in cl.get_platforms():
            for device in platform.get_devices(
                device_type=cl.device_type.GPU
            ):
                devices.append({
                    "name": device.name.strip(),
                    "vendor": device.vendor.strip(),
                    "memory_bytes": int(device.global_mem_size),
                    "device": device,
                })
    except Exception as error:
        raise GPUBackendUnavailable(
            f"Could not enumerate OpenCL GPU devices: {error}"
        ) from error

    return devices


def run_gpu_benchmark(device, item_count=1_048_576, rounds=256, repetitions=3):
    try:
        import numpy as np
        import pyopencl as cl
    except ImportError as error:
        raise GPUBackendUnavailable(
            "GPU benchmarking requires PyOpenCL and an installed OpenCL "
            "GPU driver. Install pyopencl and the driver for your GPU."
        ) from error

    context = cl.Context([device])
    queue = cl.CommandQueue(
        context,
        properties=cl.command_queue_properties.PROFILING_ENABLE
    )
    program = cl.Program(context, """
        __kernel void compute_workload(
            __global float *values,
            const uint rounds
        ) {
            size_t index = get_global_id(0);
            float value = values[index];
            for (uint round = 0; round < rounds; ++round) {
                value = fma(value, 1.0000001f, 0.0000001f);
            }
            values[index] = value;
        }
    """).build()

    values = np.linspace(
        0.01,
        1.0,
        item_count,
        dtype=np.float32
    )
    buffer = cl.Buffer(
        context,
        cl.mem_flags.READ_WRITE | cl.mem_flags.COPY_HOST_PTR,
        hostbuf=values
    )
    kernel = program.compute_workload
    kernel.set_arg(0, buffer)
    kernel.set_arg(1, np.uint32(rounds))

    # Warm the device and compilation/runtime paths before timing.
    cl.enqueue_nd_range_kernel(queue, kernel, (item_count,), None)
    queue.finish()

    elapsed_seconds = []
    for _ in range(repetitions):
        event = cl.enqueue_nd_range_kernel(
            queue,
            kernel,
            (item_count,),
            None
        )
        event.wait()
        elapsed_seconds.append(
            (event.profile.end - event.profile.start) / 1_000_000_000
        )

    median_seconds = sorted(elapsed_seconds)[len(elapsed_seconds) // 2]
    if median_seconds <= 0:
        raise RuntimeError("The GPU benchmark returned an invalid duration.")

    return {
        "device_name": device.name.strip(),
        "vendor": device.vendor.strip(),
        "gflops": (item_count * rounds * 2) / median_seconds / 1_000_000_000,
        "duration_ms": median_seconds * 1000,
        "item_count": item_count,
        "rounds": rounds,
    }


def run_gpu_precision_benchmark(device, precision="FP32",
                                item_count=1_048_576, rounds=128,
                                repetitions=3):
    try:
        import numpy as np
        import pyopencl as cl
    except ImportError as error:
        raise GPUBackendUnavailable(
            "GPU benchmarking requires PyOpenCL and an installed OpenCL "
            "GPU driver."
        ) from error

    precision = precision.upper()
    precision_types = {
        "FP32": ("float", np.float32, ""),
        "FP16": ("half", np.float16, ""),
        "FP64": ("double", np.float64,
                 "-cl-std=CL1.2 -DCL_KERNEL_ENABLE_FP64"),
        "INT32": ("int", np.int32, ""),
    }
    if precision not in precision_types:
        raise ValueError("GPU precision must be FP32, FP16, FP64, or INT32.")

    cl_type, numpy_type, build_options = precision_types[precision]
    if precision == "FP64" and "cl_khr_fp64" not in device.extensions:
        raise GPUBackendUnavailable(
            "This OpenCL device does not support double-precision FP64."
        )
    if precision == "FP16" and "cl_khr_fp16" not in device.extensions:
        raise GPUBackendUnavailable(
            "This OpenCL device does not support half-precision FP16."
        )

    if precision == "INT32":
        kernel_source = """
            __kernel void precision_workload(
                __global int *values,
                const uint rounds
            ) {
                size_t index = get_global_id(0);
                int value = values[index];
                for (uint round = 0; round < rounds; ++round) {
                    value = value * 3 + 1;
                }
                values[index] = value;
            }
        """
    else:
        kernel_source = f"""
            #if defined(CL_KERNEL_ENABLE_FP64)
            #pragma OPENCL EXTENSION cl_khr_fp64 : enable
            #endif
            #if defined(CL_KERNEL_ENABLE_FP16)
            #pragma OPENCL EXTENSION cl_khr_fp16 : enable
            #endif
            __kernel void precision_workload(
                __global {cl_type} *values,
                const uint rounds
            ) {{
                size_t index = get_global_id(0);
                {cl_type} value = values[index];
                for (uint round = 0; round < rounds; ++round) {{
                    value = fma(value, ({cl_type})1.0000001,
                                ({cl_type})0.0000001);
                }}
                values[index] = value;
            }}
        """

    context = cl.Context([device])
    queue = cl.CommandQueue(
        context,
        properties=cl.command_queue_properties.PROFILING_ENABLE,
    )
    program = cl.Program(context, kernel_source).build(build_options)

    if precision == "INT32":
        values = np.arange(item_count, dtype=numpy_type)
        values = np.remainder(values, 100000, out=values)
    elif precision == "FP16":
        values = np.linspace(0.01, 1.0, item_count, dtype=numpy_type)
    else:
        values = np.linspace(0.01, 1.0, item_count, dtype=numpy_type)

    buffer = cl.Buffer(
        context,
        cl.mem_flags.READ_WRITE | cl.mem_flags.COPY_HOST_PTR,
        hostbuf=values,
    )
    kernel = program.precision_workload
    kernel.set_arg(0, buffer)
    kernel.set_arg(1, np.uint32(rounds))

    cl.enqueue_nd_range_kernel(queue, kernel, (item_count,), None)
    queue.finish()

    elapsed_seconds = []
    for _ in range(repetitions):
        event = cl.enqueue_nd_range_kernel(queue, kernel, (item_count,), None)
        event.wait()
        elapsed_seconds.append(
            (event.profile.end - event.profile.start) / 1_000_000_000
        )
    median_seconds = sorted(elapsed_seconds)[len(elapsed_seconds) // 2]
    if median_seconds <= 0:
        raise RuntimeError("The GPU precision benchmark returned invalid timing.")

    operations = item_count * rounds * 2
    if precision == "INT32":
        score = operations / median_seconds / 1_000_000_000
        score_name = "GIOPS"
    else:
        score = operations / median_seconds / 1_000_000_000
        score_name = "GFLOPS"
    return {
        "device_name": device.name.strip(),
        "vendor": device.vendor.strip(),
        "precision": precision,
        "score": score,
        "score_name": score_name,
        "duration_ms": median_seconds * 1000,
        "item_count": item_count,
        "rounds": rounds,
    }


def run_gpu_memory_benchmark(device, size_mib=64, repetitions=3):
    try:
        import numpy as np
        import pyopencl as cl
    except ImportError as error:
        raise GPUBackendUnavailable(
            "GPU memory benchmarking requires PyOpenCL and an OpenCL driver."
        ) from error

    item_count = (size_mib * 1024 * 1024) // 4
    source = np.ones(item_count, dtype=np.float32)
    context = cl.Context([device])
    queue = cl.CommandQueue(
        context,
        properties=cl.command_queue_properties.PROFILING_ENABLE,
    )
    source_buffer = cl.Buffer(
        context,
        cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR,
        hostbuf=source,
    )
    destination_buffer = cl.Buffer(
        context,
        cl.mem_flags.WRITE_ONLY,
        size=source.nbytes,
    )
    copy_source = """
        __kernel void copy_memory(
            __global const float *source,
            __global float *destination
        ) {
            size_t index = get_global_id(0);
            destination[index] = source[index];
        }
    """
    program = cl.Program(context, copy_source).build()
    kernel = program.copy_memory
    kernel.set_arg(0, source_buffer)
    kernel.set_arg(1, destination_buffer)

    durations = []
    for _ in range(repetitions):
        event = cl.enqueue_nd_range_kernel(
            queue,
            kernel,
            (item_count,),
            None,
        )
        event.wait()
        durations.append(
            (event.profile.end - event.profile.start) / 1_000_000_000
        )
    median_seconds = sorted(durations)[len(durations) // 2]
    if median_seconds <= 0:
        raise RuntimeError("The GPU memory benchmark returned invalid timing.")
    bandwidth = size_mib / median_seconds
    return {
        "device_name": device.name.strip(),
        "size_mib": size_mib,
        "bandwidth_mib_s": bandwidth,
        "duration_ms": median_seconds * 1000,
    }


def run_gpu_shader_benchmark(device, width=512, height=512, repetitions=5):
    try:
        import numpy as np
        import pyopencl as cl
    except ImportError as error:
        raise GPUBackendUnavailable(
            "GPU shader benchmarking requires PyOpenCL and an OpenCL driver."
        ) from error

    context = cl.Context([device])
    queue = cl.CommandQueue(
        context,
        properties=cl.command_queue_properties.PROFILING_ENABLE,
    )
    source = """
        __kernel void shader_workload(__global float *pixels) {
            int x = get_global_id(0);
            int y = get_global_id(1);
            int width = get_global_size(0);
            float fx = ((float)x / (float)width) * 2.0f - 1.0f;
            float fy = ((float)y / (float)get_global_size(1)) * 2.0f - 1.0f;
            float value = 0.0f;
            for (int iteration = 0; iteration < 48; ++iteration) {
                value += 1.0f / (1.0f + fx * fx + fy * fy
                                 + (float)iteration * 0.01f);
            }
            pixels[y * width + x] = value;
        }
    """
    program = cl.Program(context, source).build()
    pixels = np.empty(width * height, dtype=np.float32)
    buffer = cl.Buffer(
        context,
        cl.mem_flags.WRITE_ONLY,
        size=pixels.nbytes,
    )
    kernel = program.shader_workload
    kernel.set_arg(0, buffer)

    durations = []
    for _ in range(repetitions):
        event = cl.enqueue_nd_range_kernel(
            queue,
            kernel,
            (width, height),
            None,
        )
        event.wait()
        durations.append(
            (event.profile.end - event.profile.start) / 1_000_000_000
        )
    median_seconds = sorted(durations)[len(durations) // 2]
    if median_seconds <= 0:
        raise RuntimeError("The GPU shader benchmark returned invalid timing.")
    return {
        "device_name": device.name.strip(),
        "width": width,
        "height": height,
        "duration_ms": median_seconds * 1000,
        "score": (width * height * 48) / median_seconds / 1_000_000,
    }


def percentile(values, fraction):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(
        len(ordered) - 1,
        max(0, round((len(ordered) - 1) * fraction)),
    )
    return ordered[index] * 1000


def run_random_io_benchmark(test_path, operation, io_count=4096,
                            queue_depth=1):
    if operation not in ("read", "write"):
        raise ValueError("Random I/O operation must be read or write.")
    if not 1 <= queue_depth <= 32:
        raise ValueError("Storage queue depth must be between 1 and 32.")
    if not 1 <= io_count <= 100_000:
        raise ValueError("Storage I/O count must be between 1 and 100000.")

    file_size = test_path.stat().st_size
    block = os.urandom(4096)
    latencies = []
    lock = threading.Lock()
    benchmark_started = time.perf_counter()

    def worker(worker_id):
        fd = os.open(test_path, os.O_RDWR | os.O_BINARY)
        worker_latencies = []
        try:
            start_index = worker_id
            while start_index < io_count:
                offset = ((worker_id * 7919 + start_index * 104729)
                          % (file_size // 4096)) * 4096
                started = time.perf_counter()
                os.lseek(fd, offset, os.SEEK_SET)
                if operation == "write":
                    written = os.write(fd, block)
                    if written != len(block):
                        raise RuntimeError("Random write completed partially.")
                else:
                    data = os.read(fd, 4096)
                    if len(data) != 4096:
                        raise RuntimeError("Random read completed partially.")
                worker_latencies.append(time.perf_counter() - started)
                start_index += queue_depth
        finally:
            os.close(fd)
        with lock:
            latencies.extend(worker_latencies)

    with ThreadPoolExecutor(max_workers=queue_depth) as executor:
        list(executor.map(worker, range(queue_depth)))
    elapsed = time.perf_counter() - benchmark_started

    if not latencies:
        raise RuntimeError("The random I/O benchmark returned no samples.")
    return {
        "iops": len(latencies) / elapsed,
        "latency_p50_ms": percentile(latencies, 0.50),
        "latency_p95_ms": percentile(latencies, 0.95),
        "latency_p99_ms": percentile(latencies, 0.99),
        "operation_count": len(latencies),
    }


def run_storage_benchmark(directory, size_mib=64, block_mib=1,
                          random_io_count=4096, queue_depth=1):
    directory = Path(directory).expanduser().resolve()
    if not directory.is_dir():
        raise ValueError("Choose an existing folder on the drive to test.")
    if not os.access(directory, os.W_OK):
        raise PermissionError(f"The selected folder is not writable: {directory}")
    if not 16 <= size_mib <= 512:
        raise ValueError("Storage test size must be between 16 and 512 MiB.")

    size_bytes = size_mib * 1024 * 1024
    available_bytes = shutil.disk_usage(directory).free
    if available_bytes < size_bytes + 8 * 1024 * 1024:
        raise OSError(
            f"The selected drive needs at least {size_mib + 8} MiB of free "
            "space for this test."
        )
    if not 1 <= block_mib <= 16:
        raise ValueError("Storage test block size must be between 1 and 16 MiB.")
    if not 1 <= random_io_count <= 100_000:
        raise ValueError("Random I/O count must be between 1 and 100000.")
    if not 1 <= queue_depth <= 32:
        raise ValueError("Storage queue depth must be between 1 and 32.")
    block = os.urandom(block_mib * 1024 * 1024)

    with tempfile.NamedTemporaryFile(
        mode="wb",
        prefix=".speedbench-storage-test-",
        suffix=".tmp",
        dir=directory,
        delete=False
    ) as test_file:
        test_path = Path(test_file.name)
    try:
        write_start = time.perf_counter()
        with test_path.open("wb") as test_file:
            remaining = size_bytes
            while remaining:
                data = block[:min(len(block), remaining)]
                test_file.write(data)
                remaining -= len(data)
            test_file.flush()
            os.fsync(test_file.fileno())
        write_seconds = time.perf_counter() - write_start

        read_start = time.perf_counter()
        with test_path.open("rb") as test_file:
            while test_file.read(len(block)):
                pass
        read_seconds = time.perf_counter() - read_start

        random_read = run_random_io_benchmark(
            test_path,
            "read",
            io_count=random_io_count,
            queue_depth=queue_depth,
        )
        random_write = run_random_io_benchmark(
            test_path,
            "write",
            io_count=random_io_count,
            queue_depth=queue_depth,
        )
    finally:
        test_path.unlink(missing_ok=True)

    if write_seconds <= 0 or read_seconds <= 0:
        raise RuntimeError("The storage benchmark returned an invalid duration.")

    mib = size_bytes / (1024 * 1024)
    return {
        "directory": str(directory),
        "size_mib": size_mib,
        "write_mib_s": mib / write_seconds,
        "read_mib_s": mib / read_seconds,
        "write_seconds": write_seconds,
        "read_seconds": read_seconds,
        "queue_depth": queue_depth,
        "random_read_iops": random_read["iops"],
        "random_read_latency_p50_ms": random_read["latency_p50_ms"],
        "random_read_latency_p95_ms": random_read["latency_p95_ms"],
        "random_read_latency_p99_ms": random_read["latency_p99_ms"],
        "random_write_iops": random_write["iops"],
        "random_write_latency_p50_ms": random_write["latency_p50_ms"],
        "random_write_latency_p95_ms": random_write["latency_p95_ms"],
        "random_write_latency_p99_ms": random_write["latency_p99_ms"],
        "random_io_count": random_io_count,
    }


def run_cpu_workload_benchmark(iterations=1_000_000, thread_count=1):
    if not 10_000 <= iterations <= 100_000_000:
        raise ValueError("CPU workload iterations must be between 10000 and 100000000.")
    if not 1 <= thread_count <= 512:
        raise ValueError("CPU workload thread count must be between 1 and 512.")

    payload = os.urandom(4 * 1024 * 1024)
    compressible = bytes((index % 251 for index in range(4 * 1024 * 1024)))

    def timed_workload(workload):
        start = time.perf_counter()
        workload()
        return time.perf_counter() - start

    def integer_workload():
        value = 1
        for index in range(iterations):
            value = (value * 33 + index) & 0xFFFFFFFF
        if value == -1:
            raise RuntimeError("Invalid integer workload.")

    def floating_workload():
        value = 0.1
        for index in range(iterations):
            value = (value * 1.0000001 + math.sin(index)) * 0.999999
        if not math.isfinite(value):
            raise RuntimeError("Invalid floating-point workload.")

    def cryptographic_workload():
        digest = hashlib.sha256(payload)
        for _ in range(32):
            digest.update(digest.digest())
        if digest.hexdigest() == "":
            raise RuntimeError("Invalid cryptographic workload.")

    def compression_workload():
        compressed = zlib.compress(compressible, level=6)
        if len(compressed) <= 0:
            raise RuntimeError("Invalid compression workload.")

    def physics_workload():
        x = 0.5
        y = 0.25
        for index in range(iterations):
            angle = (index % 3600) * 0.001
            x = x * 0.99 + math.sin(angle) * 0.01
            y = y * 0.99 + math.cos(angle) * 0.01
        if not math.isfinite(x + y):
            raise RuntimeError("Invalid physics workload.")

    workloads = {
        "integer_ops": integer_workload,
        "floating_ops": floating_workload,
        "crypto": cryptographic_workload,
        "compression": compression_workload,
        "physics": physics_workload,
    }
    durations = {}
    with ThreadPoolExecutor(max_workers=min(thread_count, 5)) as executor:
        futures = {
            name: executor.submit(timed_workload, workload)
            for name, workload in workloads.items()
        }
        durations = {
            name: future.result()
            for name, future in futures.items()
        }

    return {
        "iterations": iterations,
        "thread_count": thread_count,
        "integer_score": iterations / durations["integer_ops"] / 1_000_000,
        "floating_score": iterations / durations["floating_ops"] / 1_000_000,
        "crypto_mib_s": (len(payload) / (1024 * 1024) * 32)
                         / durations["crypto"],
        "compression_mib_s": (len(compressible) / (1024 * 1024))
                             / durations["compression"],
        "physics_score": iterations / durations["physics"] / 1_000_000,
        "duration_ms": {
            name: duration * 1000
            for name, duration in durations.items()
        },
    }


def run_memory_benchmark(size_mib=128, repetitions=5):
    if not 16 <= size_mib <= 1024:
        raise ValueError("Memory test size must be between 16 and 1024 MiB.")
    if not 1 <= repetitions <= 10:
        raise ValueError("Memory benchmark repetitions must be between 1 and 10.")

    size_bytes = size_mib * 1024 * 1024
    source = bytearray(os.urandom(size_bytes))
    destination = bytearray(size_bytes)
    mib = size_bytes / (1024 * 1024)

    write_times = []
    copy_times = []
    read_times = []
    zero_block = bytes(size_bytes)
    for _ in range(repetitions):
        start = time.perf_counter()
        destination[:] = zero_block
        write_times.append(time.perf_counter() - start)

        start = time.perf_counter()
        destination[:] = source
        copy_times.append(time.perf_counter() - start)

        start = time.perf_counter()
        checksum = sum(destination[::4096])
        read_times.append(time.perf_counter() - start)
        if checksum < 0:
            raise RuntimeError("Memory benchmark returned an invalid result.")

    write_median = sorted(write_times)[len(write_times) // 2]
    copy_median = sorted(copy_times)[len(copy_times) // 2]
    read_median = sorted(read_times)[len(read_times) // 2]
    if min(write_median, copy_median, read_median) <= 0:
        raise RuntimeError("The memory benchmark returned an invalid duration.")

    return {
        "size_mib": size_mib,
        "write_mib_s": mib / write_median,
        "copy_mib_s": mib / copy_median,
        "read_mib_s": (mib / 256) / read_median,
        "repetitions": repetitions,
    }


def run_network_benchmark(size_mib=16):
    if not 1 <= size_mib <= 256:
        raise ValueError("Network test size must be between 1 and 256 MiB.")

    payload = os.urandom(size_mib * 1024 * 1024)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        server.settimeout(10)
        address = server.getsockname()

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
            client.settimeout(10)
            client.connect(address)
            connection, _ = server.accept()

            try:
                start = time.perf_counter()
                received = 0
                receive_error = []

                def receive_payload():
                    nonlocal received
                    try:
                        while received < len(payload):
                            chunk = connection.recv(
                                min(1024 * 1024, len(payload) - received)
                            )
                            if not chunk:
                                raise RuntimeError(
                                    "Loopback connection closed early."
                                )
                            received += len(chunk)
                    except Exception as error:
                        receive_error.append(error)

                receiver = threading.Thread(
                    target=receive_payload,
                    daemon=True
                )
                receiver.start()
                sent = 0
                while sent < len(payload):
                    sent += client.send(payload[sent:])
                receiver.join(timeout=10)
                if receiver.is_alive():
                    raise RuntimeError("Loopback receive timed out.")
                if receive_error:
                    raise receive_error[0]
                elapsed = time.perf_counter() - start
            finally:
                connection.close()

    if elapsed <= 0:
        raise RuntimeError("The network benchmark returned an invalid duration.")

    mebibits = size_mib * 8
    return {
        "size_mib": size_mib,
        "mbps": mebibits / elapsed,
        "duration_ms": elapsed * 1000,
    }
