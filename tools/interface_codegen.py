# SPDX-License-Identifier: Apache-2.0

import json
import re


def uint(value):
    if type(value) is not int or not 0 <= value <= 0xffffffff:
        raise ValueError(f"Invalid uint32 value: {value}")
    return str(value) + "u"


def symbol(value, prefix):
    if not isinstance(value, str) or not re.fullmatch(
        prefix + r"[A-Z0-9_]+", value
    ):
        raise ValueError(f"Invalid C2 symbol: {value}")

    return "C2Config::" + value


def config_values(values, prefix):
    return ", ".join(symbol(v, prefix) for v in values)


def field(param, member, operation):
    return f"C2F({param}, {member}).{operation}"


def one_of(param, member, values):
    return field(param, member, f"oneOf({{{values}}})")


def in_range(param, member, limits):
    return field(
        param, member,
        "inRange(" + ", ".join(uint(v) for v in limits) + ")"
    )


def parameter(param, key, default, fields=(), setter=None):
    lines = [
        "addParameter(",
        f"        DefineParam({param}, {key})",
    ]

    if fields:
        lines.append(f"        .withDefault(new {default})")
        lines.append("        .withFields({")
        lines.extend(
            "            " + f + ("," if i < len(fields) - 1 else "")
            for i, f in enumerate(fields)
        )
        lines.append("        })")

        if setter:
            lines.append(f"        .withSetter({setter})")
    else:
        lines.append(f"        .withConstValue(new {default})")

    lines.append("        .build());")

    return "\n".join(lines)


def strict(param):
    return f"Setter<decltype(*{param})>::StrictValueWithNoDeps"


def nonstrict(param):
    return f"Setter<decltype(*{param})>::NonStrictValueWithNoDeps"


def range_parameter(param, key, cpp_type, limits, setter):
    low = limits["min"]
    high = limits["max"]
    default = limits["default"]

    if not low <= default <= high:
        raise ValueError(f"Invalid default for {param}")

    return parameter(
        param,
        key,
        f"{cpp_type}(0u, {uint(default)})",
        [in_range(param, "value", [low, high])],
        setter
    )


def output_delay(cfg):
    p = "mActualOutputDelay"
    key = "C2_PARAMKEY_OUTPUT_DELAY"
    t = "C2PortActualDelayTuning::output"

    mode = cfg["mode"]

    if mode == "constant":
        return parameter(p, key, f'{t}({uint(cfg["value"])})')

    if mode == "range":
        default = cfg["default"]
        low = cfg["min"]
        high = cfg["max"]

        if not low <= default <= high:
            raise ValueError("Invalid output delay range")

        return parameter(
            p,
            key,
            f"{t}({uint(default)})",
            [in_range(p, "value", [low, high])],
            strict(p)
        )

    if mode == "threadScaled":
        multiplier = uint(cfg["multiplier"])

        return (
            'int nthreads = base::GetIntProperty('
            '"debug.ffmpeg_codec2.threads", 0);\n'
            'if (nthreads <= 0) {\n'
            '    nthreads = std::thread::hardware_concurrency();\n'
            '}\n\n'
            + parameter(
                p, key,
                f"{t}({multiplier} * nthreads)"
            )
        )

    raise ValueError(f"Unknown output delay mode: {mode}")


