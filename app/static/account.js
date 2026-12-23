const account = document.getElementById("accountDialog");
const form = document.getElementById("accountForm");
const mode = document.getElementById("changeMode");
const submit = document.getElementById("accountSubmit");
const notice = document.getElementById("accountError");
const passwordField = document.getElementById("loginPassword");
const logout = document.getElementById("logoutBtn");
let registering = false;
let refreshRequest;
let onLogin;
account.addEventListener("cancel", event => event.preventDefault());

function clearSession() {
  sessionStorage.removeItem("documind.access");
  sessionStorage.removeItem("documind.refresh");
  location.reload();
}

logout.addEventListener("click", clearSession);
mode.addEventListener("click", () => {
  registering = !registering;
  notice.textContent = "";
  document.getElementById("accountTitle").textContent = submit.textContent =
    registering ? "Hesap oluştur" : "Giriş yap";
  passwordField.autocomplete = registering ? "new-password" : "current-password";
  mode.textContent = registering ? "Mevcut hesabımla giriş yap" : "Yeni hesap oluştur";
});

async function authenticate(path, body) {
  const isForm = body instanceof URLSearchParams;
  const response = await fetch("/api/v1/auth/" + path, {
    method: "POST",
    headers: isForm ? {} : { "Content-Type": "application/json" },
    body: isForm ? body : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "E-posta ve şifreyi kontrol edin.");
  }
  if (data.access_token) {
    sessionStorage.setItem("documind.access", data.access_token);
    sessionStorage.setItem("documind.refresh", data.refresh_token);
    logout.title = data.user.email;
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  submit.disabled = mode.disabled = true;
  notice.textContent = "";
  const email = document.getElementById("loginEmail").value.trim();
  const password = passwordField.value;
  try {
    if (registering) await authenticate("register", { email, password });
    await authenticate("login", new URLSearchParams({ username: email, password }));
    passwordField.value = "";
    account.close();
    await onLogin();
  } catch (err) {
    notice.textContent = err.message;
  } finally {
    submit.disabled = mode.disabled = false;
  }
});

async function apiFetch(url, options = {}) {
  const send = () => fetch(url, {
    ...options,
    headers: { ...options.headers, Authorization: "Bearer " + sessionStorage.getItem("documind.access") },
  });
  let response = await send();
  if (response.status !== 401) return response;
  try {
    refreshRequest ??= authenticate("refresh", {
      refresh_token: sessionStorage.getItem("documind.refresh"),
    }).finally(() => { refreshRequest = null; });
    await refreshRequest;
    response = await send();
    if (response.status === 401) clearSession();
  } catch (err) {
    clearSession();
    throw err;
  }
  return response;
}

function startSession(load) {
  onLogin = load;
  if (sessionStorage.getItem("documind.access")) load();
  else account.showModal();
}
