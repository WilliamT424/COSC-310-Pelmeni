const PelmeniAuth = (() => {
  const tokenKey = "pelmeniCustomerToken";

  function getToken() {
    return sessionStorage.getItem(tokenKey);
  }

  function setToken(token) {
    if (token) sessionStorage.setItem(tokenKey, token);
    else sessionStorage.removeItem(tokenKey);
    window.dispatchEvent(new Event("authchange"));
  }

  async function login(email, password) {
    const session = await api("/auth/login", jsonRequest("POST", { email, password }));
    setToken(session.access_token);
  }

  return {
    getToken,
    isLoggedIn: () => Boolean(getToken()),
    login,
    getCurrentUser: () => api("/auth/me"),
    logout: () => setToken(null),
  };
})();
