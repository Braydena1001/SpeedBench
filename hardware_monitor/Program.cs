
using System.Text.Json;
using LibreHardwareMonitor.Hardware;

namespace SpeedBenchHardwareMonitor;

internal class Program
{
    private const float MaximumTemperatureCelsius = 150;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private static volatile bool _running = true;

    private static void Main()
    {
        var computer = new Computer
        {
            IsCpuEnabled = true,
            IsGpuEnabled = true,
            IsMotherboardEnabled = true,
            IsMemoryEnabled = true,
            IsStorageEnabled = true
        };

        try
        {
            Console.CancelKeyPress += (_, e) =>
            {
                e.Cancel = true;
                _running = false;
            };

            computer.Open();

            while (_running)
            {
                try
                {
                    computer.Accept(new UpdateVisitor());

                    var sensors = new List<object>();

                    foreach (var hardware in computer.Hardware)
                    {
                        AddTemperatureSensors(sensors, hardware);

                        foreach (var subHardware in hardware.SubHardware)
                            AddTemperatureSensors(sensors, subHardware);
                    }

                    var output = new
                    {
                        timestamp = DateTimeOffset.UtcNow,
                        sensors
                    };

                    Console.WriteLine(
                        JsonSerializer.Serialize(output, JsonOptions)
                    );

                    Console.Out.Flush();
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine(ex.Message);
                }

                Thread.Sleep(1000);
            }
        }
        finally
        {
            computer.Close();
        }
    }

    private static void AddTemperatureSensors(
        List<object> sensors,
        IHardware hardware)
    {
        string? category = GetHardwareCategory(hardware.HardwareType);
        if (category is null)
            return;

        foreach (ISensor sensor in hardware.Sensors)
        {
            if (sensor.SensorType != SensorType.Temperature
                || IsTemperatureThreshold(sensor.Name))
            {
                continue;
            }

            sensors.Add(new
            {
                category,
                hardware = hardware.Name,
                hardwareType = hardware.HardwareType.ToString(),
                name = sensor.Name,
                type = sensor.SensorType.ToString(),
                value = GetSensorValue(sensor),
                unit = "°C"
            });
        }
    }

    private static string? GetHardwareCategory(HardwareType type)
    {
        string typeName = type.ToString();
        if (string.Equals(typeName, "Cpu", StringComparison.OrdinalIgnoreCase))
            return "CPU";
        if (typeName.StartsWith("Gpu", StringComparison.OrdinalIgnoreCase))
            return "GPU";
        if (string.Equals(typeName, "Storage", StringComparison.OrdinalIgnoreCase))
            return "Drive";
        if (string.Equals(typeName, "Memory", StringComparison.OrdinalIgnoreCase))
            return "RAM";
        return null;
    }

    private static bool IsTemperatureThreshold(string name)
    {
        return name.Contains("limit", StringComparison.OrdinalIgnoreCase)
            || name.Contains("threshold", StringComparison.OrdinalIgnoreCase)
            || name.Contains("warning", StringComparison.OrdinalIgnoreCase)
            || name.Contains("critical", StringComparison.OrdinalIgnoreCase)
            || name.Contains("resolution", StringComparison.OrdinalIgnoreCase);
    }

    private static double? GetSensorValue(ISensor sensor)
    {
        if (sensor.Value is not float value || !float.IsFinite(value))
            return null;

        if (sensor.SensorType == SensorType.Temperature
            && (value <= 0 || value > MaximumTemperatureCelsius))
        {
            return null;
        }

        return Math.Round(value, 2);
    }
}

internal sealed class UpdateVisitor : IVisitor
{
    public void VisitComputer(IComputer computer)
    {
        computer.Traverse(this);
    }

    public void VisitHardware(IHardware hardware)
    {
        hardware.Update();

        foreach (var subHardware in hardware.SubHardware)
            subHardware.Accept(this);
    }

    public void VisitSensor(ISensor sensor) { }

    public void VisitParameter(IParameter parameter) { }
}
