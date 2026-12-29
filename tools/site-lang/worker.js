// Serves LANG.openrattle.org from the one Pages site, as Wikipedia does:
// https://en.openrattle.org/ is the English site, and openrattle.org's home and
// articles forward there. On another language host "/" is the page in that
// language; styles, scripts, images, fonts, robots.txt and the IndexNow key are
// the same files everywhere, and every other path forwards to the English host.
const SAME = /\.(css|js|svg|png|ico|woff2)$|^\/robots\.txt$|^\/[0-9a-f]{32}\.txt$/;
export default {
  fetch(request) {
    const url = new URL(request.url);
    const lang = url.hostname.split(".")[0];
    const home = url.pathname === "/";
    if (url.hostname === "openrattle.org" || (lang !== "en" && !home && !SAME.test(url.pathname))) {
      url.hostname = "en.openrattle.org";
      return Response.redirect(url.toString(), 301);
    }
    // A Worker's request to its own zone goes to the site, not back through this Worker.
    url.hostname = "openrattle.org";
    if (home && lang !== "en") url.pathname = `/${lang}/`;
    return fetch(new Request(url, request));
  },
};
