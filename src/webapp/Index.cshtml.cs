using AirHeaterWeb.Data;
using AirHeaterWeb.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;

namespace AirHeaterWeb.Pages;

public class IndexModel(IMeasurementRepository repo) : PageModel
{
    public static readonly int[] AllowedMinutes = [5, 10, 30, 60, 240, 1440];

    [BindProperty(SupportsGet = true)] public string? Process { get; set; }
    [BindProperty(SupportsGet = true)] public int Minutes { get; set; } = 10;

    public IReadOnlyList<string> ProcessNames { get; private set; } = [];
    public IReadOnlyList<Measurement> Data { get; private set; } = [];
    public Measurement? Latest => Data.Count > 0 ? Data[^1] : null;
    public MeasurementStats? Stats { get; private set; }

    public async Task OnGetAsync(CancellationToken ct)
    {
        // Hviteliste-validering av inndata
        if (!AllowedMinutes.Contains(Minutes)) Minutes = 10;
        ProcessNames = await repo.GetProcessNamesAsync(ct);
        if (Process is null || !ProcessNames.Contains(Process)) Process = ProcessNames.FirstOrDefault();
        if (Process is null) return;

        Data = await repo.GetMeasurementsAsync(Process, Minutes, ct);
        if (Data.Count > 0)
        {
            Stats = new MeasurementStats(
                Data.Count,
                Data.Min(d => d.TemperatureFiltered),
                Data.Max(d => d.TemperatureFiltered),
                Math.Round(Data.Average(d => d.TemperatureFiltered), 2),
                Math.Round(Data.Average(d => Math.Abs(d.Setpoint - d.TemperatureFiltered)), 2));
        }
    }
}
