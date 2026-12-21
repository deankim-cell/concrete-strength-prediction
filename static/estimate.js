// Florida budget estimate tab and contractor request letter
(function () {
  const $ = id => document.getElementById(id);
  const money = n => "$" + Math.round(n).toLocaleString("en-US");
  const range = r => `${money(r.low)} – ${money(r.high)}`;

  // ── Tabs ────────────────────────────────────────────────
  document.querySelectorAll(".tab").forEach(tab => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach(t => {
        const active = t === tab;
        t.classList.toggle("active", active);
        t.setAttribute("aria-selected", active);
        $(t.dataset.panel).hidden = !active;
      });
    });
  });

  // ── Choice chips ────────────────────────────────────────
  document.querySelectorAll(".chips").forEach(group => {
    group.addEventListener("click", event => {
      const chip = event.target.closest(".chip");
      if (!chip) return;
      group.querySelectorAll(".chip").forEach(c => c.classList.toggle("active", c === chip));
      $(group.dataset.target).value = chip.dataset.value;
    });
  });
  $("e-area").addEventListener("input", () => {
    document.querySelectorAll('[data-target="e-area"] .chip').forEach(c =>
      c.classList.toggle("active", c.dataset.value === $("e-area").value));
  });

  // ── Estimate ────────────────────────────────────────────
  let last = null;   // latest successful estimate

  function showError(message) {
    $("e-error").textContent = message;
    $("e-error").hidden = !message;
  }

  $("estimate-form").addEventListener("submit", async event => {
    event.preventDefault();
    const btn = $("e-btn");
    const payload = {
      zip: $("e-zip").value.trim(),
      area: $("e-area").value,
      floors: $("e-floors").value,
      finish: $("e-finish").value,
      lot: $("e-lot").value,
      custom_psf: $("e-psf").value,
    };
    btn.disabled = true;
    btn.textContent = "Calculating…";
    showError("");
    try {
      const res = await fetch("/api/estimate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Request failed.");
      last = data;
      render(data);
    } catch (e) {
      last = null;
      $("e-result").hidden = true;
      $("e-placeholder").hidden = false;
      showError(e instanceof TypeError || e instanceof SyntaxError
        ? "Could not reach the server. Please try again in a minute."
        : e.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Estimate Budget";
    }
  });

  function render(d) {
    $("e-placeholder").hidden = true;
    $("e-result").hidden = false;
    $("e-meta").textContent =
      `ZIP ${d.zip} · ${d.area.toLocaleString("en-US")} sq ft · ${d.floors} floor(s) · ` +
      (d.custom_price ? "your price per sq ft" : `${d.finish_name} finish`) + ` · ${d.lot_name}`;
    $("e-range").textContent = range(d.total);
    $("e-land").textContent = d.land.mid === 0 ? "$0 (owned)" : money(d.land.mid);
    $("e-build").textContent = money(d.build.mid);
    $("e-contingency").textContent = money(d.contingency);
    $("e-budget").textContent = money(d.budget);

    $("e-land-basis").textContent = d.land.mid === 0
      ? "You said you already own the land, so it is left out."
      : `Land range ${range(d.land)}. Rough rule: ${d.zip_exact ? "this ZIP's" : "the nearby area's"} ` +
        `median home value (${money(d.zip_median_value)}) times the 13.7% lot share of a new home price. ` +
        "It is not the price of a specific lot, so check real listings." +
        (d.zip_exact ? "" : " This ZIP has no data, so nearby ZIP codes were used.") +
        (d.zip_top_coded ? " Home values here are $2,000,000 or more, so the real land cost is likely higher." : "");
    $("e-basis").textContent = d.custom_price
      ? `Construction uses the $${d.price_per_sqft.toFixed(2)} per sq ft you entered.`
      : `Construction uses $${d.price_per_sqft.toFixed(2)} per sq ft: the Census 2025 median for contractor-built homes in the South region, ` +
        "adjusted for finish level. It is one value for all of Florida. Floors are not priced.";

    const max = Math.max(...d.breakdown.map(row => row.amount));
    $("e-breakdown").replaceChildren(...d.breakdown.map(row => {
      const el = document.createElement("div");
      el.className = "stage-row";
      const name = document.createElement("span");
      name.textContent = row.name;
      const track = document.createElement("div");
      track.className = "cost-bar-track";
      const fill = document.createElement("div");
      fill.className = "cost-bar-fill stage-fill";
      fill.style.width = (row.amount / max * 100) + "%";
      track.appendChild(fill);
      const value = document.createElement("span");
      value.className = "stage-val";
      value.textContent = money(row.amount);
      el.append(name, track, value);
      return el;
    }));

    $("e-excluded").replaceChildren(...d.not_included.map(text => {
      const li = document.createElement("li");
      li.textContent = text;
      return li;
    }));
    $("letter").value = buildLetter();
    $("copy-status").textContent = "";
  }

  // ── Contractor request letter ───────────────────────────
  function buildLetter() {
    const d = last;
    const field = (label, id) => `- ${label}: ${$(id).value.trim() || "[please fill in]"}`;
    return [
      "Subject: Request for estimate - new single-family home",
      "",
      "Hello,",
      "",
      "I am planning to build a new home and would like an estimate.",
      "",
      "PROJECT",
      `- Location: Florida, ZIP ${d.zip}`,
      `- Land: ${d.land.mid === 0 ? "I own the lot" : "not purchased yet"}`,
      `- Living area: about ${d.area.toLocaleString("en-US")} sq ft`,
      `- Floors: ${d.floors}`,
      `- Finish level: ${d.finish_name}`,
      field("Bedrooms / bathrooms", "l-rooms"),
      field("Foundation", "l-foundation"),
      field("Garage", "l-garage"),
      field("Drawings / plans", "l-plans"),
      field("Target move-in", "l-date"),
      `- Rough construction budget: ${money(d.build.low)} to ${money(d.build.high)}, excluding land`,
      "",
      "PLEASE INCLUDE",
      "1. Itemized cost by stage (site work, foundation, framing, exterior, systems, interior)",
      "2. What is included and what is excluded",
      "3. Allowances for cabinets, flooring, fixtures and appliances",
      "4. Fixed price or cost-plus, and the payment schedule",
      "5. Who handles permits, impact fees and utility connections",
      "6. Wind-load, flood-zone and energy-code requirements for this site",
      "7. Expected start date and construction duration",
      "8. License number, insurance and warranty terms",
      "9. How long this estimate stays valid",
      "",
      "Please also tell me when I can expect the estimate.",
      "",
      "Thank you,",
    ].join("\n");
  }

  document.querySelectorAll(".letter-field").forEach(input => {
    input.addEventListener("input", () => {
      if (last) $("letter").value = buildLetter();
    });
  });

  $("copy-btn").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("letter").value);
      $("copy-status").textContent = "Copied.";
    } catch (e) {
      $("letter").select();
      $("copy-status").textContent = "Press Ctrl+C to copy the selected text.";
    }
  });
})();
