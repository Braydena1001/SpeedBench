
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

using Clock = std::chrono::steady_clock;
using Data = std::vector<int>;

// =====================================================
// DATA STRUCTURES
// =====================================================

struct SortStatistics
{
    uint64_t comparisons = 0;
    uint64_t writes = 0;
    uint64_t swaps = 0;
    uint64_t operations = 0;
};

struct SortEvent
{
    char type;
    int index_a;
    int index_b;
    int value;
};

// =====================================================
// OPERATION RECORDING
// =====================================================

void record_comparison(
    SortStatistics& stats,
    std::vector<SortEvent>* events,
    int index_a,
    int index_b,
    int compared_value = 0
)
{
    ++stats.comparisons;
    ++stats.operations;

    if (events)
    {
        events->push_back({
            'C',
            index_a,
            index_b,
            compared_value
        });
    }
}

void record_write(
    SortStatistics& stats,
    std::vector<SortEvent>* events,
    int index,
    int value
)
{
    ++stats.writes;
    ++stats.operations;

    if (events)
    {
        events->push_back({
            'W',
            index,
            -1,
            value
        });
    }
}

void record_swap(
    SortStatistics& stats,
    std::vector<SortEvent>* events,
    int index_a,
    int index_b
)
{
    if (index_a == index_b)
        return;

    ++stats.swaps;
    stats.writes += 2;
    stats.operations += 2;

    if (events)
    {
        events->push_back({
            'S',
            index_a,
            index_b,
            0
        });
    }
}

// =====================================================
// ORIGINAL MERGE SORT
// Used by timed benchmark.
// =====================================================

void merge_sort(Data& values, Data& temp, int left, int right)
{
    if (right - left <= 1)
        return;

    int middle = left + (right - left) / 2;

    merge_sort(values, temp, left, middle);
    merge_sort(values, temp, middle, right);

    int i = left;
    int j = middle;
    int k = left;

    while (i < middle && j < right)
    {
        if (values[i] <= values[j])
            temp[k++] = values[i++];
        else
            temp[k++] = values[j++];
    }

    while (i < middle)
        temp[k++] = values[i++];

    while (j < right)
        temp[k++] = values[j++];

    for (int p = left; p < right; ++p)
        values[p] = temp[p];
}

// =====================================================
// INSTRUMENTED MERGE SORT
// Used for analysis and visualization.
// =====================================================

void analysis_merge_sort(
    Data& values,
    Data& temp,
    int left,
    int right,
    SortStatistics& stats,
    std::vector<SortEvent>* events = nullptr
)
{
    if (right - left <= 1)
        return;

    int middle = left + (right - left) / 2;

    analysis_merge_sort(
        values, temp, left, middle, stats, events
    );

    analysis_merge_sort(
        values, temp, middle, right, stats, events
    );

    int i = left;
    int j = middle;
    int k = left;

    while (i < middle && j < right)
    {
        record_comparison(stats, events, i, j);

        if (values[i] <= values[j])
        {
            temp[k] = values[i];
            record_write(stats, nullptr, k, values[i]);
            ++i;
        }
        else
        {
            temp[k] = values[j];
            record_write(stats, nullptr, k, values[j]);
            ++j;
        }

        ++k;
    }

    while (i < middle)
    {
        temp[k] = values[i];
        record_write(stats, nullptr, k, values[i]);

        ++i;
        ++k;
    }

    while (j < right)
    {
        temp[k] = values[j];
        record_write(stats, nullptr, k, values[j]);

        ++j;
        ++k;
    }

    for (int p = left; p < right; ++p)
    {
        values[p] = temp[p];

        record_write(stats, events, p, temp[p]);
    }
}

// =====================================================
// ORIGINAL QUICK SORT
// Used by timed benchmark.
// =====================================================

int median_of_three(int a, int b, int c)
{
    if (a < b)
    {
        if (b < c)
            return b;

        if (a < c)
            return c;

        return a;
    }

    if (a < c)
        return a;

    if (b < c)
        return c;

    return b;
}

