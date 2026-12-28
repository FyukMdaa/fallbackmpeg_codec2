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

#define LOG_TAG "android.hardware.media.c2-service-ffmpeg"

#include "C2FFMPEGComponentStore.h"

#include <android-base/logging.h>
#include <binder/ProcessState.h>
#include <codec2/hidl/1.2/ComponentStore.h>
#include <hidl/HidlTransportSupport.h>
#include <signal.h>
#include <minijail.h>

using namespace ::android;

// This is the absolute on-device path of the prebuilt_etc module
// "android.hardware.media.c2-ffmpeg-default-seccomp_policy" in Android.bp.
static constexpr char kBaseSeccompPolicyPath[] =
        "/vendor/etc/seccomp_policy/"
        "android.hardware.media.c2-ffmpeg-default-seccomp_policy";

// Additional seccomp permissions can be added in this file.
static constexpr char kExtSeccompPolicyPath[] =
        "/vendor/etc/seccomp_policy/"
        "android.hardware.media.c2-ffmpeg-extended-seccomp_policy";

int main() {
    using namespace ::android::hardware::media::c2::V1_2;

    LOG(DEBUG) << "FFmpeg Codec2 HIDL 1.2 starting";

    signal(SIGPIPE, SIG_IGN);
    android::SetUpMinijail(
            kBaseSeccompPolicyPath,
            kExtSeccompPolicyPath);

    ProcessState::self()->startThreadPool();
    hardware::configureRpcThreadpool(8, true);

    sp<utils::ComponentStore> store =
            sp<utils::ComponentStore>::make(
                    std::make_shared<C2FFMPEGComponentStore>());

    CHECK(store != nullptr);
    CHECK_EQ(store->registerAsService("vendor-software"), OK);

    LOG(INFO) << "FFmpeg Codec2 HIDL service registered";

    hardware::joinRpcThreadpool();
    return EXIT_FAILURE;
}
