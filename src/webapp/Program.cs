using AirHeaterWeb.Data;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddRazorPages();

// Velg datakilde: demo (utvikling uten DB) eller SQL (lokal SQL Server / Azure SQL)
if (builder.Configuration.GetValue<bool>("UseDemoData"))
    builder.Services.AddSingleton<IMeasurementRepository, DemoMeasurementRepository>();
else
    builder.Services.AddScoped<IMeasurementRepository, SqlMeasurementRepository>();

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error"); // ingen stack traces til brukeren i produksjon
    app.UseHsts();
}

app.UseHttpsRedirection();

// Enkle sikkerhetshoder
app.Use(async (ctx, next) =>
{
    ctx.Response.Headers["X-Content-Type-Options"] = "nosniff";
    ctx.Response.Headers["X-Frame-Options"] = "DENY";
    ctx.Response.Headers["Referrer-Policy"] = "no-referrer";
    ctx.Response.Headers["Content-Security-Policy"] =
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:";
    await next();
});

app.UseStaticFiles();
app.UseRouting();
app.MapRazorPages();

// Lese-API for grafen (JSON). Inndata valideres og begrenses.
app.MapGet("/api/measurements", async (string? process, int? minutes, IMeasurementRepository repo, CancellationToken ct) =>
{
    var names = await repo.GetProcessNamesAsync(ct);
    var p = process is not null && names.Contains(process) ? process : names.FirstOrDefault();
    if (p is null) return Results.Ok(Array.Empty<object>());
    var m = Math.Clamp(minutes ?? 10, 1, 1440);
    return Results.Ok(await repo.GetMeasurementsAsync(p, m, ct));
});

app.Run();