void quick_sort(Data& values, int low, int high)
{
    while (high - low > 1)
    {
        int middle = low + (high - low) / 2;

        int pivot = median_of_three(
            values[low],
            values[middle],
            values[high - 1]
        );

        int less = low;
        int current = low;
        int greater = high - 1;

        while (current <= greater)
        {
            if (values[current] < pivot)
            {
                std::swap(values[less], values[current]);
                ++less;
                ++current;
            }
            else if (values[current] > pivot)
            {
                std::swap(values[current], values[greater]);
                --greater;
            }
            else
            {
                ++current;
            }
        }

        if (less - low < high - (greater + 1))
        {
            quick_sort(values, low, less);
            low = greater + 1;
        }
        else
        {
            quick_sort(values, greater + 1, high);
            high = less;
        }
    }
}

// =====================================================
// INSTRUMENTED QUICK SORT
// Used for analysis and visualization.
// =====================================================

int analysis_median_of_three(
    int a,
    int b,
    int c,
    SortStatistics& stats
)
{
    ++stats.comparisons;
    ++stats.operations;

    if (a < b)
    {
        ++stats.comparisons;
        ++stats.operations;

        if (b < c)
            return b;

        ++stats.comparisons;
        ++stats.operations;

        if (a < c)
            return c;

        return a;
    }

    ++stats.comparisons;
    ++stats.operations;

    if (a < c)
        return a;

    ++stats.comparisons;
    ++stats.operations;

    if (b < c)
        return c;

    return b;
}

void analysis_quick_sort(
    Data& values,
    int low,
    int high,
    SortStatistics& stats,
    std::vector<SortEvent>* events = nullptr
)
{
    while (high - low > 1)
    {
        int middle = low + (high - low) / 2;

        int pivot = analysis_median_of_three(
            values[low],
            values[middle],
            values[high - 1],
            stats
        );

        int less = low;
        int current = low;
        int greater = high - 1;

        while (current <= greater)
        {
            record_comparison(
                stats,
                events,
                current,
                -1,
                pivot
            );

            if (values[current] < pivot)
            {
                record_swap(
                    stats,
                    events,
                    less,
                    current
                );

                if (less != current)
                    std::swap(values[less], values[current]);

                ++less;
                ++current;
            }
            else
            {
                record_comparison(
                    stats,
                    events,
                    current,
                    -1,
                    pivot
                );

                if (values[current] > pivot)
                {
                    record_swap(
                        stats,
                        events,
                        current,
                        greater
                    );

                    if (current != greater)
                        std::swap(values[current], values[greater]);

                    --greater;
                }
                else
                {
                    ++current;
                }
            }
        }

        if (less - low < high - (greater + 1))
        {
            analysis_quick_sort(
                values,
                low,
                less,
                stats,
                events
            );

            low = greater + 1;
        }
        else
        {
            analysis_quick_sort(
                values,
                greater + 1,
                high,
                stats,
                events
            );

            high = less;
        }
    }
}

// =====================================================
// ORIGINAL HEAP SORT
// Used by timed benchmark.
// =====================================================

void sift_down(Data& values, int offset, int root, int count)
{
    while (true)
    {
        int largest = root;
        int left = 2 * root + 1;
        int right = 2 * root + 2;

        if (
            left < count
            && values[offset + left] > values[offset + largest]
        )
            largest = left;

        if (
            right < count
            && values[offset + right] > values[offset + largest]
        )
            largest = right;

        if (largest == root)
            return;

        std::swap(
            values[offset + root],
            values[offset + largest]
        );

        root = largest;
    }
}

void heap_sort_range(
    Data& values,
    int left,
    int right
)
{
    int count = right - left;

    for (int start = count / 2; start > 0; --start)
        sift_down(values, left, start - 1, count);

    for (int end = count; end > 1; --end)
    {
        std::swap(values[left], values[left + end - 1]);
        sift_down(values, left, 0, end - 1);
    }
}

void heap_sort(Data& values)
{
    heap_sort_range(
        values,
        0,
        static_cast<int>(values.size())
    );
}

// =====================================================
// INSTRUMENTED HEAP SORT
// Used for analysis and visualization.
// =====================================================

void analysis_sift_down(
    Data& values,
    int root,
    int count,
    SortStatistics& stats,
    std::vector<SortEvent>* events = nullptr
)
{
    while (true)
    {
        int largest = root;
        int left = 2 * root + 1;
        int right = 2 * root + 2;

        if (left < count)
        {
            record_comparison(
                stats,
                events,
                left,
                largest
            );

            if (values[left] > values[largest])
                largest = left;
        }

        if (right < count)
        {
            record_comparison(
                stats,
                events,
                right,
                largest
            );

            if (values[right] > values[largest])
                largest = right;
        }

        if (largest == root)
            return;

        record_swap(
            stats,
            events,
            root,
            largest
        );

        std::swap(values[root], values[largest]);

        root = largest;
    }
}

