
import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURL(ValueError):
    """Raised when a URL points to an untrusted destination."""


def _is_safe_ip(address: str, trusted_host: bool) -> bool:
    ip = ipaddress.ip_address(address)

    if ip.is_global:
        return True

    if trusted_host and (ip.is_private or ip.is_loopback):
        return True

    return False


def resolve_and_validate_url(url: str, allowed_hosts=None):
    """Validate an HTTP URL and return its approved destination IPs."""

    if not isinstance(url, str) or not url.strip():
        raise UnsafeURL("URL must not be empty")

    try:
        parsed = urlsplit(url.strip())

        scheme = parsed.scheme.lower()

        if scheme not in ("http", "https"):
            raise UnsafeURL("Only HTTP and HTTPS URLs are allowed")

        if not parsed.hostname:
            raise UnsafeURL("URL must contain a hostname")

        if parsed.username is not None or parsed.password is not None:
            raise UnsafeURL("URLs containing credentials are not allowed")

        if parsed.fragment:
            raise UnsafeURL("URL fragments are not allowed")

        hostname = parsed.hostname.rstrip(".").lower()
        hostname = hostname.encode("idna").decode("ascii")

        port = parsed.port

        if port is not None and not (1 <= port <= 65535):
            raise UnsafeURL("Invalid port")

    except (ValueError, UnicodeError) as error:
        if isinstance(error, UnsafeURL):
            raise

        raise UnsafeURL("Malformed URL") from error

    trusted_hosts = {
        host.strip().lower().rstrip(".")
        for host in (allowed_hosts or [])
        if host.strip()
    }

    trusted_host = hostname in trusted_hosts

    try:
        literal_ip = ipaddress.ip_address(hostname)
        addresses = [str(literal_ip)]

    except ValueError:
        try:
            results = socket.getaddrinfo(
                hostname,
                port or (443 if scheme == "https" else 80),
                type=socket.SOCK_STREAM
            )

            addresses = sorted({
                result[4][0].split("%")[0]
                for result in results
            })

        except socket.gaierror as error:
            raise UnsafeURL(
                "Hostname could not be resolved"
            ) from error

    if not addresses:
        raise UnsafeURL("Hostname resolved to no IP addresses")

    for address in addresses:
        try:
            if not _is_safe_ip(address, trusted_host):
                raise UnsafeURL(
                    "URL resolves to a private or restricted IP address"
                )

        except ValueError as error:
            if isinstance(error, UnsafeURL):
                raise

            raise UnsafeURL("Invalid resolved IP address") from error

    return {
        "url": url.strip(),
        "hostname": hostname,
        "scheme": scheme,
        "port": port or (443 if scheme == "https" else 80),
        "addresses": addresses
    }


def validate_url(url: str, allowed_hosts=None) -> str:
    """Validate a URL without returning its resolved addresses."""

    result = resolve_and_validate_url(
        url,
        allowed_hosts=allowed_hosts
    )

    return result["url"]
