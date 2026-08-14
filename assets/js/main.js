const KEY = "hengzhun-leads";
const API_URL = (window.MENHU_CONFIG && window.MENHU_CONFIG.apiUrl) || "/api/apply";

const toast = document.getElementById("toast");
const leadModal = document.getElementById("lead-modal");

function showToast(text) {
  toast.textContent = text;
  toast.hidden = false;
  setTimeout(() => {
    toast.hidden = true;
  }, 3600);
}

function openModal() {
  leadModal.hidden = false;
}

function closeModals() {
  leadModal.hidden = true;
}

function saveLead(entry) {
  const list = JSON.parse(localStorage.getItem(KEY) || "[]");
  list.unshift({ ...entry, createdAt: new Date().toISOString() });
  localStorage.setItem(KEY, JSON.stringify(list));
}

async function sendToMail(entry) {
  const res = await fetch(API_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(entry),
  });

  let payload = {};
  try {
    payload = await res.json();
  } catch (_) {
    payload = {};
  }

  if (!res.ok || payload.ok === false) {
    throw new Error(payload.error || "邮件发送失败");
  }

  return payload;
}

document.querySelectorAll("[data-open]").forEach((btn) => {
  btn.addEventListener("click", () => {
    openModal();
  });
});

document.querySelectorAll("[data-close]").forEach((btn) => {
  btn.addEventListener("click", closeModals);
});

leadModal.addEventListener("click", (event) => {
  if (event.target === leadModal) closeModals();
});

document.getElementById("lead-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const submitBtn = form.querySelector('[type="submit"]');
  const data = Object.fromEntries(new FormData(form));
  const entry = { kind: "pilot", ...data };

  saveLead(entry);

  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = "提交中…";
  }

  try {
    await sendToMail(entry);
    form.reset();
    closeModals();
    showToast("申请已发送到邮箱。匹配后将在 1–2 个工作日内联系。");
  } catch (err) {
    console.error(err);
    showToast(err.message || "邮件发送失败，申请已先保存在本机。");
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "提交申请";
    }
  }
});