void analysis_heap_sort(
    Data& values,
    SortStatistics& stats,
    std::vector<SortEvent>* events = nullptr
)
{
    int count = static_cast<int>(values.size());

    // Build the max heap.
    for (int start = count / 2; start > 0; --start)
    {
        analysis_sift_down(
            values,
            start - 1,
            count,
            stats,
            events
        );
    }

    // Move the largest element to the end.
    for (int end = count; end > 1; --end)
    {
        record_swap(
            stats,
            events,
            0,
            end - 1
        );

        std::swap(values[0], values[end - 1]);

        analysis_sift_down(
            values,
            0,
            end - 1,
            stats,
            events
        );
    }
}

// =====================================================
// STANDARD LIBRARY SORT
// =====================================================

void standard_sort(Data& values)
{
    std::sort(values.begin(), values.end());
}

void shell_sort(Data& values, int left, int right)
{
    for (int gap = (right - left) / 2; gap > 0; gap /= 2)
    {
        for (int i = left + gap; i < right; ++i)
        {
            int value = values[i];
            int j = i;

            for (; j >= left + gap && values[j - gap] > value; j -= gap)
                values[j] = values[j - gap];

            values[j] = value;
        }
    }
}

void radix_sort(Data& values, int left, int right)
{
    if (right - left < 2)
        return;

    const int shift_count = 32;
    std::vector<unsigned int> output(right - left);

    for (int shift = 0; shift < shift_count; ++shift)
    {
        if (shift % 8 != 0)
            continue;

        std::vector<int> counts(256, 0);

        for (int i = left; i < right; ++i)
        {
            unsigned int value = static_cast<unsigned int>(values[i]) ^ 0x80000000u;
            ++counts[(value >> shift) & 0xFFu];
        }

        int total = 0;
        for (int& count : counts)
        {
            int old_count = count;
            count = total;
            total += old_count;
        }

        for (int i = left; i < right; ++i)
        {
            unsigned int value = static_cast<unsigned int>(values[i]) ^ 0x80000000u;
            output[counts[(value >> shift) & 0xFFu]++] = value ^ 0x80000000u;
        }

        for (int i = left; i < right; ++i)
            values[i] = static_cast<int>(output[i - left]);
    }
}

void tim_sort(Data& values, int left, int right)
{
    const int run_size = 64;

    for (int start = left; start < right; start += run_size)
    {
        int finish = std::min(start + run_size, right);
        for (int i = start + 1; i < finish; ++i)
        {
            int value = values[i];
            int j = i - 1;

            while (j >= start && values[j] > value)
            {
                values[j + 1] = values[j];
                --j;
            }

            values[j + 1] = value;
        }
    }

    Data temp(right - left);

    for (int size = run_size; size < right - left; size *= 2)
    {
        for (int start = left; start < right; start += 2 * size)
        {
            int middle = std::min(start + size, right);
            int finish = std::min(start + 2 * size, right);

            int i = start;
            int j = middle;
            int k = 0;

            while (i < middle && j < finish)
            {
                if (values[i] <= values[j])
                    temp[k++] = values[i++];
                else
                    temp[k++] = values[j++];
            }

            while (i < middle)
                temp[k++] = values[i++];

            while (j < finish)
                temp[k++] = values[j++];

            for (int p = start; p < finish; ++p)
                values[p] = temp[p - start];
        }
    }
}

// =====================================================
// VALIDATION
// =====================================================

bool verify_sorted(const Data& values)
{
    return std::is_sorted(values.begin(), values.end());
}

