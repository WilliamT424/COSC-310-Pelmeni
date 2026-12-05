// The only place the sign-in token is kept. It lasts as long as the browser tab.
const PelmeniAuth = (() => {
    const tokenKey = "pelmeniCustomerToken";

    function getToken() {
        return sessionStorage.getItem(tokenKey);
    }

    function isLoggedIn() {
        return getToken() !== null;
    }

    function setToken(token) {
        sessionStorage.setItem(tokenKey, token);
        window.dispatchEvent(new Event("authchange"));
    }

    function logout() {
        sessionStorage.removeItem(tokenKey);
        window.dispatchEvent(new Event("authchange"));
    }

    return { getToken, isLoggedIn, setToken, logout };
})();
