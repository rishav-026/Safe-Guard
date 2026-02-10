import argparse
import json
import os
from dataclasses import asdict

from voice_shield.models.voice_risk_engine import analyze_call


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--audio', required=True)
    parser.add_argument('--language', default=None)
    parser.add_argument('--name', default=None)
    parser.add_argument('--transcript', default=None)
    parser.add_argument('--disable-asr', action='store_true')
    args = parser.parse_args()

    if args.disable_asr:
        os.environ['VOICE_ASR_DISABLE'] = '1'

    result = analyze_call(
        args.audio,
        language_hint=args.language,
        name_hint=args.name,
        transcript_override=args.transcript,
    )
    print(json.dumps(asdict(result)))


if __name__ == '__main__':
    main()