template <typename SortFunction>
void sort_with_threads(
    Data& values,
    Data& temp,
    int thread_count,
    SortFunction sort_function
)
{
    if (thread_count <= 1 || values.size() < 2)
    {
        sort_function(
            values,
            temp,
            0,
            static_cast<int>(values.size())
        );
        return;
    }

    const int worker_count = std::min(
        thread_count,
        static_cast<int>(values.size())
    );

    std::vector<std::pair<int, int>> ranges;
    std::vector<std::thread> workers;
    ranges.reserve(worker_count);
    workers.reserve(worker_count);

    for (int worker = 0; worker < worker_count; ++worker)
    {
        const int left = static_cast<int>(
            values.size() * worker / worker_count
        );
        const int right = static_cast<int>(
            values.size() * (worker + 1) / worker_count
        );

        ranges.emplace_back(left, right);
    }

    try
    {
        for (const auto& range : ranges)
        {
            workers.emplace_back(
                [&values, &temp, &sort_function, range]()
                {
                    sort_function(
                        values,
                        temp,
                        range.first,
                        range.second
                    );
                }
            );
        }
    }
    catch (...)
    {
        for (std::thread& worker : workers)
            worker.join();

        throw;
    }

    for (std::thread& worker : workers)
        worker.join();

    std::vector<int> run_ends;
    run_ends.reserve(ranges.size());

    for (const auto& range : ranges)
        run_ends.push_back(range.second);

    while (run_ends.size() > 1)
    {
        std::vector<int> merged_run_ends;
        merged_run_ends.reserve((run_ends.size() + 1) / 2);

        for (size_t run = 0; run < run_ends.size(); run += 2)
        {
            if (run + 1 == run_ends.size())
            {
                merged_run_ends.push_back(run_ends[run]);
                continue;
            }

            const int left = run == 0 ? 0 : run_ends[run - 1];
            const int middle = run_ends[run];
            const int right = run_ends[run + 1];

            std::inplace_merge(
                values.begin() + left,
                values.begin() + middle,
                values.begin() + right
            );

            merged_run_ends.push_back(right);
        }

        run_ends = std::move(merged_run_ends);
    }
}

// =====================================================
// MEDIAN
// =====================================================

double median(std::vector<double> times)
{
    std::sort(times.begin(), times.end());

    return times[times.size() / 2];
}

// =====================================================
// BENCHMARK
// =====================================================

template <typename SortFunction>
double benchmark_sort(
    const Data& original,
    int warmup_runs,
    int repetitions,
    int thread_count,
    SortFunction sort_function
)
{
    for (int run = 0; run < warmup_runs; ++run)
    {
        Data values = original;
        Data temp(values.size());

        sort_with_threads(
            values,
            temp,
            thread_count,
            sort_function
        );

        if (!verify_sorted(values))
        {
            std::cerr << "Warm-up verification failed!\n";
            return -1.0;
        }
    }

    std::vector<double> times;

    for (int run = 0; run < repetitions; ++run)
    {
        Data values = original;
        Data temp(values.size());

        auto start = Clock::now();

        sort_with_threads(
            values,
            temp,
            thread_count,
            sort_function
        );

        auto end = Clock::now();

        if (!verify_sorted(values))
        {
            std::cerr << "Benchmark verification failed!\n";
            return -1.0;
        }

        double elapsed =
            std::chrono::duration<double, std::milli>(
                end - start
            ).count();

        times.push_back(elapsed);
    }

    return median(times);
}

// =====================================================
// DATASET GENERATION
// =====================================================

Data generate_dataset(
    int size,
    unsigned int seed,
    const std::string& input_pattern = "random"
)
{
    Data values;

    values.reserve(size);

    std::mt19937 generator(seed);

    std::uniform_int_distribution<int> distribution(
        0,
        1000000
    );

    for (int i = 0; i < size; ++i)
        values.push_back(distribution(generator));

    if (input_pattern == "sorted" ||
        input_pattern == "reverse-sorted" ||
        input_pattern == "nearly-sorted")
    {
        std::sort(values.begin(), values.end());

        if (input_pattern == "reverse-sorted")
        {
            std::reverse(values.begin(), values.end());
        }
        else if (input_pattern == "nearly-sorted" && size > 1)
        {
            std::uniform_int_distribution<int> index_distribution(
                0,
                size - 1
            );
            const int swap_count = std::max(1, size / 100);

            for (int i = 0; i < swap_count; ++i)
            {
                const int first = index_distribution(generator);
                const int second = index_distribution(generator);
                std::swap(values[first], values[second]);
            }
        }
    }
    else if (input_pattern != "random")
    {
        throw std::invalid_argument("Unsupported input pattern.");
    }

    return values;
}

// =====================================================
// COMPACT VISUALIZATION TRACE SYSTEM - V2
// =====================================================

