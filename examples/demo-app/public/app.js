// Borrow, renew, return, pay fines, sign in and sign out. Every action calls the JSON API with the
// session cookie; the server applies the rules and the page shows its message.
const toast = document.querySelector('[data-testid="toast"]');
const alertBox = document.querySelector('[data-testid="alert"]');

function show(element, text) {
  element.textContent = text;
  element.hidden = false;
}

function clearMessages() {
  for (const element of [toast, alertBox]) {
    element.textContent = '';
    element.hidden = true;
  }
}

async function post(path, body) {
  const response = await fetch(path, {
    method: 'POST',
    credentials: 'same-origin',
    headers: body ? { 'Content-Type': 'application/json', Accept: 'application/json' } : { Accept: 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  return { ok: response.ok, data };
}

/** Shows `message` after the page reloads, so the new state and the message appear together. */
function reloadWith(message) {
  sessionStorage.setItem('flash', message);
  window.location.reload();
}

const flash = sessionStorage.getItem('flash');
if (flash) {
  sessionStorage.removeItem('flash');
  show(toast, flash);
}

const actions = {
  async borrow(button) {
    const { ok, data } = await post('/api/loans', { bookId: button.dataset.bookId });
    if (!ok) return { failed: data };
    return reloadWith(`Borrowed "${button.dataset.bookTitle}". Due on ${data.dueOn}.`);
  },
  async renew(button) {
    const { ok, data } = await post(`/api/loans/${button.dataset.loanId}/renew`);
    if (!ok) return { failed: data };
    return reloadWith(`Renewed "${button.dataset.bookTitle}". New due date: ${data.dueOn}.`);
  },
  async return(button) {
    const { ok, data } = await post(`/api/loans/${button.dataset.loanId}/return`);
    if (!ok) return { failed: data };
    const fine = data.fine > 0 ? ` A fine of ${data.fine.toFixed(2)} was added.` : '';
    return reloadWith(`Returned "${button.dataset.bookTitle}".${fine}`);
  },
  async 'pay-fines'() {
    const { ok, data } = await post('/api/members/me/fines/pay');
    if (!ok) return { failed: data };
    return reloadWith(`Paid ${data.paid.toFixed(2)} in fines.`);
  },
  async logout() {
    await post('/api/auth/logout');
    window.location.assign('/');
    return null;
  },
};

document.addEventListener('click', async (event) => {
  const button = event.target.closest('button[data-action]');
  if (!button || !(button.dataset.action in actions)) return;
  clearMessages();
  button.disabled = true;
  try {
    const result = await actions[button.dataset.action](button);
    if (result && 'failed' in result) {
      show(alertBox, result.failed?.error?.message ?? 'Something went wrong. Try again.');
      button.disabled = false;
    }
  } catch {
    show(alertBox, 'The library could not be reached. Check your connection and try again.');
    button.disabled = false;
  }
});

const loginForm = document.querySelector('[data-testid="login-form"]');
if (loginForm) {
  loginForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    clearMessages();
    const form = new FormData(loginForm);
    const { ok, data } = await post('/api/auth/login', { email: form.get('email'), password: form.get('password') });
    if (ok) {
      window.location.assign(loginForm.dataset.next || '/loans');
    } else {
      show(alertBox, data?.error?.message ?? 'Sign-in failed. Try again.');
    }
  });
}
