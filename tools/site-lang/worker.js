// Serves LANG.openrattle.org from the one Pages site: "/" is the page in that
// language (en: the main page), every other path is the same file as on openrattle.org.
export default {
  fetch(request) {
    const url = new URL(request.url);
    const lang = url.hostname.split(".")[0];
    if (url.pathname === "/" && lang !== "en") url.pathname = `/${lang}/`;
    url.hostname = "openrattle.org";
    return fetch(new Request(url, request));
  },
};
