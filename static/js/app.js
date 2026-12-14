const kind = document.getElementById("kind");
if (kind) {
  const updateFields = () => {
    const bp = kind.value === "Blood Pressure";
    document.getElementById("primaryLabel").innerHTML = bp
      ? 'Systolic (mmHg)<input type="number" name="value" step="any" min="1" required placeholder="e.g. 120">'
      : 'Blood sugar (mg/dL)<input type="number" name="value" step="any" min="1" required placeholder="e.g. 110">';
    document.getElementById("secondLabel").style.display = bp ? "" : "none";
    const second = document.querySelector('[name="second_value"]');
    second.required = bp;
    if (!bp) second.value = "";
  };
  kind.addEventListener("change", updateFields);
  updateFields();
}

const canvas = document.getElementById("healthChart");
if (canvas) {
  let chart;
  const selector = document.getElementById("chartKind");
  async function loadChart() {
    const response = await fetch(`/api/readings?kind=${encodeURIComponent(selector.value)}`);
    const data = await response.json();
    const labels = data.map(x => x.date);
    const datasets = [{
      label: selector.value === "Blood Pressure" ? "Systolic" : "Blood sugar",
      data: data.map(x => x.value), tension: .35, borderWidth: 2
    }];
    if (selector.value === "Blood Pressure") {
      datasets.push({label:"Diastolic", data:data.map(x=>x.second), tension:.35, borderWidth:2});
    }
    if (chart) chart.destroy();
    chart = new Chart(canvas, {
      type: "line",
      data: {labels, datasets},
      options: {responsive:true, maintainAspectRatio:false,
        plugins:{legend:{position:"bottom"}},
        scales:{y:{beginAtZero:false}, x:{ticks:{maxRotation:0, autoSkip:true}}}}
    });
  }
  selector.addEventListener("change", loadChart);
  loadChart();
}
