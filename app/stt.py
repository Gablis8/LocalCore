import queue
import threading
import time

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000


class SpeechRecognizer:
    def __init__(self, model_size="base", device="cpu", compute_type="int8"):
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.model = None
        self._load_model()

    def _load_model(self):
        try:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=None,
            )
        except Exception as e:
            raise RuntimeError(f"Whisper model yüklenemedi: {e}")

    def transcribe_file(self, audio_path, language="tr"):
        if not self.model:
            return ""
        segments, info = self.model.transcribe(audio_path, language=language)
        return " ".join(seg.text for seg in segments)

    def transcribe_bytes(self, audio_bytes, language="tr"):
        if not self.model:
            return ""
        import io
        import soundfile as sf
        data, sr = sf.read(io.BytesIO(audio_bytes))
        if sr != SAMPLE_RATE:
            import scipy.signal
            data = scipy.signal.resample(data, int(len(data) * SAMPLE_RATE / sr))
        segments, _ = self.model.transcribe(data, language=language)
        return " ".join(seg.text for seg in segments)

    def transcribe_numpy(self, audio_data, language="tr"):
        if not self.model:
            return ""
        audio_float = audio_data.astype(np.float32) / 32768.0
        segments, _ = self.model.transcribe(audio_float, language=language)
        return " ".join(seg.text for seg in segments)


class MicrophoneStream:
    def __init__(self, sample_rate=SAMPLE_RATE, chunk_duration=0.2):
        self.sample_rate = sample_rate
        self.chunk_duration = chunk_duration
        self.chunk_samples = int(sample_rate * chunk_duration)
        self.q = queue.Queue()
        self.stream = None
        self.recording = False
        self.thread = None
        self._audio_buffer = []

    def start(self):
        self.recording = True
        self._audio_buffer = []
        self.stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=self.chunk_samples,
            callback=self._callback,
        )
        self.stream.start()

    def _callback(self, indata, frames, time_info, status):
        if self.recording:
            self.q.put(indata.copy())
            self._audio_buffer.append(indata.copy())

    def stop(self):
        self.recording = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    def get_audio_data(self):
        if not self._audio_buffer:
            return np.array([], dtype="int16")
        return np.concatenate(self._audio_buffer, axis=0).flatten()

    def get_audio_and_clear(self):
        audio = self.get_audio_data()
        self._audio_buffer = []
        return audio