bool write_visualization_trace(
    const std::string& algorithm,
    const Data& initial_values,
    const std::vector<SortEvent>& events,
    const std::string& output_path
)
{
    std::ofstream output(
        output_path,
        std::ios::out | std::ios::trunc
    );

    if (!output.is_open())
    {
        std::cerr << "Could not create visualization trace file.\n";
        return false;
    }

    // Header
    output << "SPEEDBENCH_TRACE_V2\t"
           << algorithm << "\t"
           << initial_values.size() << "\n";

    // Store the initial array only once.
    output << "DATA\t";

    for (size_t i = 0; i < initial_values.size(); ++i)
    {
        if (i > 0)
            output << ",";

        output << initial_values[i];
    }

    output << "\n";

    // Store compact operation records.
    for (const SortEvent& event : events)
    {
        output << event.type << "\t"
               << event.index_a << "\t"
               << event.index_b << "\t"
               << event.value << "\n";
    }

    output.close();

    if (!output)
    {
        std::cerr << "Failed to write visualization trace.\n";
        return false;
    }

    return true;
}

// =====================================================
// VISUALIZATION COMMAND
// =====================================================

bool run_visualization(
    const std::string& algorithm,
    int dataset_size,
    const std::string& output_path,
    const std::string& input_pattern
)
{
    const int sample_size = 128;

    if (dataset_size != 100000 &&
        dataset_size != 1000000 &&
        dataset_size != 10000000)
    {
        std::cerr << "Invalid visualization dataset size.\n";
        return false;
    }

    if (algorithm != "merge" &&
        algorithm != "quick" &&
        algorithm != "heap" &&
        algorithm != "std")
    {
        std::cerr << "Invalid visualization algorithm.\n";
        return false;
    }

    std::cout << "Generating visualization dataset...\n";

    // Reproduce the deterministic benchmark dataset.
    Data original = generate_dataset(
        dataset_size,
        12345,
        input_pattern
    );

    // Use the first 128 values as a representative sample.
    Data initial_values(
        original.begin(),
        original.begin() + sample_size
    );

    Data values = initial_values;
    Data temp;

    std::vector<SortEvent> events;

    SortStatistics stats;

    std::cout << "Recording " << algorithm
              << " compact visualization events...\n";

    if (algorithm == "merge")
    {
        temp.resize(values.size());

        analysis_merge_sort(
            values,
            temp,
            0,
            static_cast<int>(values.size()),
            stats,
            &events
        );
    }
    else if (algorithm == "quick")
    {
        analysis_quick_sort(
            values,
            0,
            static_cast<int>(values.size()),
            stats,
            &events
        );
    }
    else if (algorithm == "heap")
    {
        analysis_heap_sort(
            values,
            stats,
            &events
        );
    }
    else if (algorithm == "std")
    {
        // std::sort does not expose its internal operations.
        // Display its sorted output progressively instead.

        Data sorted_values = values;

        std::sort(
            sorted_values.begin(),
            sorted_values.end()
        );

        for (size_t i = 0; i < values.size(); ++i)
        {
            values[i] = sorted_values[i];

            events.push_back({
                'W',
                static_cast<int>(i),
                -1,
                values[i]
            });
        }
    }

    if (!verify_sorted(values))
    {
        std::cerr << "Visualization sorting verification failed.\n";
        return false;
    }

    if (!write_visualization_trace(
        algorithm,
        initial_values,
        events,
        output_path
    ))
    {
        return false;
    }

    std::cout << "Compact visualization trace generated successfully!\n";
    std::cout << "Algorithm: " << algorithm << "\n";
    std::cout << "Sample size: " << values.size() << "\n";
    std::cout << "Recorded events: " << events.size() << "\n";
    std::cout << "Output: " << output_path << "\n";

    return true;
}

// =====================================================
// FULL DATASET ANALYSIS
// =====================================================

bool run_analysis(
    const Data& original,
    const std::string& algorithm,
    SortStatistics& stats
)
{
    Data values = original;
    Data temp;

    std::cout << "\nRunning " << algorithm
              << " analysis pass...\n";

    if (algorithm == "Merge Sort")
    {
        temp.resize(values.size());

        analysis_merge_sort(
            values,
            temp,
            0,
            static_cast<int>(values.size()),
            stats
        );
    }
    else if (algorithm == "Quick Sort")
    {
        analysis_quick_sort(
            values,
            0,
            static_cast<int>(values.size()),
            stats
        );
    }
    else if (algorithm == "Heap Sort")
    {
        analysis_heap_sort(
            values,
            stats
        );
    }
    else
    {
        std::cerr << "Unknown analysis algorithm.\n";
        return false;
    }

    if (!verify_sorted(values))
    {
        std::cerr << algorithm
                  << " analysis verification failed!\n";
        return false;
    }

    std::cout << algorithm << " analysis complete.\n";
    std::cout << "Comparisons: " << stats.comparisons << "\n";
    std::cout << "Writes:      " << stats.writes << "\n";
    std::cout << "Swaps:       " << stats.swaps << "\n";
    std::cout << "Operations:  " << stats.operations << "\n";

    return true;
}

