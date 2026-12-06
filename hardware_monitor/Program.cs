
using System.Text.Json;
using LibreHardwareMonitor.Hardware;

namespace SpeedBenchHardwareMonitor;

internal class Program
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    };

    private static volatile bool _running = true;

    private static void Main()
    {
        var computer = new Computer
        {
            IsCpuEnabled = true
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
                        if (hardware.HardwareType != HardwareType.Cpu)
                            continue;

                        foreach (var sensor in hardware.Sensors)
                        {
                            sensors.Add(new
                            {
                                hardware = hardware.Name,
                                name = sensor.Name,
                                type = sensor.SensorType.ToString(),

                                value = sensor.Value.HasValue
                                    ? (double?)Math.Round(sensor.Value.Value, 2)
                                    : null,

                                unit = GetUnit(sensor.SensorType)
                            });
                        }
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

    private static string GetUnit(SensorType type)
    {
        return type switch
        {
            SensorType.Temperature => "°C",
            SensorType.Clock => "MHz",
            SensorType.Load => "%",
            SensorType.Power => "W",
            SensorType.Voltage => "V",
            SensorType.Fan => "RPM",
            _ => ""
        };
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
