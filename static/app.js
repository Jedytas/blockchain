for (const button of document.querySelectorAll("[data-open]")) {
  button.onclick = () => document.getElementById(button.dataset.open).showModal();
}
for (const button of document.querySelectorAll(".close")) {
  button.onclick = () => button.closest("dialog").close();
}

async function submitForm(event) {
  event.preventDefault();
  const form = event.target;
  const button = event.submitter;
  if (form.dataset.confirm && !confirm(form.dataset.confirm)) return;
  button.disabled = true;
  try {
    const response = await fetch(form.dataset.url, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(Object.fromEntries(new FormData(form)))
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    if (response.status === 201) location.assign("/samples/" + data.id);
    else location.reload();
  } catch (error) {
    button.disabled = false;
    const message = document.getElementById("notice");
    const modal = form.closest("dialog");
    (modal || document.body).append(message);
    message.hidden = false;
    message.textContent = error.message || "Не удалось выполнить запрос";
    setTimeout(() => { message.hidden = true; }, 5000);
  }
}

for (const form of document.querySelectorAll("form[data-url]")) {
  form.onsubmit = submitForm;
}