// =====================================================
// RUN ONE DATASET
// =====================================================

bool run_dataset_benchmark(
    int dataset_size,
    int warmup_runs,
    int repetitions,
    int thread_count,
    const std::string& input_pattern
)
{
    std::cout << "\n";
    std::cout << "====================================\n";
    std::cout << "DATASET SIZE: "
              << dataset_size
              << " NUMBERS\n";
    std::cout << "INPUT PATTERN: "
              << input_pattern
              << "\n";
    std::cout << "====================================\n\n";

    std::cout << "Generating dataset...\n";

    Data original = generate_dataset(dataset_size, 12345, input_pattern);

    std::cout << "Dataset generated successfully!\n\n";

    bool success = true;

    SortStatistics merge_stats;
    SortStatistics quick_stats;
    SortStatistics heap_stats;

    // Merge Sort
    std::cout << "Running Merge Sort...\n";

    double merge_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data& temp, int left, int right)
        {
            merge_sort(
                values,
                temp,
                left,
                right
            );
        }
    );

    std::cout << "Merge Sort median: "
              << merge_time << " ms\n\n";

    if (merge_time < 0)
        success = false;

    // Quick Sort
    std::cout << "Running Quick Sort...\n";

    double quick_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data&, int left, int right)
        {
            quick_sort(
                values,
                left,
                right
            );
        }
    );

    std::cout << "Quick Sort median: "
              << quick_time << " ms\n\n";

    if (quick_time < 0)
        success = false;

    // Heap Sort
    std::cout << "Running Heap Sort...\n";

    double heap_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data&, int left, int right)
        {
            heap_sort_range(values, left, right);
        }
    );

    std::cout << "Heap Sort median: "
              << heap_time << " ms\n\n";

    if (heap_time < 0)
        success = false;

    // std::sort
    std::cout << "Running std::sort...\n";

    double std_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data&, int left, int right)
        {
            std::sort(
                values.begin() + left,
                values.begin() + right
            );
        }
    );

    std::cout << "std::sort median: "
              << std_time << " ms\n\n";

    if (std_time < 0)
        success = false;

    // Shell Sort
    std::cout << "Running Shell Sort...\n";

    double shell_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data&, int left, int right)
        {
            shell_sort(values, left, right);
        }
    );

    std::cout << "Shell Sort median: "
              << shell_time << " ms\n\n";

    if (shell_time < 0)
        success = false;

    // Radix Sort
    std::cout << "Running Radix Sort...\n";

    double radix_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data&, int left, int right)
        {
            radix_sort(values, left, right);
        }
    );

    std::cout << "Radix Sort median: "
              << radix_time << " ms\n\n";

    if (radix_time < 0)
        success = false;

    // TimSort
    std::cout << "Running TimSort...\n";

    double timsort_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        thread_count,
        [](Data& values, Data&, int left, int right)
        {
            tim_sort(values, left, right);
        }
    );

    std::cout << "TimSort median: "
              << timsort_time << " ms\n\n";

    if (timsort_time < 0)
        success = false;

    // =================================================
    // FULL DATASET OPERATION ANALYSIS
    // =================================================

    std::cout << "\n====================================\n";
    std::cout << "FULL DATASET OPERATION ANALYSIS\n";
    std::cout << "====================================\n";

    if (!run_analysis(original, "Merge Sort", merge_stats))
        success = false;

    if (!run_analysis(original, "Quick Sort", quick_stats))
        success = false;

    if (!run_analysis(original, "Heap Sort", heap_stats))
        success = false;

    std::cout << "\nstd::sort operation counts: unavailable "
                 "(standard library internals are not exposed).\n";
    std::cout << "Shell Sort, Radix Sort, and TimSort operation "
                 "counts: unavailable.\n";

    // Summary
    std::cout << "------------------------------------\n";
    std::cout << "RESULTS SUMMARY\n";
    std::cout << "------------------------------------\n";

    std::cout << std::fixed << std::setprecision(4);

    std::cout << "Dataset size: " << dataset_size << "\n";
    std::cout << "Merge Sort: " << merge_time << " ms\n";
    std::cout << "Quick Sort: " << quick_time << " ms\n";
    std::cout << "Heap Sort:  " << heap_time << " ms\n";
    std::cout << "std::sort:  " << std_time << " ms\n";
    std::cout << "Shell Sort: " << shell_time << " ms\n";
    std::cout << "Radix Sort: " << radix_time << " ms\n";
    std::cout << "TimSort:    " << timsort_time << " ms\n";

    if (success)
        std::cout << "\nAll algorithms passed verification.\n";
    else
        std::cout << "\nOne or more algorithms failed verification!\n";

    return success;
}

