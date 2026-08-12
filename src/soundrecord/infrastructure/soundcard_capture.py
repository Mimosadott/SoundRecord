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
            return speaker.recorder(samplerate=sample_rate, channels=channels)
        except AudioCaptureError:
            raise
        except Exception as error:
            message = "无法访问默认播放设备。请检查扬声器或耳机后重试。"
            raise AudioCaptureError(message) from error
