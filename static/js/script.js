document.addEventListener("DOMContentLoaded", function () {
  const stateSelect = document.getElementById("state");
  const districtSelect = document.getElementById("district");
  const complexSelect = document.getElementById("complex");
  const form = document.getElementById("scraperForm");
  const statusDiv = document.getElementById("status");
  const resultsDiv = document.getElementById("results");

  // Load states on page load
  fetch("/api/states")
    .then((res) => res.json())
    .then((states) => {
      states.forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s.code;
        opt.textContent = s.name;
        stateSelect.appendChild(opt);
      });
    })
    .catch(() => showStatus("❌ Failed to load states", "error"));

  // When a state is selected, load its districts
  stateSelect.addEventListener("change", () => {
    districtSelect.innerHTML = '<option value="">Select District</option>';
    complexSelect.innerHTML = '<option value="">Select Court Complex</option>';

    const stateCode = stateSelect.value;
    if (!stateCode) return;

    fetch(`/api/districts/${stateCode}`)
      .then((res) => res.json())
      .then((districts) => {
        districts.forEach((d) => {
          const opt = document.createElement("option");
          opt.value = d.code;
          opt.textContent = d.name;
          districtSelect.appendChild(opt);
        });
      })
      .catch(() => showStatus("❌ Failed to load districts", "error"));
  });

  // When a district is selected, load complexes
  districtSelect.addEventListener("change", () => {
    complexSelect.innerHTML = '<option value="">Select Court Complex</option>';

    const districtCode = districtSelect.value;
    if (!districtCode) return;

    fetch(`/api/complexes/${districtCode}`)
      .then((res) => res.json())
      .then((complexes) => {
        complexes.forEach((c) => {
          const opt = document.createElement("option");
          opt.value = c.code;
          opt.textContent = c.name;
          complexSelect.appendChild(opt);
        });
      })
      .catch(() => showStatus("❌ Failed to load court complexes", "error"));
  });

  // Form submission - trigger backend scraping
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    resultsDiv.innerHTML = "";
    showStatus("⏳ Fetching cause list PDFs... please wait", "loading");

    const data = {
      state: stateSelect.value,
      district: districtSelect.value,
      complex: complexSelect.value,
      date: document.getElementById("date").value,
    };

    fetch("/api/scrape", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    })
      .then((res) => res.json())
      .then((result) => {
        if (result.success) {
          showStatus("✅ Cause lists downloaded successfully!", "success");
          renderResults(result.files);
        } else {
          showStatus("⚠️ " + result.message, "error");
        }
      })
      .catch(() => showStatus("❌ Failed to fetch cause lists", "error"));
  });

  function renderResults(files) {
    resultsDiv.innerHTML = "<h3>Downloaded Files:</h3>";
    const list = document.createElement("ul");
    files.forEach((file) => {
      const li = document.createElement("li");
      const link = document.createElement("a");
      link.href = file.path;
      link.textContent = file.name;
      link.target = "_blank";
      li.appendChild(link);
      list.appendChild(li);
    });
    resultsDiv.appendChild(list);
  }

  function showStatus(msg, type) {
    statusDiv.textContent = msg;
    statusDiv.className = type;
  }
});