def generate_video(cfg):
    size = cfg["size"]

    for axis in range(2):
        low = size["min"][axis]
        high = size["max"][axis]
        default = size["default"][axis]
        alignment = size["alignment"][axis]

        if not (
            low > 0
            and low <= default <= high
            and alignment > 0
            and (default - low) % alignment == 0
        ):
            raise ValueError("Invalid picture size")

    width, height = map(uint, size["default"])

    blocks = [
        parameter(
            "mSize",
            "C2_PARAMKEY_PICTURE_SIZE",
            f"C2StreamPictureSizeInfo::output(0u, {width}, {height})",
            [
                in_range(
                    "mSize", member,
                    [
                        size["min"][axis],
                        size["max"][axis],
                        size["alignment"][axis]
                    ]
                )
                for axis, member in enumerate(("width", "height"))
            ],
            "SizeSetter"
        ),
        output_delay(cfg["outputDelay"])
    ]

    pl = cfg.get("profileLevel")

    if pl is not None:
        p = "mProfileLevel"

        if pl["defaultProfile"] not in pl["profiles"]:
            raise ValueError("Default profile not supported")

        if pl["defaultLevel"] not in pl["levels"]:
            raise ValueError("Default level not supported")

        profile = symbol(pl["defaultProfile"], "PROFILE_")
        level = symbol(pl["defaultLevel"], "LEVEL_")

        blocks.append(parameter(
            p,
            "C2_PARAMKEY_PROFILE_LEVEL",
            f"C2StreamProfileLevelInfo::input(0u, {profile}, {level})",
            [
                one_of(
                    p, "profile",
                    config_values(pl["profiles"], "PROFILE_")
                ),
                one_of(
                    p, "level",
                    config_values(pl["levels"], "LEVEL_")
                )
            ],
            "ProfileLevelSetter, mSize"
        ))

    return "\n\n".join(blocks)


def generate_audio(cfg):
    sr = cfg["sampleRate"]
    pcm = cfg["pcmEncoding"]

    if sr["default"] not in sr["values"]:
        raise ValueError("Default sample rate not supported")

    if pcm["default"] not in pcm["values"]:
        raise ValueError("Default PCM encoding not supported")

    blocks = [
        output_delay(cfg["outputDelay"]),

        parameter(
            "mSampleRate",
            "C2_PARAMKEY_SAMPLE_RATE",
            "C2StreamSampleRateInfo::output"
            f'(0u, {uint(sr["default"])})',
            [
                one_of(
                    "mSampleRate", "value",
                    ", ".join(uint(v) for v in sr["values"])
                )
            ],
            nonstrict("mSampleRate")
        ),

        range_parameter(
            "mBitrate",
            "C2_PARAMKEY_BITRATE",
            "C2StreamBitrateInfo::input",
            cfg["bitrate"],
            nonstrict("mBitrate")
        ),

        range_parameter(
            "mChannelCount",
            "C2_PARAMKEY_CHANNEL_COUNT",
            "C2StreamChannelCountInfo::output",
            cfg["channelCount"],
            strict("mChannelCount")
        ),

        parameter(
            "mPcmEncodingInfo",
            "C2_PARAMKEY_PCM_ENCODING",
            "C2StreamPcmEncodingInfo::output"
            f'(0u, {symbol(pcm["default"], "PCM_")})',
            [
                one_of(
                    "mPcmEncodingInfo", "value",
                    config_values(pcm["values"], "PCM_")
                )
            ],
            strict("mPcmEncodingInfo")
        )
    ]

    max_buffer = cfg.get("inputMaxBufferSize")

    if max_buffer is not None:
        blocks.append(parameter(
            "mInputMaxBufSize",
            "C2_PARAMKEY_INPUT_MAX_BUFFER_SIZE",
            "C2StreamMaxBufferSizeInfo::input"
            f"(0u, {uint(max_buffer)})"
        ))

    return "\n\n".join(blocks)


def generate_interface(codecs, domain):
    generator = (
        generate_video if domain == "video"
        else generate_audio
    )

    groups = {}

    for codec in codecs:
        if codec["domain"] != domain:
            continue

        body = generator(codec["interface"])
        groups.setdefault(body, []).append(codec["name"])

    lines = [
        "// SPDX-License-Identifier: Apache-2.0",
        "// Generated by tools/generate_registry.py.",
        "// Do not edit manually.",
        ""
    ]

    for i, (body, names) in enumerate(groups.items()):
        condition = " ||\n            ".join(
            "std::strcmp(componentInfo->name, "
            + json.dumps(name) + ") == 0"
            for name in names
        )

        keyword = "if" if i == 0 else "else if"

        lines.append(f"    {keyword} ({condition}) {{")

        lines.extend(
            "        " + line if line else ""
            for line in body.splitlines()
        )

        lines.append("    }")

    return "\n".join(lines) + "\n"
