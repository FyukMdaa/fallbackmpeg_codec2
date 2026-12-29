# SPDX-License-Identifier: Apache-2.0

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from device_policy import apply_policy, load_policy
from generate_registry import (
    load_registry,
    generate_header,
    generate_xml,
)


class DevicePolicyTests(unittest.TestCase):
    def setUp(self):
        self.base = load_registry()

    def policy(self, **kwargs):
        return {
            "schemaVersion": 1,
            **kwargs,
        }

    def test_default_policy(self):
        policy = load_policy(
            ROOT / "config/default_policy.json"
        )

        self.assertEqual(
            self.base,
            apply_policy(self.base, policy),
        )

    def test_default_rank(self):
        result = apply_policy(
            self.base,
            self.policy(defaults={
                "video": {"rank": 600}
            }),
        )

        for c in result:
            if c["domain"] == "video":
                self.assertEqual(c["rank"], 600)

    def test_override_priority(self):
        result = apply_policy(
            self.base,
            self.policy(
                defaults={
                    "video": {"rank": 600}
                },
                codecs={
                    "av1": {"rank": 480}
                },
            ),
        )

        by_id = {c["id"]: c for c in result}

        self.assertEqual(by_id["av1"]["rank"], 480)
        self.assertEqual(by_id["hevc"]["rank"], 600)

    def test_disable_codec(self):
        result = apply_policy(
            self.base,
            self.policy(codecs={
                "vp8": {"enabled": False}
            }),
        )

        self.assertNotIn(
            "c2.ffmpeg.vp8.decoder",
            generate_xml(result),
        )

        self.assertIn(
            "CodecDomain::Video, false,",
            generate_header(result),
        )

    def test_unknown_codec(self):
        with self.assertRaises(ValueError):
            apply_policy(
                self.base,
                self.policy(codecs={
                    "unknown": {"enabled": False}
                }),
            )

    def test_invalid_rank(self):
        for rank in (-1, True, "528", 0xFFFFFFFF):
            with self.subTest(rank=rank):
                with self.assertRaises(ValueError):
                    apply_policy(
                        self.base,
                        self.policy(codecs={
                            "av1": {"rank": rank}
                        }),
                    )

    def test_unknown_field(self):
        with self.assertRaises(ValueError):
            apply_policy(
                self.base,
                self.policy(codecs={
                    "av1": {"ranking": 480}
                }),
            )

    def test_invalid_enabled(self):
        with self.assertRaises(ValueError):
            apply_policy(
                self.base,
                self.policy(codecs={
                    "av1": {"enabled": "false"}
                }),
            )

    def test_unadvertised_audio(self):
        with self.assertRaises(ValueError):
            apply_policy(
                self.base,
                self.policy(codecs={
                    "aac": {"enabled": True}
                }),
            )

    def test_base_is_not_modified(self):
        original = generate_header(self.base)

        apply_policy(
            self.base,
            self.policy(codecs={
                "av1": {"rank": 480}
            }),
        )

        self.assertEqual(
            original,
            generate_header(self.base),
        )


if __name__ == "__main__":
    unittest.main()
