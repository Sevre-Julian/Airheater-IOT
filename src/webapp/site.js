// Henter måledata fra /api/measurements og tegner graf. Oppdateres hvert 10. sekund.
(function () {
    const canvas = document.getElementById("tempChart");
    if (!canvas || typeof Chart === "undefined") return;

    const process = canvas.dataset.process;
    const minutes = canvas.dataset.minutes;
    let chart;

    async function load() {
        const url = `/api/measurements?process=${encodeURIComponent(process)}&minutes=${encodeURIComponent(minutes)}`;
        const res = await fetch(url);
        if (!res.ok) return;
        const data = await res.json();
        // Tynn ut data for ytelse (maks ~1000 punkter)
        const step = Math.max(1, Math.ceil(data.length / 1000));
        const d = data.filter((_, i) => i % step === 0);
        const labels = d.map(x => new Date(x.timeUtc).toLocaleTimeString());
        const sets = [
            { label: "Temperatur (filtrert) °C", data: d.map(x => x.temperatureFiltered), borderWidth: 2, pointRadius: 0, yAxisID: "y" },
            { label: "Setpunkt °C", data: d.map(x => x.setpoint), borderDash: [6, 4], borderWidth: 1.5, pointRadius: 0, yAxisID: "y" },
            { label: "Pådrag u [V]", data: d.map(x => x.controlSignal), borderWidth: 1, pointRadius: 0, yAxisID: "y1" }
        ];
        if (!chart) {
            chart = new Chart(canvas, {
                type: "line",
                data: { labels, datasets: sets },
                options: {
                    animation: false, interaction: { mode: "index", intersect: false },
                    scales: {
                        y: { title: { display: true, text: "°C" } },
                        y1: { position: "right", min: 0, max: 5, title: { display: true, text: "V" }, grid: { drawOnChartArea: false } },
                        x: { ticks: { maxTicksLimit: 10 } }
                    }
                }
            });
        } else {
            chart.data.labels = labels;
            sets.forEach((s, i) => chart.data.datasets[i].data = s.data);
            chart.update();
        }
    }

    load();
    setInterval(load, 10000);
})();
