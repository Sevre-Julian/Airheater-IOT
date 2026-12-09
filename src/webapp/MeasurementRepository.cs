using AirHeaterWeb.Models;
using Microsoft.Data.SqlClient;
using System.Data;

namespace AirHeaterWeb.Data;

public interface IMeasurementRepository
{
    Task<IReadOnlyList<string>> GetProcessNamesAsync(CancellationToken ct = default);
    Task<IReadOnlyList<Measurement>> GetMeasurementsAsync(string processName, int minutes, CancellationToken ct = default);
}

/// <summary>
/// Leser fra viewet dbo.MEASUREMENT_DATA med brukeren airheater_reader (kun SELECT på viewet).
/// Alle verdier fra brukeren sendes som SQL-parametre – aldri som strengsammensetting –
/// slik at SQL-injeksjon ikke er mulig.
/// </summary>
public class SqlMeasurementRepository(IConfiguration config) : IMeasurementRepository
{
    private const int MaxRows = 20000; // beskytter mot svært store spørringer

    private readonly string _connStr = config.GetConnectionString("AirHeaterDb")
        ?? throw new InvalidOperationException("ConnectionStrings:AirHeaterDb mangler");

    public async Task<IReadOnlyList<string>> GetProcessNamesAsync(CancellationToken ct = default)
    {
        const string sql = "SELECT DISTINCT ProcessName FROM dbo.MEASUREMENT_DATA ORDER BY ProcessName";
        var list = new List<string>();
        await using var conn = new SqlConnection(_connStr);
        await conn.OpenAsync(ct);
        await using var cmd = new SqlCommand(sql, conn);
        await using var rdr = await cmd.ExecuteReaderAsync(ct);
        while (await rdr.ReadAsync(ct))
            list.Add(rdr.GetString(0));
        return list;
    }

    public async Task<IReadOnlyList<Measurement>> GetMeasurementsAsync(string processName, int minutes, CancellationToken ct = default)
    {
        const string sql = """
            SELECT TOP (@MaxRows) MeasurementTimeUtc, TemperatureFiltered, TemperatureRaw,
                   ControlSignal, Setpoint, OperatingMode
            FROM dbo.MEASUREMENT_DATA
            WHERE ProcessName = @ProcessName
              AND MeasurementTimeUtc >= DATEADD(MINUTE, -@Minutes, SYSUTCDATETIME())
            ORDER BY MeasurementTimeUtc DESC
            """;

        var list = new List<Measurement>();
        await using var conn = new SqlConnection(_connStr);
        await conn.OpenAsync(ct);
        await using var cmd = new SqlCommand(sql, conn);
        cmd.Parameters.Add("@MaxRows", SqlDbType.Int).Value = MaxRows;
        cmd.Parameters.Add("@ProcessName", SqlDbType.NVarChar, 50).Value = processName;
        cmd.Parameters.Add("@Minutes", SqlDbType.Int).Value = minutes;

        await using var rdr = await cmd.ExecuteReaderAsync(ct);
        while (await rdr.ReadAsync(ct))
        {
            list.Add(new Measurement(
                DateTime.SpecifyKind(rdr.GetDateTime(0), DateTimeKind.Utc), rdr.GetDecimal(1), rdr.GetDecimal(2),
                rdr.GetDecimal(3), rdr.GetDecimal(4), rdr.GetByte(5)));
        }
        list.Reverse(); // eldst først for plott
        return list;
    }
}

/// <summary>Demodata for utvikling uten database (UseDemoData = true).</summary>
public class DemoMeasurementRepository : IMeasurementRepository
{
    public Task<IReadOnlyList<string>> GetProcessNamesAsync(CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<string>>(["AirHeater-PI5-01"]);

    public Task<IReadOnlyList<Measurement>> GetMeasurementsAsync(string processName, int minutes, CancellationToken ct = default)
    {
        var rnd = new Random(1);
        var now = DateTime.UtcNow;
        int n = minutes * 60;
        var list = new List<Measurement>(n);
        double y = 21.5;
        for (int k = 0; k < n; k++)
        {
            double r = k < n / 2 ? 28 : 32;
            double u = Math.Clamp(0.6 * (r - y) + (r - 21.5) / 3.5, 0, 5);
            y += 1.0 / 22.0 * (-y + 3.5 * u + 21.5);
            var noisy = y + (rnd.NextDouble() - 0.5) * 0.3;
            list.Add(new Measurement(now.AddSeconds(k - n), (decimal)Math.Round(y, 2),
                (decimal)Math.Round(noisy, 2), (decimal)Math.Round(u, 3), (decimal)r, 1));
        }
        return Task.FromResult<IReadOnlyList<Measurement>>(list);
    }
}
