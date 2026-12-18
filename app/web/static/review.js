"use strict";
document.addEventListener("DOMContentLoaded", () => {
  const rows = document.getElementById("line-rows");
  const count = document.getElementById("line-count");
  if (!rows || !count) return;
  document.getElementById("add-line")?.addEventListener("click", () => {
    const index = Number(count.value);
    const row = document.createElement("tr");
    row.innerHTML =
      `<td><input name="line_description_${index}"></td>` +
      `<td><input class="mono" name="line_hsn_${index}"></td>` +
      `<td><input class="num" name="line_quantity_${index}"></td>` +
      `<td><input name="line_unit_${index}"></td>` +
      `<td><input class="num" name="line_taxable_${index}"></td>` +
      `<td><input class="num" name="line_rate_${index}"></td>` +
      `<td><button type="button" class="remove-line btn-secondary btn-sm">Remove</button></td>`;
    rows.append(row);
    count.value = String(index + 1);
  });
  rows.addEventListener("click", (event) => {
    if (event.target instanceof HTMLElement && event.target.matches(".remove-line")) {
      event.target.closest("tr")?.remove();
    }
  });
});
