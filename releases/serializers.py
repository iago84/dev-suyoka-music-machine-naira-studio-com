from __future__ import annotations

from rest_framework import serializers

from .models import Release


class ReleaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Release
        fields = (
            "version",
            "channel",
            "platform",
            "arch",
            "kind",
            "download_url",
            "sha256",
            "size_bytes",
            "changelog_md",
            "mandatory",
            "min_supported_version",
            "released_at",
            "yanked",
        )
