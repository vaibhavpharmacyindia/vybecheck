"""
VybeCheck: Audio Virality Analyzer
Analyzes audio files using librosa to predict viral potential.
"""

import librosa
import numpy as np
import warnings

warnings.filterwarnings("ignore")


class ViralityAnalyzer:
    """Analyzes audio files to predict viral potential using signal processing."""

    WEIGHTS = {
        "tempo": 0.15,
        "energy": 0.20,
        "danceability": 0.25,
        "mood": 0.15,
        "hook_strength": 0.15,
        "production": 0.10,
    }

    def analyze(self, filepath):
        """
        Full analysis of an audio file.
        Returns a dict with all metrics, scores, waveform data, and verdict.
        """
        # Load audio (up to 3 minutes for efficiency)
        y, sr = librosa.load(filepath, sr=22050, duration=180)
        results = {}

        # ── 1. Tempo (BPM) ──────────────────────────────────────
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        tempo_val = float(tempo[0]) if isinstance(tempo, np.ndarray) else float(tempo)
        results["tempo_bpm"] = round(tempo_val, 1)
        results["tempo_score"] = self._score_tempo(tempo_val)

        # ── 2. Energy (RMS-based) ────────────────────────────────
        rms = librosa.feature.rms(y=y)
        energy = float(np.mean(rms))
        results["energy_raw"] = round(energy, 4)
        results["energy_score"] = min(100, round(energy / 0.15 * 100))

        # ── 3. Danceability (onset strength + beat regularity) ───
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        beat_strength = float(np.mean(onset_env))
        if len(beats) > 2:
            beat_times = librosa.frames_to_time(beats, sr=sr)
            intervals = np.diff(beat_times)
            regularity = 1.0 - min(
                1.0, float(np.std(intervals)) / (float(np.mean(intervals)) + 1e-6)
            )
        else:
            regularity = 0.5
        dance_raw = beat_strength / 3.0 * 0.6 + regularity * 0.4
        results["danceability_score"] = min(100, round(dance_raw * 100))

        # ── 4. Mood / Valence (spectral centroid brightness) ─────
        spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)
        brightness = float(np.mean(spectral_centroids))
        results["mood_brightness"] = round(brightness, 1)
        results["mood_score"] = min(100, round(brightness / 3500 * 100))

        # ── 5. Hook Strength (spectral contrast) ────────────────
        contrast = librosa.feature.spectral_contrast(y=y, sr=sr)
        hook_raw = float(np.mean(contrast))
        results["hook_strength_score"] = min(100, round(hook_raw / 30 * 100))

        # ── 6. Production Quality (spectral flatness, inverted) ──
        flatness = librosa.feature.spectral_flatness(y=y)
        flatness_val = float(np.mean(flatness))
        results["production_score"] = min(100, round((1 - flatness_val) * 100))

        # ── 7. Overall Virality Score ────────────────────────────
        virality = (
            results["tempo_score"] * self.WEIGHTS["tempo"]
            + results["energy_score"] * self.WEIGHTS["energy"]
            + results["danceability_score"] * self.WEIGHTS["danceability"]
            + results["mood_score"] * self.WEIGHTS["mood"]
            + results["hook_strength_score"] * self.WEIGHTS["hook_strength"]
            + results["production_score"] * self.WEIGHTS["production"]
        )
        results["virality_score"] = round(virality)

        # ── 8. Waveform Data (downsampled for frontend canvas) ───
        hop = max(1, len(y) // 500)
        waveform = np.abs(y[::hop]).tolist()[:500]
        max_val = max(waveform) if waveform else 1
        results["waveform"] = [round(w / max_val, 3) for w in waveform]

        # ── 9. Duration ─────────────────────────────────────────
        results["duration_seconds"] = round(len(y) / sr, 1)

        # ── 10. Key Detection ───────────────────────────────────
        chroma = librosa.feature.chroma_stft(y=y, sr=sr)
        pitch_sums = np.sum(chroma, axis=1)
        key_index = int(np.argmax(pitch_sums))
        notes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
        results["key"] = notes[key_index]

        # ── 11. Verdict ─────────────────────────────────────────
        if virality >= 75:
            results["verdict"] = "High Viral Potential"
            results["verdict_emoji"] = "🔥"
            results["verdict_class"] = "high"
        elif virality >= 50:
            results["verdict"] = "Moderate Viral Potential"
            results["verdict_emoji"] = "🎯"
            results["verdict_class"] = "moderate"
        else:
            results["verdict"] = "Niche Appeal"
            results["verdict_emoji"] = "🎵"
            results["verdict_class"] = "low"

        # ── 12. AI Insights ─────────────────────────────────────
        results["insights"] = self._generate_insights(results)

        return results

    def _score_tempo(self, bpm):
        """Score tempo based on viral sweet spot (110-140 BPM, peak at 120-128)."""
        if 120 <= bpm <= 128:
            return 100
        elif 110 <= bpm <= 140:
            distance = min(abs(bpm - 120), abs(bpm - 128))
            return max(60, round(100 - distance * 3))
        elif 90 <= bpm <= 160:
            return max(30, round(70 - abs(bpm - 124) * 1.5))
        else:
            return max(10, round(50 - abs(bpm - 124) * 0.8))

    def _generate_insights(self, r):
        """Generate human-readable insights based on scores."""
        insights = []

        if r["danceability_score"] >= 75:
            insights.append(
                "Strong rhythmic elements. This track could drive engagement on TikTok and Reels."
            )
        elif r["danceability_score"] < 40:
            insights.append(
                "Low rhythmic drive. Consider adding more percussive elements to boost shareability."
            )

        if r["energy_score"] >= 70:
            insights.append(
                "High energy levels keep listeners locked in. Great for playlists and workout mixes."
            )
        elif r["energy_score"] < 30:
            insights.append(
                "This track has a chill, mellow energy. It may perform well in ambient or lo-fi playlists."
            )

        if r["mood_score"] >= 65:
            insights.append(
                "Bright, positive sonic character. Upbeat tracks tend to get higher share rates."
            )
        elif r["mood_score"] < 35:
            insights.append(
                "Darker tonal quality detected. This can work well for moody, cinematic content."
            )

        if 120 <= r["tempo_bpm"] <= 128:
            insights.append(
                f"Tempo of {r['tempo_bpm']} BPM sits in the viral sweet spot (120-128 BPM)."
            )
        elif r["tempo_bpm"] > 150:
            insights.append(
                f"Fast tempo ({r['tempo_bpm']} BPM) — great for high-energy content but may limit broad appeal."
            )

        if r["hook_strength_score"] >= 70:
            insights.append(
                "Strong spectral contrast suggests memorable, distinct musical elements with potential hook material."
            )

        if r["production_score"] >= 80:
            insights.append(
                "Clean production quality detected. The mix sounds polished and release-ready."
            )
        elif r["production_score"] < 50:
            insights.append(
                "Consider refining the mix. Cleaner production can significantly boost perceived quality."
            )

        if not insights:
            insights.append("This track has a balanced profile across all metrics.")

        return insights
