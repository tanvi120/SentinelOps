
import socket
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import aiohttp

from core.config import settings
from core.url_security import resolve_and_validate_url, UnsafeURL


@dataclass
class SafeHTTPResponse:
    status_code: int
    text: str
    headers: dict
    url: str

    def json(self):
        import json
        return json.loads(self.text)


class PinnedResolver(aiohttp.abc.AbstractResolver):
    """Resolve a hostname only to previously validated IP addresses."""

    def __init__(self, hostname, addresses):
        self.hostname = hostname
        self.addresses = addresses

    async def resolve(
        self,
        host,
        port=0,
        family=socket.AF_UNSPEC
    ):
        if host.lower().rstrip(".") != self.hostname:
            raise OSError("Unexpected hostname requested")

        results = []

        for address in self.addresses:
            ip = socket.inet_pton(
                socket.AF_INET if ":" not in address else socket.AF_INET6,
                address
            )

            address_family = (
                socket.AF_INET6 if ":" in address else socket.AF_INET
            )

            if family not in (socket.AF_UNSPEC, address_family):
                continue

            results.append({
                "hostname": host,
                "host": address,
                "port": port,
                "family": address_family,
                "proto": 0,
                "flags": 0
            })

        if not results:
            raise OSError("No validated IP address available")

        return results

    async def close(self):
        pass


async def safe_get(
    url: str,
    timeout_seconds: float = 5.0,
    max_redirects: int = 5
) -> SafeHTTPResponse:
    """Perform a GET request using validated and pinned IP addresses."""

    current_url = url

    for redirect_count in range(max_redirects + 1):

        validated = resolve_and_validate_url(
            current_url,
            allowed_hosts=settings.SSRF_ALLOWED_HOSTS
        )

        parsed = urlsplit(validated["url"])

        resolver = PinnedResolver(
            validated["hostname"],
            validated["addresses"]
        )

        connector = aiohttp.TCPConnector(
            resolver=resolver,
            use_dns_cache=False
        )

        timeout = aiohttp.ClientTimeout(
            total=timeout_seconds
        )

        try:
            async with aiohttp.ClientSession(
                connector=connector,
                timeout=timeout,
                trust_env=False
            ) as session:

                async with session.get(
                    validated["url"],
                    allow_redirects=False
                ) as response:

                    if response.status in (
                        301, 302, 303, 307, 308
                    ):
                        location = response.headers.get("Location")

                        if not location:
                            raise UnsafeURL(
                                "Redirect response has no destination"
                            )

                        if redirect_count >= max_redirects:
                            raise UnsafeURL(
                                "Maximum redirect limit exceeded"
                            )

                        current_url = urljoin(
                            validated["url"],
                            location
                        )

                        continue

                    body = await response.text()

                    return SafeHTTPResponse(
                        status_code=response.status,
                        text=body,
                        headers=dict(response.headers),
                        url=str(response.url)
                    )

        except aiohttp.InvalidURL as error:
            raise UnsafeURL("Invalid request URL") from error

    raise UnsafeURL("Maximum redirect limit exceeded")
