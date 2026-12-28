# FallbackMPEG Codec2 integration

PRODUCT_PACKAGES += \
    android.hardware.media.c2-service-ffmpeg \
    media_codecs_ffmpeg_c2.xml

DEVICE_FRAMEWORK_COMPATIBILITY_MATRIX_FILE += \
    external/ffmpeg_codec2/integration/vintf/framework_compatibility_matrix.xml
