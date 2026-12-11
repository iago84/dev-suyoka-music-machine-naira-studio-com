"""Logica del sistema de actualizaciones (ver DOCS/ACTUALIZACIONES.md).

`compare_versions` y `update_response` son el nucleo reutilizado tanto por
`/releases/latest` como por `/validate`.
"""

from __future__ import annotations

from .models import Release


def _parts(v: str) -> list[int]:
    core = (v or "").split("+")[0].split("-")[0]
    out = []
    for n in core.split("."):
        try:
            out.append(int(n))
        except ValueError:
            out.append(0)
    while len(out) < 3:
        out.append(0)
    return out[:3]


def compare_versions(a: str, b: str) -> int:
    """Semver: -1 (a<b), 0 (igual), 1 (a>b)."""
    pa, pb = _parts(a), _parts(b)
    for x, y in zip(pa, pb):
        if x > y:
            return 1
        if x < y:
            return -1
    ra, rb = "-" in (a or ""), "-" in (b or "")
    if ra and not rb:
        return -1
    if rb and not ra:
        return 1
    if a == b:
        return 0
    return -1 if (a or "") < (b or "") else 1


def latest_release(product, channel: str = "stable", platform: str | None = None) -> Release | None:
    """Release mas reciente no retirada del producto/canal (y plataforma si aplica)."""
    qs = Release.objects.filter(product=product, channel=channel, yanked=False)
    if platform:
        qs = qs.filter(platform__in=[platform, Release.PLATFORM_ANY])
    releases = list(qs)
    if not releases:
        return None
    best = releases[0]
    for r in releases[1:]:
        if compare_versions(r.version, best.version) > 0:
            best = r
    return best


def artifact_dict(release: Release) -> dict:
    return {
        "platform": release.platform,
        "arch": release.arch,
        "kind": release.kind,
        "url": release.download_url,
        "sha256": release.sha256,
        "size_bytes": release.size_bytes,
    }


def latest_dict(release: Release, only_platform: str | None = None) -> dict:
    siblings = Release.objects.filter(
        product=release.product,
        version=release.version,
        channel=release.channel,
        yanked=False,
    )
    if only_platform:
        siblings = siblings.filter(platform__in=[only_platform, Release.PLATFORM_ANY])
    return {
        "version": release.version,
        "released_at": release.released_at.isoformat(),
        "mandatory": release.mandatory,
        "min_supported_version": release.min_supported_version,
        "yanked": release.yanked,
        "changelog_md": release.changelog_md,
        "artifacts": [artifact_dict(r) for r in siblings],
    }


def update_response(
    product,
    current: str,
    channel: str = "stable",
    platform: str | None = None,
    entitled: bool = True,
    upd_until=None,
) -> dict:
    """Respuesta estandar de `/releases/latest`.

    `upd_until` es la fecha (o None = de por vida) hasta la que el entitlement
    cubre actualizaciones; el cliente la usa para el aviso "renueva para
    actualizar". Ver DOCS/ACTUALIZACIONES.md §4.
    """
    release = latest_release(product, channel, platform)
    base = {
        "product": product.slug,
        "channel": channel,
        "current": current,
        "update_available": False,
        "update_required": False,
        "entitled": entitled,
        "upd_until": upd_until.isoformat() if upd_until else None,
        "latest": None,
    }
    if release is None:
        return base
    base["latest"] = latest_dict(release, platform)
    if current and compare_versions(release.version, current) > 0:
        base["update_available"] = True
    min_supported = release.min_supported_version or ""
    if min_supported and current and compare_versions(current, min_supported) < 0:
        base["update_required"] = True
    return base
