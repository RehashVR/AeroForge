"""Reproducibility framework for AeroForge engineering calculations.

Implements a RunManifest system that records run metadata for
deterministic reproduction and record-keeping.

Features
--------
- Run identifier generation.
- UTC timestamp recording.
- Input configuration SHA-256 hashing.
- Deterministic configuration serialization.
- Python/aeroForge/dependency version tracking.
- Operating system and Git commit tracking.
- Random seed recording.
"""

import hashlib
import json
import os
import platform
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class RunManifest:
    """Manages a run manifest for reproducibility tracking.

    A RunManifest records all relevant information about a
    computation run so that identical configurations produce
    identical hasses and the execution context is fully recorded.

    Attributes
    ----------
    run_id : str
        Unique run identifier (UUID4).
    timestamp_utc : str
        ISO 8601 UTC timestamp.
    config_hash : str
        SHA-256 hash of the serialized input configuration.
    python_version : str
        Python version at runtime.
    aeroforge_version : str
        AeroForge package version.
    os_platform : str
        Operating system identifier.
    git_commit : Optional[str]
        Git commit hash, if available.
    random_seed : Optional[int]
        Random seed, if applicable.
    extra_metadata : Dict[str, Any]
        Additional key-value metadata.
    """

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        random_seed: Optional[int] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
        aeroforge_version: str = "0.1.0",
    ):
        self.run_id = str(uuid.uuid4())
        self.timestamp_utc = datetime.now(timezone.utc).isoformat()
        self.python_version = self._get_python_version()
        self.aeroforge_version = aeroforge_version
        self.os_platform = f"{platform.system()} {platform.release()}"
        self.git_commit = self._get_git_commit()
        self.random_seed = random_seed
        self.extra_metadata = extra_metadata if extra_metadata is not None else {}
        self.config_hash = self._compute_config_hash(config or {})

    def _get_python_version(self) -> str:
        """Get the Python version string."""
        import sys

        return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    def _get_git_commit(self) -> Optional[str]:
        """Get the current Git commit hash, if available.

        Returns
        -------
        Optional[str]
            Git commit hash, or None if not available.
        """
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                cwd=Path(__file__).parent.parent.parent,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return None

    def _compute_config_hash(self, config: Dict[str, Any]) -> str:
        """Compute a SHA-256 hash of the configuration.

        Parameters
        ----------
        config : Dict[str, Any]
            The input configuration dictionary.

        Returns
        -------
        str
            SHA-256 hex digest.
        """
        # Sort keys for deterministic ordering
        config_str = json.dumps(config, sort_keys=True, default=str)
        return hashlib.sha256(config_str.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        """Convert the manifest to a dictionary.

        Returns
        -------
        Dict[str, Any]
            Dictionary representation of the manifest.
        """
        return {
            "run_id": self.run_id,
            "timestamp_utc": self.timestamp_utc,
            "config_hash": self.config_hash,
            "python_version": self.python_version,
            "aeroforge_version": self.aeroforge_version,
            "os_platform": self.os_platform,
            "git_commit": self.git_commit,
            "random_seed": self.random_seed,
            "extra_metadata": self.extra_metadata,
        }

    def to_json(self) -> str:
        """Convert the manifest to a JSON string.

        Returns
        -------
        str
            JSON string representation.
        """
        return json.dumps(self.to_dict(), indent=2, default=str)

    @classmethod
    def from_dict(cls, data: Dict[str, Any], aeroforge_version: str = "0.1.0") -> "RunManifest":
        """Create a RunManifest from a dictionary.

        Parameters
        ----------
        data : Dict[str, Any]
            Dictionary from which to create the manifest.
        aeroforge_version : str
            AeroForge version to set in the manifest.

        Returns
        -------
        RunManifest
            New RunManifest instance.
        """
        manifest = cls(
            config={},
            random_seed=data.get("random_seed"),
            extra_metadata=data.get("extra_metadata", {}),
            aeroforge_version=aeroforge_version,
        )
        # Override the config hash if present
        if "config_hash" in data:
            manifest.config_hash = data["config_hash"]
        if "git_commit" in data and data["git_commit"] is not None:
            manifest.git_commit = data["git_commit"]
        return manifest

    @classmethod
    def from_json(cls, json_str: str, aeroforge_version: str = "0.1.0") -> "RunManifest":
        """Create a RunManifest from a JSON string.

        Parameters
        ----------
        json_str : str
            JSON string from which to create the manifest.
        aeroforge_version : str
            AeroForge version to set in the manifest.

        Returns
        -------
        RunManifest
            New RunManifest instance.
        """
        data = json.loads(json_str)
        return cls.from_dict(data, aeroforge_version=aeroforge_version)

    def __str__(self) -> str:
        return f"RunManifest(run_id={self.run_id}, hash={self.config_hash[:16]}...)"

    def __repr__(self) -> str:
        return f"RunManifest(run_id='{self.run_id}', config_hash='{self.config_hash}')"


def generate_run_id() -> str:
    """Generate a unique run identifier.

    Returns
    -------
    str
        UUID4 string.
    """
    return str(uuid.uuid4())


def compute_config_hash(config: Dict[str, Any]) -> str:
    """Compute SHA-256 hash of a configuration dictionary.

    Parameters
    ----------
    config : Dict[str, Any]
        The input configuration dictionary.

    Returns
    -------
    str
        SHA-256 hex digest.
    """
    config_str = json.dumps(config, sort_keys=True, default=str)
    return hashlib.sha256(config_str.encode("utf-8")).hexdigest()