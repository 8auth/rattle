// Serves LANG.openrattle.org from the one Pages site. "/" is the page in that
// language. Styles, scripts, images, fonts, robots.txt and the IndexNow key are
// the same files as on openrattle.org. Every other path, and every path on
// en.openrattle.org, redirects to openrattle.org, so each page has one address.
const SAME = /\.(css|js|svg|png|ico|woff2)$|^\/robots\.txt$|^\/[0-9a-f]{32}\.txt$/;
export default {
  fetch(request) {
    const url = new URL(request.url);
    const lang = url.hostname.split(".")[0];
    const home = url.pathname === "/";
    url.hostname = "openrattle.org";
    if (lang === "en" || (!home && !SAME.test(url.pathname))) return Response.redirect(url.toString(), 301);
    if (home) url.pathname = `/${lang}/`;
    return fetch(new Request(url, request));
  },
};
