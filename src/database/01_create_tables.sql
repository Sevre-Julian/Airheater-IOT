/* =====================================================================
   Air Heater – databaseskjema (Azure SQL Database / SQL Server)
   Kjør i Azure Data Studio / SSMS / Azure-portalens Query editor
   koblet til databasen (ikke master).
   ===================================================================== */

-- Prosesser (én rad per Air Heater / kontrollapplikasjon)
IF OBJECT_ID('dbo.PROCESS') IS NULL
CREATE TABLE dbo.PROCESS
(
    ProcessId     INT IDENTITY(1,1) PRIMARY KEY,
    ProcessName   NVARCHAR(50)  NOT NULL UNIQUE,
    Description   NVARCHAR(200) NULL,
    Location      NVARCHAR(100) NULL,
    CreatedUtc    DATETIME2(0)  NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

-- Måledata (tidsserie)
IF OBJECT_ID('dbo.MEASUREMENT') IS NULL
CREATE TABLE dbo.MEASUREMENT
(
    MeasurementId        BIGINT IDENTITY(1,1) PRIMARY KEY,
    ProcessId            INT          NOT NULL REFERENCES dbo.PROCESS(ProcessId),
    MeasurementTimeUtc   DATETIME2(3) NOT NULL,
    TemperatureFiltered  DECIMAL(6,2) NOT NULL,
    TemperatureRaw       DECIMAL(6,2) NOT NULL,
    ControlSignal        DECIMAL(6,3) NOT NULL,   -- u [V]
    Setpoint             DECIMAL(6,2) NOT NULL,
    OperatingMode        TINYINT      NOT NULL,   -- 1 = auto, 2 = manuell
    InsertedUtc          DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT CK_MEASUREMENT_U  CHECK (ControlSignal BETWEEN 0 AND 5),
    CONSTRAINT CK_MEASUREMENT_MODE CHECK (OperatingMode IN (1,2))
);
GO

-- Indeks for raske tidsspørringer i webapplikasjonen
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_MEASUREMENT_Process_Time')
CREATE INDEX IX_MEASUREMENT_Process_Time
    ON dbo.MEASUREMENT (ProcessId, MeasurementTimeUtc DESC)
    INCLUDE (TemperatureFiltered, TemperatureRaw, ControlSignal, Setpoint);
GO

-- Lagret prosedyre for innsetting (brukes av databaseapplikasjonen)
CREATE OR ALTER PROCEDURE dbo.SaveMeasurement
    @ProcessName         NVARCHAR(50),
    @MeasurementTimeUtc  DATETIME2(3),
    @TemperatureFiltered DECIMAL(6,2),
    @TemperatureRaw      DECIMAL(6,2),
    @ControlSignal       DECIMAL(6,3),
    @Setpoint            DECIMAL(6,2),
    @OperatingMode       TINYINT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @ProcessId INT = (SELECT ProcessId FROM dbo.PROCESS WHERE ProcessName = @ProcessName);
    IF @ProcessId IS NULL
        THROW 50001, 'Ukjent prosess. Registrer prosessen i PROCESS-tabellen først.', 1;

    INSERT INTO dbo.MEASUREMENT (ProcessId, MeasurementTimeUtc, TemperatureFiltered,
                                 TemperatureRaw, ControlSignal, Setpoint, OperatingMode)
    VALUES (@ProcessId, @MeasurementTimeUtc, @TemperatureFiltered,
            @TemperatureRaw, @ControlSignal, @Setpoint, @OperatingMode);
END
GO

-- View for webapplikasjonen (lesing)
CREATE OR ALTER VIEW dbo.MEASUREMENT_DATA
AS
SELECT m.MeasurementId, p.ProcessName, m.MeasurementTimeUtc, m.TemperatureFiltered,
       m.TemperatureRaw, m.ControlSignal, m.Setpoint, m.OperatingMode
FROM dbo.MEASUREMENT m
JOIN dbo.PROCESS p ON p.ProcessId = m.ProcessId;
GO

-- Registrer Air Heater-simulatoren på Pi-en
IF NOT EXISTS (SELECT 1 FROM dbo.PROCESS WHERE ProcessName = 'AirHeater-PI5-01')
INSERT INTO dbo.PROCESS (ProcessName, Description, Location)
VALUES ('AirHeater-PI5-01', 'Simulert Air Heater på Raspberry Pi 5', 'Lab');
GO
