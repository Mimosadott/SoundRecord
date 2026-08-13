"""Windows shared-mode WASAPI loopback adapter backed by soundcard."""

from soundrecord.domain.audio_capture import AudioCaptureError, LoopbackRecorder


class SoundcardLoopbackCaptureFactory:
    """Create recorders for the Windows default speaker's loopback stream."""

    def create(self, sample_rate: int, channels: int) -> LoopbackRecorder:
        """Open a shared-mode WASAPI loopback recorder for the default speaker."""
        try:
            import soundcard as sound_card

            speaker = sound_card.default_speaker()
            if speaker is None:
                raise AudioCaptureError("未检测到可用的默认播放设备。")
            speaker_id = getattr(speaker, "_id", None)
            if not speaker_id:
                raise AudioCaptureError(
                    "无法识别默认播放设备。请在 Windows 声音设置中重新选择设备。"
                )
            loopback_microphone = next(
                (
                    microphone
                    for microphone in sound_card.all_microphones(include_loopback=True)
                    if getattr(microphone, "isloopback", False)
                    and getattr(microphone, "_id", None) == speaker_id
                ),
                None,
            )
            if loopback_microphone is None:
                raise AudioCaptureError("未检测到可用的默认播放设备。")
            return loopback_microphone.recorder(samplerate=sample_rate, channels=channels)
        except AudioCaptureError:
            raise
        except Exception as error:
            message = "无法访问默认播放设备。请检查扬声器或耳机后重试。"
            raise AudioCaptureError(message) from error

    def default_device_id(self) -> str:
        """Return the opaque Core Audio identifier of the default speaker."""
        try:
            import soundcard as sound_card

            speaker = sound_card.default_speaker()
            if speaker is None:
                raise AudioCaptureError("未检测到可用的默认播放设备。")
            speaker_id = getattr(speaker, "_id", None)
            if not speaker_id:
                raise AudioCaptureError(
                    "无法识别默认播放设备。请在 Windows 声音设置中重新选择设备。"
                )
            return str(speaker_id)
        except AudioCaptureError:
            raise
        except Exception as error:
            raise AudioCaptureError("无法读取默认播放设备。") from error
