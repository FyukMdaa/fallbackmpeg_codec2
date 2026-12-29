/*
 * Copyright (C) 2022 Michael Goffioul <michael.goffioul@gmail.com>
 * Copyright (C) 2025 KonstaKANG
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#define LOG_TAG "C2FFMPEGComponentStore"
#include <android-base/properties.h>

#include "C2FFMPEGCommon.h"
#include "C2FFMPEGAudioDecodeComponent.h"
#include "C2FFMPEGAudioDecodeInterface.h"
#include "C2FFMPEGVideoDecodeComponent.h"
#include "C2FFMPEGVideoDecodeInterface.h"

#include "C2FFMPEGComponentStore.h"
#include "generated/CodecRegistry.h"

namespace android {



C2FFMPEGComponentStore::C2FFMPEGComponentStore()
    : mReflectorHelper(std::make_shared<C2ReflectorHelper>()),
      mInterface(mReflectorHelper) {
}

C2FFMPEGComponentStore::~C2FFMPEGComponentStore() = default;

C2String C2FFMPEGComponentStore::getName() const {
    return "ffmpeg";
}

namespace {

bool isAvailable(const C2FFMPEGComponentInfo& info) {
    if (!info.enabled) {
        return false;
    }

    const AVCodec* decoder = avcodec_find_decoder(info.codecID);

    if (!decoder) {
        ALOGW("Decoder unavailable: %s", info.name);
        return false;
    }

    const AVMediaType expectedType =
        info.domain == CodecDomain::Video
            ? AVMEDIA_TYPE_VIDEO
            : AVMEDIA_TYPE_AUDIO;

    if (decoder->type != expectedType) {
        ALOGW("Decoder domain mismatch: %s", info.name);
        return false;
    }

    return true;
}

const C2FFMPEGComponentInfo* findCodec(const C2String& name) {
    for (const auto& info : kFFMPEGComponents) {
        if (name == info.name && isAvailable(info)) {
            return &info;
        }
    }

    return nullptr;
}

} // namespace

c2_status_t C2FFMPEGComponentStore::createComponent(
        C2String name,
        std::shared_ptr<C2Component>* const component) {
    ALOGD("createComponent: %s", name.c_str());

    if (!component) {
        return C2_BAD_VALUE;
    }

    component->reset();

    const auto* info = findCodec(name);
    if (!info) {
        return C2_NOT_FOUND;
    }

    switch (info->domain) {
        case CodecDomain::Video:
            *component = std::make_shared<C2FFMPEGVideoDecodeComponent>(
                info,
                std::make_shared<C2FFMPEGVideoDecodeInterface>(
                    info, mReflectorHelper));
            break;

        case CodecDomain::Audio:
            *component = std::make_shared<C2FFMPEGAudioDecodeComponent>(
                info,
                std::make_shared<C2FFMPEGAudioDecodeInterface>(
                    info, mReflectorHelper));
            break;
    }

    return C2_OK;
}

c2_status_t C2FFMPEGComponentStore::createInterface(
        C2String name,
        std::shared_ptr<C2ComponentInterface>* const interface) {
    ALOGD("createInterface: %s", name.c_str());

    if (!interface) {
        return C2_BAD_VALUE;
    }

    interface->reset();

    const auto* info = findCodec(name);
    if (!info) {
        return C2_NOT_FOUND;
    }

    switch (info->domain) {
        case CodecDomain::Video:
            *interface = std::make_shared<
                SimpleInterface<C2FFMPEGVideoDecodeInterface>>(
                    info->name, 0,
                    std::make_shared<C2FFMPEGVideoDecodeInterface>(
                        info, mReflectorHelper));
            break;

        case CodecDomain::Audio:
            *interface = std::make_shared<
                SimpleInterface<C2FFMPEGAudioDecodeInterface>>(
                    info->name, 0,
                    std::make_shared<C2FFMPEGAudioDecodeInterface>(
                        info, mReflectorHelper));
            break;
    }

    return C2_OK;
}

std::vector<std::shared_ptr<const C2Component::Traits>>
        C2FFMPEGComponentStore::listComponents() {
    std::vector<std::shared_ptr<const C2Component::Traits>> ret;

    ret.reserve(kNumComponents);

    for (const auto& info : kFFMPEGComponents) {
        if (!isAvailable(info)) {
            continue;
        }

        auto traits = std::make_shared<C2Component::Traits>();

        traits->name = info.name;
        traits->domain =
            info.domain == CodecDomain::Video
                ? C2Component::DOMAIN_VIDEO
                : C2Component::DOMAIN_AUDIO;

        traits->kind = C2Component::KIND_DECODER;
        traits->mediaType = info.mediaType;
        traits->rank = info.rank;

        ret.push_back(traits);
    }

    return ret;
}

c2_status_t C2FFMPEGComponentStore::copyBuffer(
        std::shared_ptr<C2GraphicBuffer> /* src */,
        std::shared_ptr<C2GraphicBuffer> /* dst */) {
    return C2_OMITTED;
}

c2_status_t C2FFMPEGComponentStore::query_sm(
        const std::vector<C2Param*>& stackParams,
        const std::vector<C2Param::Index>& heapParamIndices,
        std::vector<std::unique_ptr<C2Param>>* const heapParams) const {
    return mInterface.query(stackParams, heapParamIndices, C2_MAY_BLOCK, heapParams);
}

c2_status_t C2FFMPEGComponentStore::config_sm(
        const std::vector<C2Param*>& params,
        std::vector<std::unique_ptr<C2SettingResult>>* const failures) {
    return mInterface.config(params, C2_MAY_BLOCK, failures);
}

std::shared_ptr<C2ParamReflector> C2FFMPEGComponentStore::getParamReflector() const {
    return mReflectorHelper;
}

c2_status_t C2FFMPEGComponentStore::querySupportedParams_nb(
        std::vector<std::shared_ptr<C2ParamDescriptor>>* const params) const {
    return mInterface.querySupportedParams(params);
}

c2_status_t C2FFMPEGComponentStore::querySupportedValues_sm(
        std::vector<C2FieldSupportedValuesQuery>& fields) const {
    return mInterface.querySupportedValues(fields, C2_MAY_BLOCK);
}

} // namespace android
