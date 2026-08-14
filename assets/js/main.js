const KEY = "hengzhun-leads";
const MAIL_TO = (window.MENHU_CONFIG && window.MENHU_CONFIG.mailTo) || "";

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

function fieldLabel(key) {
  const map = {
    name: "联系人",
    title: "职务",
    phone: "联系电话",
    email: "工作邮箱",
    org: "单位名称",
    type: "实验室类型",
    current: "目前管理方式",
    volume: "样品规模",
    priority: "最想先解决的事",
    pilot: "试点科室",
    need: "补充说明",
    kind: "申请类型",
  };
  return map[key] || key;
}

async function sendToMail(entry) {
  if (!MAIL_TO || MAIL_TO.includes("YOUR_QQ")) {
    throw new Error("请先在 assets/js/config.js 中填写你的 QQ 邮箱");
  }

  const payload = {
    _subject: `【衡准LIMS共建申请】${entry.org || ""} - ${entry.name || ""}`,
    _template: "table",
    _captcha: "false",
    kind: entry.kind || "pilot",
  };

  Object.keys(entry).forEach((key) => {
    if (key === "kind") return;
    payload[fieldLabel(key)] = entry[key] || "（未填）";
  });

  const res = await fetch(`https://formsubmit.co/ajax/${encodeURIComponent(MAIL_TO)}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    throw new Error("邮件发送失败");
  }

  return res.json();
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
