
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <random>
#include <string>
#include <vector>

using Clock = std::chrono::steady_clock;
using Data = std::vector<int>;

// =====================================================
// MERGE SORT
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
// QUICK SORT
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
// HEAP SORT
// =====================================================

void sift_down(Data& values, int root, int count)
{
    while (true)
    {
        int largest = root;
        int left = 2 * root + 1;
        int right = 2 * root + 2;

        if (left < count && values[left] > values[largest])
            largest = left;

        if (right < count && values[right] > values[largest])
            largest = right;

        if (largest == root)
            return;

        std::swap(values[root], values[largest]);

        root = largest;
    }
}

void heap_sort(Data& values)
{
    int count = static_cast<int>(values.size());

    for (int start = count / 2; start > 0; --start)
        sift_down(values, start - 1, count);

    for (int end = count; end > 1; --end)
    {
        std::swap(values[0], values[end - 1]);
        sift_down(values, 0, end - 1);
    }
}

// =====================================================
// STANDARD LIBRARY SORT
// =====================================================

void standard_sort(Data& values)
{
    std::sort(values.begin(), values.end());
}

// =====================================================
// VALIDATION
// =====================================================

bool verify_sorted(const Data& values)
{
    return std::is_sorted(values.begin(), values.end());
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
    SortFunction sort_function
)
{
    for (int run = 0; run < warmup_runs; ++run)
    {
        Data values = original;
        Data temp(values.size());

        sort_function(values, temp);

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

        sort_function(values, temp);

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

Data generate_dataset(int size, unsigned int seed)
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

    return values;
}

// =====================================================
// RUN ONE DATASET
// =====================================================

bool run_dataset_benchmark(
    int dataset_size,
    int warmup_runs,
    int repetitions
)
{
    std::cout << "\n";
    std::cout << "====================================\n";
    std::cout << "DATASET SIZE: "
              << dataset_size
              << " NUMBERS\n";
    std::cout << "====================================\n\n";

    std::cout << "Generating dataset...\n";

    Data original = generate_dataset(dataset_size, 12345);

    std::cout << "Dataset generated successfully!\n\n";

    bool success = true;

    // Merge Sort
    std::cout << "Running Merge Sort...\n";

    double merge_time = benchmark_sort(
        original,
        warmup_runs,
        repetitions,
        [](Data& values, Data& temp)
        {
            merge_sort(
                values,
                temp,
                0,
                static_cast<int>(values.size())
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
        [](Data& values, Data&)
        {
            quick_sort(
                values,
                0,
                static_cast<int>(values.size())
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
        [](Data& values, Data&)
        {
            heap_sort(values);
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
        [](Data& values, Data&)
        {
            standard_sort(values);
        }
    );

    std::cout << "std::sort median: "
              << std_time << " ms\n\n";

    if (std_time < 0)
        success = false;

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

    if (success)
        std::cout << "\nAll algorithms passed verification.\n";
    else
        std::cout << "\nOne or more algorithms failed verification!\n";

    return success;
}

// =====================================================
// MAIN
// =====================================================

int main(int argc, char* argv[])
{
    // Make output visible immediately when piped to Python.
    std::cout.setf(std::ios::unitbuf);
    std::cerr.setf(std::ios::unitbuf);

    const int warmup_runs = 1;
    const int repetitions = 5;

    std::vector<int> dataset_sizes;

    const std::vector<int> available_sizes = {
        100000,
        1000000,
        10000000
    };

    // No arguments means run all datasets.
    if (argc == 1)
    {
        dataset_sizes = available_sizes;
    }
    else
    {
        for (int i = 1; i < argc; ++i)
        {
            try
            {
                int requested_size = std::stoi(argv[i]);

                if (std::find(
                    available_sizes.begin(),
                    available_sizes.end(),
                    requested_size
                ) == available_sizes.end())
                {
                    std::cerr
                        << "Invalid dataset size: "
                        << argv[i] << "\n";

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
    }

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
    std::cout << "Algorithms: 4\n";
    std::cout << "Dataset sizes: " << dataset_sizes.size() << "\n";
    std::cout << "Execution mode: Single-threaded\n";

    std::cout << "\nStarting benchmarks...\n";

    bool all_successful = true;

    for (int size : dataset_sizes)
    {
        bool result = run_dataset_benchmark(
            size,
            warmup_runs,
            repetitions
        );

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
