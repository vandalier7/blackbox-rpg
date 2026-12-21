"""Batch-process nearby PCM WAVs with Python 3. No extra packages."""
import math
import sys
import wave
from array import array
from pathlib import Path

BASS_DB = 8
BASS_HZ = 180
RETRO_RATE = 11025
MODES = {"1": "bass_8bit", "2": "bass", "3": "8bit"}


def convert(src, dst, mode):
    with wave.open(str(src), "rb") as f:
        channels, width, rate, frames = f.getparams()[:4]
        raw = f.readframes(frames)
    if not frames or len(raw) != frames * channels * width:
        raise ValueError("empty or incomplete WAV")
    retro = "8bit" in mode
    out_rate = min(rate, RETRO_RATE) if retro else rate
    gain = 10 ** (BASS_DB / 20) - 1 if "bass" in mode else 0
    alpha = 1 - math.exp(-2 * math.pi * BASS_HZ / rate)
    low = [0.0] * channels
    sums = [0.0] * channels
    samples = array("f")
    scale = 1 << (8 * width - 1)
    phase = count = 0
    pos = 0
    for frame in range(frames):
        for ch in range(channels):
            value = (raw[pos] - 128 if width == 1 else
                     int.from_bytes(raw[pos:pos+width], "little", signed=True))
            pos += width
            x = value / scale
            low[ch] += alpha * (x - low[ch])
            sums[ch] += x + gain * low[ch]
        # Average each group of input frames before reducing the sample rate.
        count += 1
        phase += out_rate
        if phase >= rate or frame == frames - 1:
            for ch in range(channels):
                samples.append(sums[ch] / count)
                sums[ch] = 0.0
            count = 0
            phase -= rate

    # Shared attenuation prevents clipping without shifting the stereo image.
    peak = max(map(abs, samples))
    factor = (127 if retro else 32767) / max(1.0, peak)
    if retro:
        data = bytes(128 + round(x * factor) for x in samples)
    else:
        data = array("h", (round(x * factor) for x in samples))
        if sys.byteorder != "little":
            data.byteswap()
    with wave.open(str(dst), "wb") as f:
        f.setparams((channels, 1 if retro else 2, out_rate, 0, "NONE", "NONE"))
        f.writeframes(data)


def main():
    root = Path(__file__).resolve().parent
    files = sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".wav")
    if not files:
        print("Put WAV files beside this script and run again.")
        return 0
    print(f"Found {len(files)} WAVs. Originals stay untouched.")
    print("1. Bass + 8-bit (default)\n2. Bass only\n3. 8-bit only")
    mode = MODES.get(input("Choose 1-3: ").strip() or "1")
    if not mode:
        print("Invalid choice.")
        return 1
    folder = root / mode
    folder.mkdir(exist_ok=True)
    failed = 0
    for src in files:
        dst = folder / src.name
        tmp = dst.with_suffix(".wav.tmp")
        try:
            convert(src, tmp, mode)
            tmp.replace(dst)
            print("OK", src.name)
        except (OSError, wave.Error, EOFError, ValueError) as exc:
            failed += 1
            print("Skipped", src.name, exc)
    print(f"Converted {len(files)-failed}/{len(files)} into {folder}")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