int run_cpu_stress_test(int duration_seconds, int thread_count)
{
    const auto started = Clock::now();
    const auto deadline = started + std::chrono::seconds(duration_seconds);
    std::vector<uint64_t> checksums(thread_count, 0);
    std::vector<std::thread> workers;
    workers.reserve(thread_count);

    try
    {
        for (int worker = 0; worker < thread_count; ++worker)
        {
            workers.emplace_back([&, worker]()
            {
                uint64_t state =
                    0x9E3779B97F4A7C15ULL
                    ^ static_cast<uint64_t>(worker + 1);

                while (
                    duration_seconds == 0
                    || Clock::now() < deadline
                )
                {
                    for (int operation = 0; operation < 64; ++operation)
                    {
                        state ^= state >> 12;
                        state ^= state << 25;
                        state ^= state >> 27;
                        state *= 0x2545F4914F6CDD1DULL;
                    }
                }

                checksums[worker] = state;
            });
        }
    }
    catch (...)
    {
        for (std::thread& worker : workers)
            worker.join();

        throw;
    }

    for (
        int elapsed = 1;
        duration_seconds == 0 || elapsed <= duration_seconds;
        ++elapsed
    )
    {
        std::this_thread::sleep_until(
            started + std::chrono::seconds(elapsed)
        );

        std::cout << "STRESS_PROGRESS " << elapsed << "\n";
    }

    for (std::thread& worker : workers)
        worker.join();

    uint64_t checksum = 0;

    for (uint64_t worker_checksum : checksums)
        checksum ^= worker_checksum;

    std::cout << "STRESS_COMPLETE "
              << duration_seconds << " "
              << checksum << "\n";

    return 0;
}

// =====================================================
// MAIN
// =====================================================

