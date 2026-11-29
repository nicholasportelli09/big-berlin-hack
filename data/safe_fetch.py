"""Downloads for the data and photo scripts: HTTPS only, only from these official hosts, redirects included."""
import urllib.parse
import urllib.request

HOSTS = frozenset({
    "data.geo.admin.ch",  # swisstopo: catalogue and height tiles
    "wms.geo.admin.ch",  # swisstopo: aerial photo
    "overpass-api.de",  # OpenStreetMap outlines
    "copernicus-dem-30m.s3.amazonaws.com",  # Copernicus heights outside Switzerland
    "commons.wikimedia.org",  # photo search
    "upload.wikimedia.org",  # photos
    "thumb.wikimedia.org",  # photos, small
})


def check_url(url):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS or parts.port not in (None, 443):
        raise ValueError(f"refusing to download from {parts.scheme}://{parts.netloc}")
    return url


class CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, check_url(newurl))


OPENER = urllib.request.build_opener(CheckedRedirects)


def open_url(url, timeout, headers=None):
    return OPENER.open(urllib.request.Request(check_url(url), headers=headers or {}), timeout=timeout)
