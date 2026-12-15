import argparse
from pathlib import Path

import soundfile as sf
from chatterbox.vc import ChatterboxVC


def main():
    parser = argparse.ArgumentParser()
    for name in ("model", "performance", "reference", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    engine = ChatterboxVC.from_local(args.model, "cuda")
    waveform = engine.generate(str(args.performance), str(args.reference))
    sf.write(args.output, waveform.squeeze(0).numpy(), engine.sr)


if __name__ == "__main__":
    main()