int main(int argc, char* argv[])
{
    // Make output visible immediately when piped to Python.
    std::cout.setf(std::ios::unitbuf);
    std::cerr.setf(std::ios::unitbuf);

    // -------------------------------------------------
    // SEPARATE VISUALIZATION MODE
    // -------------------------------------------------

    if (argc >= 2 && std::string(argv[1]) == "--visualize")
    {
        if (argc != 5 && argc != 7)
        {
            std::cerr
                << "Usage: SpeedBenchEngine.exe "
                << "--visualize <algorithm> <dataset_size> <output_file> "
                << "[--pattern <pattern>]\n";

            return 2;
        }

        std::string input_pattern = "random";
        if (argc == 7)
        {
            if (std::string(argv[5]) != "--pattern")
            {
                std::cerr << "Expected --pattern after the output file.\n";
                return 2;
            }

            input_pattern = argv[6];
        }

        try
        {
            int dataset_size = std::stoi(argv[3]);

            bool success = run_visualization(
                argv[2],
                dataset_size,
                argv[4],
                input_pattern
            );

            return success ? 0 : 1;
        }
        catch (...)
        {
            std::cerr << "Invalid visualization arguments.\n";
            return 2;
        }
    }

    // -------------------------------------------------
    // CPU STRESS TEST MODE
    // -------------------------------------------------

    if (argc >= 2 && std::string(argv[1]) == "--stress")
    {
        if (argc != 4)
        {
            std::cerr
                << "Usage: SpeedBenchEngine.exe "
                << "--stress <duration_seconds|unlimited> <thread_count>\n";

            return 2;
        }

        try
        {
            const std::string duration_argument = argv[2];
            const int duration_seconds =
                duration_argument == "unlimited"
                    ? 0
                    : std::stoi(duration_argument);
            const int thread_count = std::stoi(argv[3]);

            if (
                (duration_argument != "unlimited"
                    && (duration_seconds < 1 || duration_seconds > 86400))
            )
            {
                std::cerr
                    << "Stress-test duration must be unlimited or between "
                    << "1 and 86400 seconds.\n";

                return 2;
            }

            if (thread_count < 1 || thread_count > 512)
            {
                std::cerr
                    << "Thread count must be between 1 and 512.\n";

                return 2;
            }

            return run_cpu_stress_test(
                duration_seconds,
                thread_count
            );
        }
        catch (const std::exception& error)
        {
            std::cerr
                << "CPU stress test failed: "
                << error.what() << "\n";

            return 1;
        }
    }

    // -------------------------------------------------
    // NORMAL BENCHMARK MODE
    // -------------------------------------------------

    const int warmup_runs = 1;
    const int repetitions = 5;
    int thread_count = 1;
    std::string input_pattern = "random";

    std::vector<int> dataset_sizes;

    const std::vector<int> available_sizes = {
        100000,
        1000000,
        10000000
    };

    // No dataset arguments means run all datasets.
    bool has_dataset_argument = false;

    for (int i = 1; i < argc; ++i)
    {
        const std::string argument = argv[i];

        if (argument == "--threads")
        {
            if (i + 1 >= argc)
            {
                std::cerr << "Missing thread count after --threads.\n";
                return 2;
            }

            try
            {
                thread_count = std::stoi(argv[++i]);

                if (thread_count < 1 || thread_count > 512)
                {
                    std::cerr
                        << "Thread count must be between 1 and 512.\n";
                    return 2;
                }
            }
            catch (...)
            {
                std::cerr << "Invalid thread count.\n";
                return 2;
            }

            continue;
        }

        if (argument == "--pattern")
        {
            if (i + 1 >= argc)
            {
                std::cerr << "Missing input pattern after --pattern.\n";
                return 2;
            }

            input_pattern = argv[++i];
            if (input_pattern != "random" &&
                input_pattern != "sorted" &&
                input_pattern != "reverse-sorted" &&
                input_pattern != "nearly-sorted")
            {
                std::cerr
                    << "Unsupported input pattern: "
                    << input_pattern << "\n";
                return 2;
            }

            continue;
        }

        has_dataset_argument = true;

        try
        {
            int requested_size = std::stoi(argument);

            if (std::find(
                available_sizes.begin(),
                available_sizes.end(),
                requested_size
            ) == available_sizes.end())
            {
                std::cerr
                    << "Invalid dataset size: "
                    << argument << "\n";

                return 2;
            }

            if (std::find(
                dataset_sizes.begin(),
                dataset_sizes.end(),
                requested_size
            ) == dataset_sizes.end())
            {
                dataset_sizes.push_back(requested_size);
            }
        }
        catch (...)
        {
            std::cerr << "Invalid dataset argument.\n";
            return 2;
        }
    }

    if (!has_dataset_argument)
        dataset_sizes = available_sizes;

    if (dataset_sizes.empty())
    {
        std::cerr << "No dataset sizes selected.\n";
        return 2;
    }

    std::cout << "====================================\n";
    std::cout << "          SPEEDBENCH ENGINE\n";
    std::cout << "====================================\n";

    std::cout << "\nBenchmark configuration:\n";
    std::cout << "Warm-up runs: " << warmup_runs << "\n";
    std::cout << "Measured repetitions: " << repetitions << "\n";
    std::cout << "Algorithms: 7\n";
    std::cout << "Dataset sizes: " << dataset_sizes.size() << "\n";
    std::cout << "Input pattern: " << input_pattern << "\n";
    if (thread_count == 1)
        std::cout << "Execution mode: Single-threaded\n";
    else
        std::cout << "Execution mode: Multi-threaded ("
                  << thread_count << " threads)\n";

    std::cout << "\nStarting benchmarks...\n";

    bool all_successful = true;

    for (int size : dataset_sizes)
    {
        bool result = false;

        try
        {
            result = run_dataset_benchmark(
                size,
                warmup_runs,
                repetitions,
                thread_count,
                input_pattern
            );
        }
        catch (const std::exception& error)
        {
            std::cerr
                << "Benchmark failed: "
                << error.what() << "\n";
        }

        if (!result)
            all_successful = false;
    }

    std::cout << "\n====================================\n";

    if (all_successful)
    {
        std::cout << "       ALL BENCHMARKS COMPLETE\n";
    }
    else
    {
        std::cout << "       BENCHMARK VERIFICATION FAILED\n";
    }

    std::cout << "====================================\n";

    return all_successful ? 0 : 1;
}
