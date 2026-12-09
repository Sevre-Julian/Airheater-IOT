/* =====================================================================
   Brukere med minste nødvendige rettigheter (least privilege)
   - Ikke bruk serveradministratoren (tilsvarer "sa") i applikasjonene.
   - Azure SQL: "contained database users" opprettes direkte i databasen
     (kjør i airheaterdb, ikke i master).
   - Skriptet kan kjøres flere ganger: finnes brukeren fra før, settes
     bare passordet på nytt, og rettighetene gis på nytt.
   - Bytt ut passordene med sterke, unike passord (min. 16 tegn). Ikke sjekk
     dem inn i Git. Lagre dem i miljøvariabler / App Service-konfig / Key Vault.
   ===================================================================== */

-- 1) Databaseapplikasjonen: kan KUN kjøre innsettingsprosedyren
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'airheater_writer')
    CREATE USER airheater_writer WITH PASSWORD = '<<BYTT-UT-STERKT-PASSORD-1>>';
ELSE
    ALTER USER airheater_writer WITH PASSWORD = '<<BYTT-UT-STERKT-PASSORD-1>>';

GRANT EXECUTE ON OBJECT::dbo.SaveMeasurement TO airheater_writer;

-- 2) Webapplikasjonen: kan KUN lese viewet
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'airheater_reader')
    CREATE USER airheater_reader WITH PASSWORD = '<<BYTT-UT-STERKT-PASSORD-2>>';
ELSE
    ALTER USER airheater_reader WITH PASSWORD = '<<BYTT-UT-STERKT-PASSORD-2>>';

GRANT SELECT ON OBJECT::dbo.MEASUREMENT_DATA TO airheater_reader;

-- Kontroll: brukere og rettigheter
SELECT pr.name AS Bruker, pe.permission_name AS Rettighet, OBJECT_NAME(pe.major_id) AS Objekt
FROM sys.database_permissions pe
JOIN sys.database_principals pr ON pe.grantee_principal_id = pr.principal_id
WHERE pr.name LIKE 'airheater%';

/* Verifiser at leserbrukeren IKKE når tabellen direkte:
   EXECUTE AS USER = 'airheater_reader';
   SELECT TOP 5 * FROM dbo.MEASUREMENT_DATA;   -- OK
   SELECT TOP 5 * FROM dbo.MEASUREMENT;        -- skal feile (permission denied)
   REVERT;
*/
