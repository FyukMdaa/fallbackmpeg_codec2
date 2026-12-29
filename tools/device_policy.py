# SPDX-License-Identifier: Apache-2.0

import copy
import json
from pathlib import Path


def require_object(value, context):
    if not isinstance(value, dict):
        raise ValueError(f"{context}: expected object")


def reject_unknown(value, allowed, context):
    require_object(value, context)

    unknown = set(value) - set(allowed)

    if unknown:
        raise ValueError(
            f"{context}: unknown keys: {sorted(unknown)}"
        )


def validate_override(override, context):
    reject_unknown(
        override,
        {"enabled", "rank"},
        context,
    )

    if "enabled" in override:
        if type(override["enabled"]) is not bool:
            raise ValueError(
                f"{context}: enabled must be boolean"
            )

    if "rank" in override:
        rank = override["rank"]

        if type(rank) is not int or not (
            0 <= rank < 0xFFFFFFFF
        ):
            raise ValueError(f"{context}: invalid rank")


def apply_policy(codecs, policy):
    reject_unknown(
        policy,
        {"schemaVersion", "defaults", "codecs"},
        "policy",
    )

    if type(policy.get("schemaVersion")) is not int or (
        policy["schemaVersion"] != 1
    ):
        raise ValueError("Unsupported policy schema")

    defaults = policy.get("defaults", {})
    overrides = policy.get("codecs", {})

    reject_unknown(
        defaults,
        {"video", "audio"},
        "policy.defaults",
    )

    reject_unknown(
        overrides,
        {c["id"] for c in codecs},
        "policy.codecs",
    )

    for domain, override in defaults.items():
        validate_override(
            override,
            f"policy.defaults.{domain}",
        )

    for codec_id, override in overrides.items():
        validate_override(
            override,
            f"policy.codecs.{codec_id}",
        )

    result = copy.deepcopy(codecs)

    for c in result:
        c.update(defaults.get(c["domain"], {}))
        c.update(overrides.get(c["id"], {}))

        if c["enabled"] and (
            not c.get("mime")
            or "advertised" not in c
        ):
            raise ValueError(
                f"{c['name']}: cannot enable codec "
                "without advertised capabilities"
            )

    return result


def load_policy(path):
    return json.loads(Path(path).read_text())
