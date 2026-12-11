"""Long-recording audio segmentation preserving 120-minute CallSync support and timestamps."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass

from backend.modules.ai_orchestration.ports.ai_provider import (
    TranscriptOutputSchema,
    TranscriptSegmentSchema,
)
from backend.platform.errors import DependencyError, ValidationAppError


@dataclass(frozen=True)
class AudioSegmentChunk:
    """One contiguous transcription batch referencing original recording millisecond offsets."""

    segment_index: int
    start_offset_ms: int
    end_offset_ms: int | None
    file_path: str
    mime_type: str
    is_temp_file: bool


@dataclass(frozen=True)
class AudioSegmentPlan:
    """Ordered plan of audio batches and provenance notes for merging transcripts."""

    segments: list[AudioSegmentChunk]
    was_segmented: bool
    detected_duration_ms: int | None
    diarization_limitation_note: str | None = None

    def cleanup(self) -> None:
        for seg in self.segments:
            if seg.is_temp_file:
                try:
                    os.remove(seg.file_path)
                except FileNotFoundError:
                    pass


def _probe_wav_duration_ms(file_path: str) -> tuple[int, int, int, int, int]:
    """Return (duration_ms, framerate, nchannels, sampwidth, nframes) for a WAV file."""
    with wave.open(file_path, "rb") as wf:
        framerate = wf.getframerate()
        nchannels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        nframes = wf.getnframes()
    if framerate <= 0:
        raise ValidationAppError("Invalid WAV sample rate.")
    duration_ms = int((nframes / framerate) * 1000)
    return duration_ms, framerate, nchannels, sampwidth, nframes


def build_audio_segments(
    audio_file_path: str,
    *,
    mime_type: str,
    declared_duration_ms: int | None,
    segment_duration_ms: int = 1_500_000,
    overlap_ms: int = 5_000,
) -> AudioSegmentPlan:
    """Split recordings exceeding batch diarization limits into timestamped overlapping batches.

    Preserves CallSync's 120-minute (7,200,000 ms) maximum recording policy while respecting
    Gemini batch transcription / diarization safety windows (default 25 min with 5 s overlap).
    """
    if segment_duration_ms <= overlap_ms:
        raise ValueError("segment_duration_ms must exceed overlap_ms.")

    clean_mime = mime_type.strip().lower()
    is_wav = clean_mime in {"audio/wav", "audio/x-wav", "audio/wave"}

    if is_wav:
        try:
            duration_ms, framerate, nchannels, sampwidth, nframes = _probe_wav_duration_ms(
                audio_file_path
            )
        except (wave.Error, EOFError):
            # Fallback to declared duration / single-batch when WAV container lacks complete RIFF subchunks
            if declared_duration_ms is None or declared_duration_ms <= segment_duration_ms:
                return AudioSegmentPlan(
                    segments=[
                        AudioSegmentChunk(
                            segment_index=0,
                            start_offset_ms=0,
                            end_offset_ms=declared_duration_ms,
                            file_path=audio_file_path,
                            mime_type=clean_mime,
                            is_temp_file=False,
                        )
                    ],
                    was_segmented=False,
                    detected_duration_ms=declared_duration_ms,
                )
            duration_ms = -1

        if duration_ms >= 0 and duration_ms <= segment_duration_ms:
            return AudioSegmentPlan(
                segments=[
                    AudioSegmentChunk(
                        segment_index=0,
                        start_offset_ms=0,
                        end_offset_ms=duration_ms,
                        file_path=audio_file_path,
                        mime_type=clean_mime,
                        is_temp_file=False,
                    )
                ],
                was_segmented=False,
                detected_duration_ms=duration_ms,
            )

        if duration_ms > segment_duration_ms:
            chunks: list[AudioSegmentChunk] = []
            step_ms = segment_duration_ms - overlap_ms
            cursor_ms = 0
            idx = 0
            try:
                with wave.open(audio_file_path, "rb") as src_wf:
                    while cursor_ms < duration_ms:
                        end_ms = min(cursor_ms + segment_duration_ms, duration_ms)
                        start_frame = int((cursor_ms / 1000.0) * framerate)
                        end_frame = min(nframes, int((end_ms / 1000.0) * framerate))
                        frames_to_read = max(0, end_frame - start_frame)
                        if frames_to_read == 0:
                            break
                        src_wf.setpos(start_frame)
                        pcm_bytes = src_wf.readframes(frames_to_read)

                        fd, seg_path = tempfile.mkstemp(prefix=f"callsync_seg_{idx}_", suffix=".wav")
                        os.close(fd)
                        with wave.open(seg_path, "wb") as dst_wf:
                            dst_wf.setnchannels(nchannels)
                            dst_wf.setsampwidth(sampwidth)
                            dst_wf.setframerate(framerate)
                            dst_wf.writeframes(pcm_bytes)

                        chunks.append(
                            AudioSegmentChunk(
                                segment_index=idx,
                                start_offset_ms=cursor_ms,
                                end_offset_ms=end_ms,
                                file_path=seg_path,
                                mime_type="audio/wav",
                                is_temp_file=True,
                            )
                        )
                        if end_ms >= duration_ms:
                            break
                        cursor_ms += step_ms
                        idx += 1
            except Exception:
                for c in chunks:
                    if c.is_temp_file:
                        try:
                            os.remove(c.file_path)
                        except FileNotFoundError:
                            pass
                raise

            return AudioSegmentPlan(
                segments=chunks,
                was_segmented=True,
                detected_duration_ms=duration_ms,
                diarization_limitation_note=(
                    "Audio exceeded single-batch duration limit and was segmented; speaker labels are "
                    "scoped per batch (segN:speaker) and cannot be globally clustered across batches."
                ),
            )

    # Non-WAV formats rely on declared_duration_ms; single batch if <= segment_duration_ms
    if declared_duration_ms is None or declared_duration_ms <= segment_duration_ms:
        return AudioSegmentPlan(
            segments=[
                AudioSegmentChunk(
                    segment_index=0,
                    start_offset_ms=0,
                    end_offset_ms=declared_duration_ms,
                    file_path=audio_file_path,
                    mime_type=clean_mime,
                    is_temp_file=False,
                )
            ],
            was_segmented=False,
            detected_duration_ms=declared_duration_ms,
        )

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise DependencyError(
            "Long compressed audio (>25 minutes) requires ffmpeg for lossless container segmentation.",
            code="AUDIO_SEGMENTATION_UNAVAILABLE",
        )

    ext = os.path.splitext(audio_file_path)[1] or ".bin"
    chunks = []
    step_ms = segment_duration_ms - overlap_ms
    cursor_ms = 0
    idx = 0
    try:
        while cursor_ms < declared_duration_ms:
            end_ms = min(cursor_ms + segment_duration_ms, declared_duration_ms)
            dur_s = (end_ms - cursor_ms) / 1000.0
            fd, seg_path = tempfile.mkstemp(prefix=f"callsync_seg_{idx}_", suffix=ext)
            os.close(fd)
            proc = subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    f"{cursor_ms / 1000.0:.3f}",
                    "-t",
                    f"{dur_s:.3f}",
                    "-i",
                    audio_file_path,
                    "-c",
                    "copy",
                    seg_path,
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if proc.returncode != 0:
                raise DependencyError(
                    "Audio segmentation via ffmpeg failed cleanly before transcription.",
                    code="AUDIO_SEGMENTATION_FAILED",
                )
            chunks.append(
                AudioSegmentChunk(
                    segment_index=idx,
                    start_offset_ms=cursor_ms,
                    end_offset_ms=end_ms,
                    file_path=seg_path,
                    mime_type=clean_mime,
                    is_temp_file=True,
                )
            )
            if end_ms >= declared_duration_ms:
                break
            cursor_ms += step_ms
            idx += 1
    except Exception:
        for c in chunks:
            if c.is_temp_file:
                try:
                    os.remove(c.file_path)
                except FileNotFoundError:
                    pass
        raise

    return AudioSegmentPlan(
        segments=chunks,
        was_segmented=True,
        detected_duration_ms=declared_duration_ms,
        diarization_limitation_note=(
            "Audio exceeded single-batch duration limit and was segmented; speaker labels are "
            "scoped per batch (segN:speaker) and cannot be globally clustered across batches."
        ),
    )


def merge_segmented_transcripts(
    batch_results: list[tuple[AudioSegmentChunk, TranscriptOutputSchema]],
    *,
    overlap_ms: int = 5_000,
) -> TranscriptOutputSchema:
    """Merge ordered segment transcriptions back into global recording millisecond timestamps."""
    if not batch_results:
        raise ValidationAppError("Cannot merge empty transcription segment list.")

    if len(batch_results) == 1:
        chunk, out = batch_results[0]
        if chunk.start_offset_ms == 0:
            return out
        return TranscriptOutputSchema(
            language_code=out.language_code,
            speaker_attribution_reliable=out.speaker_attribution_reliable,
            insufficient_audio_quality=out.insufficient_audio_quality,
            full_text=out.full_text,
            segments=[
                TranscriptSegmentSchema(
                    start_ms=s.start_ms + chunk.start_offset_ms,
                    end_ms=s.end_ms + chunk.start_offset_ms,
                    speaker_label=s.speaker_label,
                    text=s.text,
                    confidence=s.confidence,
                )
                for s in out.segments
            ],
        )

    merged_segments: list[TranscriptSegmentSchema] = []
    full_text_parts: list[str] = []
    language_code: str | None = None
    any_insufficient = False
    last_global_end_ms = 0

    for chunk, out in sorted(batch_results, key=lambda item: item[0].segment_index):
        if language_code is None and out.language_code:
            language_code = out.language_code
        if out.insufficient_audio_quality:
            any_insufficient = True

        batch_prefix = f"seg{chunk.segment_index + 1}:"
        if out.segments:
            for seg in out.segments:
                global_start = seg.start_ms + chunk.start_offset_ms
                global_end = seg.end_ms + chunk.start_offset_ms
                # Avoid duplicating speech inside the overlap window from previous batch
                if chunk.segment_index > 0 and global_end <= last_global_end_ms:
                    continue
                if chunk.segment_index > 0 and global_start < last_global_end_ms:
                    if merged_segments and seg.text.strip().lower() == merged_segments[-1].text.strip().lower():
                        continue
                speaker_lbl = seg.speaker_label
                if not speaker_lbl.startswith(batch_prefix):
                    speaker_lbl = f"{batch_prefix}{speaker_lbl}"
                merged_segments.append(
                    TranscriptSegmentSchema(
                        start_ms=global_start,
                        end_ms=max(global_start, global_end),
                        speaker_label=speaker_lbl[:80],
                        text=seg.text,
                        confidence=seg.confidence,
                    )
                )
                last_global_end_ms = max(last_global_end_ms, global_end)
                full_text_parts.append(seg.text.strip())
        elif out.full_text.strip():
            full_text_parts.append(out.full_text.strip())
            if chunk.end_offset_ms:
                last_global_end_ms = max(last_global_end_ms, chunk.end_offset_ms)

    return TranscriptOutputSchema(
        language_code=language_code,
        # Global speaker identity across independent segmented API calls cannot be guaranteed
        speaker_attribution_reliable=False,
        insufficient_audio_quality=any_insufficient,
        full_text=" ".join(p for p in full_text_parts if p),
        segments=merged_segments,
    )
