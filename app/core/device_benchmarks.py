import os
import shutil
import socket
import tempfile
import threading
import time
from pathlib import Path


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


def run_storage_benchmark(directory, size_mib=64, block_mib=1):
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
